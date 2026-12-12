"""Read-only AI and evidence-backed analytics services for the warehouse."""

from __future__ import annotations

import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from analytics.anomaly_detection import SafetyAnomalyDetector


COMPLAINT_COVERAGE = (2015, 2024)
_STOP_WORDS = {
    "about", "after", "also", "and", "are", "been", "before", "car", "could",
    "customer", "during", "each", "from", "have", "into", "make", "many",
    "model", "more", "most", "nhtsa", "only", "other", "reported", "should",
    "some", "than", "that", "their", "there", "these", "they", "this", "through",
    "under", "vehicle", "vehicles", "were", "when", "which", "with", "would",
}


@dataclass(frozen=True)
class AnalysisFilters:
    """Shared complaint-period and vehicle filters for AI-page analyses."""

    start_year: int = COMPLAINT_COVERAGE[0]
    end_year: int = COMPLAINT_COVERAGE[1]
    manufacturer: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None
    component: Optional[str] = None

    def __post_init__(self) -> None:
        coverage_start, coverage_end = COMPLAINT_COVERAGE
        if self.start_year > self.end_year:
            raise ValueError("start_year must be less than or equal to end_year.")
        if self.start_year < coverage_start or self.end_year > coverage_end:
            raise ValueError(
                f"Complaint filters must remain within {coverage_start}–{coverage_end}."
            )


def _filter_clauses(filters: AnalysisFilters, aliases: Dict[str, str]) -> Tuple[List[str], List[Any]]:
    clauses = [f"{aliases['date']}.year BETWEEN ? AND ?"]
    params: List[Any] = [filters.start_year, filters.end_year]
    optional_filters = (
        ("manufacturer", "manufacturer", "normalized_mfr"),
        ("make", "vehicle", "make"),
        ("model", "vehicle", "model"),
        ("component", "component", "system_category"),
    )
    for filter_name, alias_name, column in optional_filters:
        value = getattr(filters, filter_name)
        if value:
            clauses.append(f"{aliases[alias_name]}.{column} = ?")
            params.append(value)
    return clauses, params


class AIService:
    """Read-only access to implemented signals and bounded analytical baselines.

    The service deliberately does not pretend that untrained classification or
    clustering models exist. Its descriptive taxonomy grouping is not a model.
    """

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    @classmethod
    def open_readonly(cls, database_path: Path) -> "AIService":
        """Open the configured SQLite warehouse with writes disabled."""
        resolved_path = Path(database_path).resolve()
        connection = sqlite3.connect(
            f"file:{resolved_path.as_posix()}?mode=ro",
            uri=True,
            check_same_thread=False,
        )
        connection.execute("PRAGMA query_only = ON")
        return cls(connection)

    def filter_options(
        self, manufacturer: Optional[str] = None, make: Optional[str] = None
    ) -> Dict[str, List[str]]:
        """Return distinct selector values from warehouse dimensions."""
        make_query = "SELECT DISTINCT make FROM Dim_Vehicle WHERE make IS NOT NULL"
        make_params: Tuple[Any, ...] = ()
        if manufacturer:
            make_query += """
                AND vehicle_key IN (
                    SELECT vehicle_key FROM Fact_Complaints fc
                    JOIN Dim_Manufacturer dm
                      ON fc.manufacturer_key = dm.manufacturer_key
                    WHERE dm.normalized_mfr = ?
                )
            """
            make_params = (manufacturer,)
        make_query += " ORDER BY make LIMIT 1000"
        model_query = (
            "SELECT DISTINCT model FROM Dim_Vehicle "
            "WHERE model IS NOT NULL"
        )
        model_conditions = []
        model_params: List[Any] = []
        if make:
            model_conditions.append("make = ?")
            model_params.append(make)
        if manufacturer:
            model_conditions.append(
                """vehicle_key IN (
                    SELECT vehicle_key FROM Fact_Complaints fc
                    JOIN Dim_Manufacturer dm
                      ON fc.manufacturer_key = dm.manufacturer_key
                    WHERE dm.normalized_mfr = ?
                )"""
            )
            model_params.append(manufacturer)
        if model_conditions:
            model_query += " AND " + " AND ".join(model_conditions)
        model_query += " ORDER BY model LIMIT 2000"
        manufacturers = pd.read_sql_query(
            "SELECT DISTINCT normalized_mfr FROM Dim_Manufacturer "
            "WHERE normalized_mfr IS NOT NULL ORDER BY normalized_mfr",
            self.conn,
        )["normalized_mfr"].tolist()
        makes = pd.read_sql_query(
            make_query, self.conn, params=make_params
        )["make"].tolist()
        models = pd.read_sql_query(
            model_query, self.conn, params=tuple(model_params)
        )["model"].tolist()
        components = pd.read_sql_query(
            "SELECT DISTINCT system_category FROM Dim_Component "
            "WHERE system_category IS NOT NULL ORDER BY system_category",
            self.conn,
        )["system_category"].tolist()
        return {
            "manufacturers": manufacturers,
            "makes": makes,
            "models": models,
            "components": components,
        }

    def capability_status(self) -> pd.DataFrame:
        """Describe available implementations without inferring model artifacts."""
        return pd.DataFrame(
            [
                {
                    "capability": "Annual complaint-change anomaly signals",
                    "status": "implemented",
                    "implementation": "SafetyAnomalyDetector",
                    "trained_model": False,
                },
                {
                    "capability": "Complaint classification",
                    "status": "unavailable",
                    "implementation": None,
                    "trained_model": False,
                },
                {
                    "capability": "Unsupervised complaint clustering",
                    "status": "unavailable",
                    "implementation": None,
                    "trained_model": False,
                },
                {
                    "capability": "Trend forecast",
                    "status": "baseline available",
                    "implementation": "Last-observation persistence baseline",
                    "trained_model": False,
                },
                {
                    "capability": "Natural-language query",
                    "status": "implemented",
                    "implementation": "Allowlisted intent-to-query mapping",
                    "trained_model": False,
                },
            ]
        )

    def complaint_records(
        self, filters: AnalysisFilters, limit: int = 100
    ) -> pd.DataFrame:
        """Return bounded complaint records with IDs and source taxonomy labels."""
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")
        clauses, params = _filter_clauses(
            filters,
            {"date": "dd", "manufacturer": "dm", "vehicle": "dv", "component": "dc"},
        )
        query = f"""
            SELECT
                fc.complaint_key,
                fc.cmplid,
                fc.odino,
                dd.full_date AS complaint_date,
                dm.normalized_mfr AS manufacturer,
                dv.make,
                dv.model,
                dv.model_year,
                dc.system_category AS source_component,
                dc.severity_tier AS source_severity,
                fc.summary_narrative
            FROM Fact_Complaints fc
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            JOIN Dim_Manufacturer dm ON fc.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            WHERE {" AND ".join(clauses)}
            ORDER BY fc.date_key DESC, fc.complaint_key DESC
            LIMIT ?
        """
        return pd.read_sql_query(query, self.conn, params=tuple(params + [limit]))

    def complaint_classification_status(self) -> Dict[str, Any]:
        """Report that no trained classifier is available for inference."""
        return {
            "available": False,
            "model_name": None,
            "model_version": None,
            "prediction": None,
            "confidence": None,
            "reason": (
                "No trained complaint-classification model or model artifact is "
                "present. The warehouse component is an observed source label, "
                "not a model prediction."
            ),
        }

    def complaint_taxonomy_groups(
        self, filters: AnalysisFilters, sample_size: int = 2000
    ) -> pd.DataFrame:
        """Summarize source taxonomy groups and terms from a bounded text sample."""
        if not 1 <= sample_size <= 5000:
            raise ValueError("sample_size must be between 1 and 5000.")
        clauses, params = _filter_clauses(
            filters,
            {"date": "dd", "manufacturer": "dm", "vehicle": "dv", "component": "dc"},
        )
        counts_query = f"""
            SELECT
                dc.system_category,
                dc.severity_tier,
                COUNT(*) AS complaint_count
            FROM Fact_Complaints fc
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            JOIN Dim_Manufacturer dm ON fc.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            WHERE {" AND ".join(clauses)}
            GROUP BY dc.system_category, dc.severity_tier
            ORDER BY complaint_count DESC, dc.system_category
        """
        groups = pd.read_sql_query(counts_query, self.conn, params=tuple(params))
        if groups.empty:
            groups["sampled_records"] = pd.Series(dtype="int64")
            groups["dominant_terms"] = pd.Series(dtype="object")
            groups["representative_examples"] = pd.Series(dtype="object")
            return groups

        sample_query = f"""
            SELECT
                dc.system_category,
                dc.severity_tier,
                fc.odino,
                fc.summary_narrative
            FROM Fact_Complaints fc
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            JOIN Dim_Manufacturer dm ON fc.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            WHERE {" AND ".join(clauses)}
              AND fc.summary_narrative IS NOT NULL
              AND TRIM(fc.summary_narrative) <> ''
            ORDER BY fc.complaint_key DESC
            LIMIT ?
        """
        sample = pd.read_sql_query(
            sample_query, self.conn, params=tuple(params + [sample_size])
        )
        terms_by_group: Dict[Tuple[Any, Any], Counter] = {}
        examples_by_group: Dict[Tuple[Any, Any], List[str]] = {}
        for row in sample.itertuples(index=False):
            key = (row.system_category, row.severity_tier)
            tokens = [
                token
                for token in re.findall(r"[a-z]{3,}", str(row.summary_narrative).lower())
                if token not in _STOP_WORDS
            ]
            terms_by_group.setdefault(key, Counter()).update(tokens)
            if len(examples_by_group.setdefault(key, [])) < 2:
                text = " ".join(str(row.summary_narrative).split())
                examples_by_group[key].append(
                    f"{row.odino}: {text[:240]}" if row.odino else text[:240]
                )

        groups["sampled_records"] = [
            int(
                (
                    (sample["system_category"] == row.system_category)
                    & (sample["severity_tier"] == row.severity_tier)
                ).sum()
            )
            for row in groups.itertuples(index=False)
        ]
        groups["dominant_terms"] = [
            ", ".join(
                term for term, _ in terms_by_group.get(
                    (row.system_category, row.severity_tier), Counter()
                ).most_common(8)
            )
            for row in groups.itertuples(index=False)
        ]
        groups["representative_examples"] = [
            examples_by_group.get(
                (row.system_category, row.severity_tier), []
            )
            for row in groups.itertuples(index=False)
        ]
        return groups

    def detect_anomalies(
        self, filters: AnalysisFilters, min_complaints: int = 15
    ) -> pd.DataFrame:
        """Reuse the existing detector with the same page filters."""
        detector = SafetyAnomalyDetector(self.conn)
        return detector.detect_safety_signals(
            min_complaints=min_complaints,
            start_year=filters.start_year,
            end_year=filters.end_year,
            manufacturer=filters.manufacturer,
            make=filters.make,
            model=filters.model,
            system_category=filters.component,
        )

    def forecast_complaints(
        self, filters: AnalysisFilters, horizon: int = 2
    ) -> Dict[str, Any]:
        """Backtest and apply a persistence baseline with empirical error bands."""
        if not 1 <= horizon <= 3:
            raise ValueError("horizon must be between 1 and 3 years.")
        clauses, params = _filter_clauses(
            filters,
            {"date": "dd", "manufacturer": "dm", "vehicle": "dv", "component": "dc"},
        )
        query = f"""
            SELECT dd.year, COUNT(fc.complaint_key) AS complaint_count
            FROM Fact_Complaints fc
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            JOIN Dim_Manufacturer dm ON fc.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            WHERE {" AND ".join(clauses)}
            GROUP BY dd.year
            ORDER BY dd.year
        """
        observed = pd.read_sql_query(query, self.conn, params=tuple(params))
        if observed.empty:
            return {
                "available": False,
                "reason": "No complaint rows match the selected filters.",
                "historical": pd.DataFrame(columns=["year", "complaint_count"]),
                "forecast": pd.DataFrame(
                    columns=["year", "forecast", "lower_90_empirical", "upper_90_empirical"]
                ),
                "metrics": {},
            }

        years = list(range(filters.start_year, filters.end_year + 1))
        counts = (
            observed.set_index("year")["complaint_count"]
            .reindex(years, fill_value=0)
            .astype(float)
        )
        historical = pd.DataFrame(
            {"year": years, "complaint_count": counts.to_numpy(dtype=float)}
        )
        values = counts.to_numpy(dtype=float)
        if len(values) < 3:
            return {
                "available": False,
                "reason": "At least three annual periods are required for a backtest.",
                "historical": historical,
                "forecast": pd.DataFrame(
                    columns=["year", "forecast", "lower_90_empirical", "upper_90_empirical"]
                ),
                "metrics": {},
            }

        actual = values[1:]
        predicted = values[:-1]
        errors = actual - predicted
        abs_errors = np.abs(errors)
        smape_denominator = np.abs(actual) + np.abs(predicted)
        smape_values = np.divide(
            2 * abs_errors,
            smape_denominator,
            out=np.zeros_like(abs_errors),
            where=smape_denominator != 0,
        )
        error_band = float(np.quantile(abs_errors, 0.9))
        last_value = float(values[-1])
        forecast_rows = []
        for step in range(1, horizon + 1):
            forecast_rows.append(
                {
                    "year": filters.end_year + step,
                    "forecast": last_value,
                    "lower_90_empirical": max(0.0, last_value - error_band),
                    "upper_90_empirical": last_value + error_band,
                }
            )
        return {
            "available": True,
            "model_name": "Last-observation persistence baseline",
            "model_version": "1",
            "historical": historical,
            "forecast": pd.DataFrame(forecast_rows),
            "metrics": {
                "backtest_periods": int(len(errors)),
                "mae": float(np.mean(abs_errors)),
                "rmse": float(np.sqrt(np.mean(np.square(errors)))),
                "smape_pct": float(np.mean(smape_values) * 100),
            },
            "interval_method": (
                "Approximate empirical band from the 90th percentile of one-step "
                "rolling-origin absolute errors; not a calibrated prediction interval."
            ),
        }

    def manufacturer_complaint_ranking(
        self, filters: AnalysisFilters, limit: int = 10
    ) -> pd.DataFrame:
        """Return complaint-row totals by normalized manufacturer."""
        if not 1 <= limit <= 50:
            raise ValueError("limit must be between 1 and 50.")
        clauses, params = _filter_clauses(
            filters,
            {"date": "dd", "manufacturer": "dm", "vehicle": "dv", "component": "dc"},
        )
        query = f"""
            SELECT dm.normalized_mfr AS manufacturer, COUNT(*) AS complaint_rows
            FROM Fact_Complaints fc
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            JOIN Dim_Manufacturer dm ON fc.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            WHERE {" AND ".join(clauses)}
            GROUP BY dm.normalized_mfr
            ORDER BY complaint_rows DESC, manufacturer
            LIMIT ?
        """
        return pd.read_sql_query(query, self.conn, params=tuple(params + [limit]))

    def available_recalls(self, filters: AnalysisFilters, limit: int = 100) -> pd.DataFrame:
        """Return recall campaigns matching selected dimensions, not causal links."""
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")
        clauses, params = _filter_clauses(
            filters,
            {"date": "dd", "manufacturer": "dm", "vehicle": "dv", "component": "dc"},
        )
        query = f"""
            SELECT
                fr.campno,
                dm.normalized_mfr AS manufacturer,
                dv.make,
                dv.model,
                dv.model_year,
                dc.system_category AS component,
                MAX(fr.potentially_affected) AS affected_units_estimate,
                COUNT(DISTINCT fr.vehicle_key) AS vehicle_configurations
            FROM Fact_Recalls fr
            JOIN Dim_Date dd ON fr.recall_date_key = dd.date_key
            JOIN Dim_Manufacturer dm ON fr.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fr.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fr.component_key = dc.component_key
            WHERE {" AND ".join(clauses)}
            GROUP BY fr.campno, dm.normalized_mfr, dv.make, dv.model,
                     dv.model_year, dc.system_category
            ORDER BY MAX(fr.potentially_affected) DESC, fr.campno
            LIMIT ?
        """
        return pd.read_sql_query(query, self.conn, params=tuple(params + [limit]))

    def direct_investigation_recall_links(
        self, filters: AnalysisFilters, limit: int = 100
    ) -> pd.DataFrame:
        """Return bridge-backed campaign links with source identifiers."""
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")
        clauses, params = _filter_clauses(
            filters,
            {"date": "dd", "manufacturer": "dm", "vehicle": "dv", "component": "dc"},
        )
        query = f"""
            SELECT
                fi.investigation_key,
                fi.nvs_id,
                bir.campno,
                fi.investigation_type,
                fi.status,
                dv.make,
                dv.model,
                dv.model_year,
                dc.system_category AS component,
                dd.full_date AS open_date
            FROM Bridge_InvestigationRecall bir
            JOIN Fact_Investigations fi
                ON fi.investigation_key = bir.investigation_key
            JOIN Dim_Date dd ON fi.open_date_key = dd.date_key
            JOIN Dim_Manufacturer dm
                ON fi.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fi.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fi.component_key = dc.component_key
            WHERE {" AND ".join(clauses)}
              AND EXISTS (
                  SELECT 1 FROM Fact_Recalls fr WHERE fr.campno = bir.campno
              )
            ORDER BY dd.full_date DESC, fi.investigation_key
            LIMIT ?
        """
        return pd.read_sql_query(query, self.conn, params=tuple(params + [limit]))

    def model_investigation_summary(
        self, filters: AnalysisFilters
    ) -> pd.DataFrame:
        """Summarize investigations by source row and distinct NVS ID."""
        clauses, params = _filter_clauses(
            filters,
            {"date": "dd", "manufacturer": "dm", "vehicle": "dv", "component": "dc"},
        )
        query = f"""
            SELECT
                dv.make,
                dv.model,
                dv.model_year,
                dc.system_category AS component,
                fi.status,
                COUNT(DISTINCT fi.investigation_key) AS investigation_source_rows,
                COUNT(DISTINCT fi.nvs_id) AS distinct_nvs_ids,
                COUNT(DISTINCT CASE WHEN bir.investigation_key IS NOT NULL
                                    THEN fi.investigation_key END)
                    AS bridge_linked_source_rows
            FROM Fact_Investigations fi
            JOIN Dim_Date dd ON fi.open_date_key = dd.date_key
            JOIN Dim_Manufacturer dm
                ON fi.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fi.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fi.component_key = dc.component_key
            LEFT JOIN Bridge_InvestigationRecall bir
                ON bir.investigation_key = fi.investigation_key
            WHERE {" AND ".join(clauses)}
            GROUP BY dv.make, dv.model, dv.model_year, dc.system_category, fi.status
            ORDER BY investigation_source_rows DESC
            LIMIT 100
        """
        return pd.read_sql_query(query, self.conn, params=tuple(params))

    def communication_context(self, filters: AnalysisFilters) -> pd.DataFrame:
        """Return matching communication rows by stored archive period.

        Communications have no event date or component key, so those filters are
        intentionally not applied to this source.
        """
        clauses = []
        params: List[Any] = []
        if filters.manufacturer:
            clauses.append("dm.normalized_mfr = ?")
            params.append(filters.manufacturer)
        if filters.make:
            clauses.append("dv.make = ?")
            params.append(filters.make)
        if filters.model:
            clauses.append("dv.model = ?")
            params.append(filters.model)
        where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"""
            SELECT
                dct.source_period,
                dm.normalized_mfr AS manufacturer,
                dv.make,
                dv.model,
                COUNT(*) AS expanded_coverage_rows,
                COUNT(DISTINCT fc.tsb_id) AS distinct_tsb_ids
            FROM Fact_Communications fc
            JOIN Dim_CommunicationType dct
                ON fc.communication_type_key = dct.communication_type_key
            JOIN Dim_Manufacturer dm
                ON fc.manufacturer_key = dm.manufacturer_key
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            {where_clause}
            GROUP BY dct.source_period, dm.normalized_mfr, dv.make, dv.model
            ORDER BY expanded_coverage_rows DESC
            LIMIT 100
        """
        return pd.read_sql_query(query, self.conn, params=tuple(params))

    def evidence_based_insights(
        self, filters: AnalysisFilters, limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Create deterministic explanations tied to query results and caveats."""
        ranking = self.manufacturer_complaint_ranking(filters, limit=limit)
        groups = self.complaint_taxonomy_groups(filters, sample_size=1000)
        insights: List[Dict[str, Any]] = []
        if ranking.empty:
            return [
                {
                    "text": "No complaint rows match the selected filters.",
                    "evidence": {},
                    "limitation": "No inference is made from an empty result.",
                }
            ]
        top = ranking.iloc[0]
        insights.append(
            {
                "text": (
                    f"{top['manufacturer']} has the most loaded complaint records "
                    f"within the selected scope ({int(top['complaint_rows']):,})."
                ),
                "evidence": {
                    "manufacturer": top["manufacturer"],
                    "complaint_rows": int(top["complaint_rows"]),
                    "period": f"{filters.start_year}–{filters.end_year}",
                },
                "limitation": (
                    "Complaint records are allegations and are not exposure-adjusted "
                    "failure rates."
                ),
            }
        )
        if not groups.empty:
            group = groups.iloc[0]
            insights.append(
                {
                    "text": (
                        f"{group['system_category']} / {group['severity_tier']} is the "
                        f"largest source-taxonomy group ({int(group['complaint_count']):,} "
                        "complaint records)."
                    ),
                    "evidence": {
                        "component": group["system_category"],
                        "severity": group["severity_tier"],
                        "complaint_rows": int(group["complaint_count"]),
                    },
                    "limitation": (
                        "This is the source taxonomy, not an AI-discovered cluster or "
                        "confirmed defect category."
                    ),
                }
            )
        return insights

    def answer_question(
        self, question: str, filters: AnalysisFilters
    ) -> Dict[str, Any]:
        """Answer a small set of approved intents without executing generated SQL."""
        normalized = " ".join(question.lower().split())
        if not normalized:
            return self._unsupported_question()

        if re.search(r"\b(increas\w*|unusual|anomal\w*|pattern\w*)\b", normalized):
            anomaly_filters = filters
            if "airbag" in normalized or "air bag" in normalized:
                anomaly_filters = AnalysisFilters(
                    filters.start_year,
                    filters.end_year,
                    filters.manufacturer,
                    filters.make,
                    filters.model,
                    "AIR BAGS",
                )
            evidence = self.detect_anomalies(anomaly_filters)
            if "increas" in normalized:
                evidence = evidence[
                    evidence["complaint_change"].notna()
                    & evidence["complaint_change"].gt(0)
                ]
            answer = (
                f"Found {len(evidence):,} matching annual statistical signals."
                if not evidence.empty
                else "No matching annual statistical signals were returned."
            )
            return {
                "supported": True,
                "intent": "annual_complaint_signals",
                "answer": answer,
                "evidence": evidence.head(25),
                "limitation": (
                    "Signals compare annual complaint counts; they do not establish "
                    "a defect, cause, or vehicle failure risk."
                ),
            }

        if re.search(r"\b(recall|recalls|campaign)\b", normalized):
            evidence = self.available_recalls(filters)
            return {
                "supported": True,
                "intent": "available_recall_campaigns",
                "answer": (
                    f"Found {len(evidence):,} matching recall application rows grouped "
                    "by campaign and vehicle configuration."
                ),
                "evidence": evidence,
                "limitation": (
                    "Dimension co-occurrence is not an investigation link or causal "
                    "relationship."
                ),
            }

        if re.search(r"\b(manufacturer|manufacturers|oem|highest complaint)\b", normalized):
            evidence = self.manufacturer_complaint_ranking(filters)
            answer = (
                "Complaint-row totals by normalized manufacturer for the selected scope."
                if not evidence.empty
                else "No complaint rows match the selected filters."
            )
            return {
                "supported": True,
                "intent": "manufacturer_complaint_counts",
                "answer": answer,
                "evidence": evidence,
                "limitation": "These are submitted complaint records, not failure rates.",
            }

        if re.search(r"\b(investigation|investigations|nvs)\b", normalized):
            evidence = self.model_investigation_summary(filters)
            return {
                "supported": True,
                "intent": "investigation_activity",
                "answer": (
                    f"Found {len(evidence):,} vehicle/component/status summary rows."
                ),
                "evidence": evidence,
                "limitation": (
                    "Source rows and distinct NVS IDs are shown separately; campaign "
                    "number co-occurrence alone is not causal evidence."
                ),
            }
        return self._unsupported_question()

    @staticmethod
    def _unsupported_question() -> Dict[str, Any]:
        return {
            "supported": False,
            "intent": None,
            "answer": (
                "That question is outside the approved query set. Try manufacturer "
                "complaint counts, annual complaint increases, available recalls, or "
                "investigation activity."
            ),
            "evidence": pd.DataFrame(),
            "limitation": "No SQL was generated or executed for unsupported questions.",
        }

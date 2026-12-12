"""Explainable early-warning signals based on annual complaint changes."""

import sqlite3
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd


ANOMALY_RESULT_COLUMNS = [
    "make",
    "model",
    "model_year",
    "system_category",
    "severity_tier",
    "complaint_year",
    "total_complaints",
    "total_crashes",
    "total_fires",
    "total_injuries",
    "total_deaths",
    "affected_states_count",
    "previous_period_complaints",
    "complaint_change",
    "complaint_change_pct",
    "velocity_status",
    "existing_recalls_count",
    "crash_rate_pct",
    "fire_rate_pct",
    "mean",
    "std",
    "complaint_z_score",
    "safety_signal_type",
    "urgency_tier",
    "explainable_rationale",
]

_GROUP_COLUMNS = [
    "make",
    "model",
    "model_year",
    "system_category",
    "severity_tier",
]


def _add_period_over_period_metrics(
    df: pd.DataFrame, observed_periods: Iterable[int]
) -> pd.DataFrame:
    """Compare each group to its immediately preceding observed calendar year."""
    result = df.copy()
    observed = {int(period) for period in observed_periods}
    period_counts: Dict[Tuple[Tuple[Any, ...], int], int] = {}

    def group_key(row: Dict[str, Any]) -> Tuple[Any, ...]:
        return tuple(
            None if pd.isna(row[column]) else row[column]
            for column in _GROUP_COLUMNS
        )

    records = result.to_dict("records")
    for row in records:
        key = group_key(row)
        period_counts[(key, int(row["complaint_year"]))] = int(
            row["total_complaints"]
        )

    previous_counts: List[Any] = []
    changes: List[Any] = []
    percentage_changes: List[Any] = []
    statuses: List[str] = []

    for row in records:
        period = int(row["complaint_year"])
        previous_period = period - 1
        if previous_period not in observed:
            previous_counts.append(np.nan)
            changes.append(np.nan)
            percentage_changes.append(np.nan)
            statuses.append("MISSING_PREVIOUS_PERIOD")
            continue

        previous_count = period_counts.get((group_key(row), previous_period), 0)
        change = int(row["total_complaints"]) - previous_count
        previous_counts.append(previous_count)
        changes.append(change)
        percentage_changes.append(
            np.nan if previous_count == 0 else change * 100.0 / previous_count
        )
        statuses.append(
            "ZERO_PREVIOUS_PERIOD" if previous_count == 0 else "COMPARABLE"
        )

    result["previous_period_complaints"] = previous_counts
    result["complaint_change"] = changes
    result["complaint_change_pct"] = percentage_changes
    result["velocity_status"] = statuses
    return result


def _empty_result() -> pd.DataFrame:
    return pd.DataFrame(columns=ANOMALY_RESULT_COLUMNS)


class SafetyAnomalyDetector:
    """Detect annual complaint changes and high-severity complaint clusters."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def detect_safety_signals(
        self,
        min_complaints: int = 15,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
        manufacturer: Optional[str] = None,
        make: Optional[str] = None,
        model: Optional[str] = None,
        system_category: Optional[str] = None,
    ) -> pd.DataFrame:
        """Return period signals within optional warehouse filters."""
        if (start_year is None) != (end_year is None):
            raise ValueError("Both start_year and end_year must be provided together.")
        if start_year is not None and start_year > end_year:
            raise ValueError("start_year must be less than or equal to end_year.")

        complaint_filters = ["dv.model_year BETWEEN 1995 AND 2026", "dd.date_key > 0"]
        complaint_params: List[Any] = []
        if start_year is not None and end_year is not None:
            complaint_filters.append("dd.year BETWEEN ? AND ?")
            complaint_params.extend((start_year - 1, end_year))
        if manufacturer:
            complaint_filters.append("dm.normalized_mfr = ?")
            complaint_params.append(manufacturer)
        if make:
            complaint_filters.append("dv.make = ?")
            complaint_params.append(make)
        if model:
            complaint_filters.append("dv.model = ?")
            complaint_params.append(model)
        if system_category:
            complaint_filters.append("dc.system_category = ?")
            complaint_params.append(system_category)

        manufacturer_join = (
            "JOIN Dim_Manufacturer dm "
            "ON fc.manufacturer_key = dm.manufacturer_key"
            if manufacturer
            else ""
        )
        query = f"""
            SELECT
                dv.make,
                dv.model,
                dv.model_year,
                dc.system_category,
                dc.severity_tier,
                dd.year AS complaint_year,
                COUNT(fc.complaint_key) AS total_complaints,
                COALESCE(SUM(fc.crash_flag), 0) AS total_crashes,
                COALESCE(SUM(fc.fire_flag), 0) AS total_fires,
                COALESCE(SUM(fc.injured_count), 0) AS total_injuries,
                COALESCE(SUM(fc.death_count), 0) AS total_deaths,
                COUNT(DISTINCT fc.geography_key) AS affected_states_count
            FROM Fact_Complaints fc
            JOIN Dim_Vehicle dv ON fc.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fc.component_key = dc.component_key
            JOIN Dim_Date dd ON fc.date_key = dd.date_key
            {manufacturer_join}
            WHERE {" AND ".join(complaint_filters)}
            GROUP BY
                dv.make, dv.model, dv.model_year,
                dc.system_category, dc.severity_tier, dd.year
        """
        df = pd.read_sql_query(query, self.conn, params=tuple(complaint_params))
        if df.empty:
            return _empty_result()

        observed_periods = df["complaint_year"].dropna().astype(int).unique()
        df = _add_period_over_period_metrics(df, observed_periods)
        df = df[df["total_complaints"] >= min_complaints].copy()
        if start_year is not None and end_year is not None:
            df = df[
                df["complaint_year"].between(start_year, end_year)
            ].copy()
        if df.empty:
            return _empty_result()

        recall_filters = []
        recall_params: List[Any] = []
        recall_joins = []
        if start_year is not None and end_year is not None:
            recall_joins.append(
                "JOIN Dim_Date rdd ON fr.recall_date_key = rdd.date_key"
            )
            recall_filters.append("rdd.year BETWEEN ? AND ?")
            recall_params.extend((start_year, end_year))
        if manufacturer:
            recall_joins.append(
                "JOIN Dim_Manufacturer rdm "
                "ON fr.manufacturer_key = rdm.manufacturer_key"
            )
            recall_filters.append("rdm.normalized_mfr = ?")
            recall_params.append(manufacturer)
        if make:
            recall_filters.append("dv.make = ?")
            recall_params.append(make)
        if model:
            recall_filters.append("dv.model = ?")
            recall_params.append(model)
        if system_category:
            recall_filters.append("dc.system_category = ?")
            recall_params.append(system_category)
        recall_where = (
            f"WHERE {' AND '.join(recall_filters)}" if recall_filters else ""
        )
        recall_query = f"""
            SELECT
                dv.make,
                dv.model,
                dv.model_year,
                dc.system_category,
                COUNT(DISTINCT fr.campno) AS existing_recalls_count
            FROM Fact_Recalls fr
            JOIN Dim_Vehicle dv ON fr.vehicle_key = dv.vehicle_key
            JOIN Dim_Component dc ON fr.component_key = dc.component_key
            {" ".join(recall_joins)}
            {recall_where}
            GROUP BY dv.make, dv.model, dv.model_year, dc.system_category
        """
        recall_df = pd.read_sql_query(
            recall_query, self.conn, params=tuple(recall_params)
        )
        df = df.merge(
            recall_df,
            on=["make", "model", "model_year", "system_category"],
            how="left",
        )
        df["existing_recalls_count"] = (
            df["existing_recalls_count"].fillna(0).astype(int)
        )

        df["crash_rate_pct"] = np.round(
            df["total_crashes"] / df["total_complaints"] * 100, 2
        )
        df["fire_rate_pct"] = np.round(
            df["total_fires"] / df["total_complaints"] * 100, 2
        )

        comparable = df[df["complaint_change"].notna()]
        cat_stats = (
            comparable.groupby("system_category")["complaint_change"]
            .agg(["mean", "std"])
            .reset_index()
        )
        if not cat_stats.empty:
            cat_stats["std"] = cat_stats["std"].fillna(
                cat_stats["mean"].abs() * 0.5
            )
            cat_stats["std"] = cat_stats["std"].replace(0, 1)
        df = df.merge(cat_stats, on="system_category", how="left")

        df["complaint_z_score"] = np.nan
        scorable = df["complaint_change"].notna() & df["mean"].notna()
        if scorable.any():
            safe_std = df.loc[scorable, "std"].fillna(
                df.loc[scorable, "mean"].abs() * 0.5
            ).replace(0, 1)
            df.loc[scorable, "complaint_z_score"] = np.round(
                (df.loc[scorable, "complaint_change"] - df.loc[scorable, "mean"])
                / safe_std,
                2,
            )

        signals = []
        urgency_levels = []
        explanations = []

        for _, row in df.iterrows():
            z_score = row["complaint_z_score"]
            crashes = row["total_crashes"]
            fires = row["total_fires"]
            injuries = row["total_injuries"]
            recalls = row["existing_recalls_count"]
            complaints = row["total_complaints"]
            year = int(row["complaint_year"])
            previous_year = year - 1
            change = row["complaint_change"]
            previous_count = row["previous_period_complaints"]
            pct_change = row["complaint_change_pct"]

            if (crashes >= 10 or fires >= 5 or injuries >= 8) and recalls == 0:
                urgency = "CRITICAL / UNADDRESSED"
                signal = "ELEVATED SEVERITY CLUSTER (NO RECALL ON RECORD)"
                reason = (
                    f"In {year}, this cluster had {crashes} crashes, {fires} fires, "
                    f"and {injuries} injuries reported without a corresponding "
                    "recall campaign on record."
                )
            elif (
                pd.notna(change)
                and change > 0
                and pd.notna(z_score)
                and z_score >= 2.5
            ):
                urgency = "HIGH ANOMALY"
                signal = "STATISTICAL YEAR-OVER-YEAR COMPLAINT INCREASE"
                if pd.notna(pct_change):
                    change_detail = (
                        f"increased by {int(change)} ({pct_change:.1f}%) from "
                        f"{int(previous_count)} in {previous_year}"
                    )
                else:
                    change_detail = (
                        f"increased by {int(change)} from zero in {previous_year}; "
                        "percentage change is undefined"
                    )
                reason = (
                    f"Complaint records {change_detail}. The increase is "
                    f"{z_score} standard deviations above the category baseline "
                    f"mean change ({row['mean']:.1f})."
                )
            elif crashes >= 5 or fires >= 3:
                urgency = "ELEVATED SIGNAL"
                signal = "HAZARD CONCENTRATION SIGNAL"
                reason = (
                    f"In {year}, this cluster had {crashes} crashes "
                    f"({row['crash_rate_pct']}%), {fires} fires, and "
                    f"{injuries} injuries reported."
                )
            elif row["velocity_status"] == "MISSING_PREVIOUS_PERIOD":
                urgency = "INSUFFICIENT HISTORY"
                signal = "PREVIOUS PERIOD UNAVAILABLE"
                reason = (
                    f"No comparable complaint data is available for {previous_year}; "
                    f"the {year} count of {complaints} has no velocity score."
                )
            elif recalls > 0:
                urgency = "MONITORED CAMPAIGN"
                signal = "RECALL-ASSOCIATED FIELD REPORTING"
                reason = (
                    f"{complaints} complaints were recorded in {year}; "
                    f"{recalls} recall campaigns are on record for this vehicle "
                    "and component group."
                )
            else:
                urgency = "ROUTINE INQUIRY"
                signal = "MONITORED FIELD ACTIVITY"
                reason = (
                    f"No elevated annual complaint increase or severity threshold "
                    f"was met for {year} (change Z-score={z_score})."
                )

            signals.append(signal)
            urgency_levels.append(urgency)
            explanations.append(reason)

        df["safety_signal_type"] = signals
        df["urgency_tier"] = urgency_levels
        df["explainable_rationale"] = explanations

        tier_order = {
            "CRITICAL / UNADDRESSED": 0,
            "HIGH ANOMALY": 1,
            "ELEVATED SIGNAL": 2,
            "INSUFFICIENT HISTORY": 3,
            "MONITORED CAMPAIGN": 4,
            "ROUTINE INQUIRY": 5,
        }
        df["sort_rank"] = df["urgency_tier"].map(tier_order).fillna(6)
        df = df.sort_values(
            by=["sort_rank", "total_crashes", "total_complaints"],
            ascending=[True, False, False],
        ).drop(columns=["sort_rank"])
        return df[ANOMALY_RESULT_COLUMNS]

    def get_signal_summary(self) -> Dict[str, Any]:
        """Return a stable summary shape, including when no signals are present."""
        signals_df = self.detect_safety_signals(min_complaints=10)
        return {
            "total_signals_flagged": len(signals_df),
            "critical_unaddressed_clusters": int(
                (signals_df["urgency_tier"] == "CRITICAL / UNADDRESSED").sum()
            ),
            "statistical_velocity_spikes": int(
                signals_df["complaint_z_score"].ge(2.5).fillna(False).sum()
            ),
            "elevated_hazard_clusters": int(
                (signals_df["urgency_tier"] == "ELEVATED SIGNAL").sum()
            ),
            "monitored_recalls": int(
                (signals_df["urgency_tier"] == "MONITORED CAMPAIGN").sum()
            ),
            "insufficient_history_clusters": int(
                (signals_df["urgency_tier"] == "INSUFFICIENT HISTORY").sum()
            ),
        }

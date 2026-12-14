"""Full, deterministic CSV exports for Power BI and reproducible analysis."""

import hashlib
import json
from pathlib import Path
import pandas as pd
from pakistan.build import DATA, DB
from pakistan.queries import connect


def export(path=DB, output=None):
    output = Path(output or DATA / "exports")
    output.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    manifest = []
    try:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        for table in tables:
            frame = pd.read_sql_query(f'SELECT * FROM "{table}" ORDER BY 1', conn)
            destination = output / f"{table}.csv"
            frame.to_csv(destination, index=False)
            manifest.append(
                {
                    "file": destination.name,
                    "rows": len(frame),
                    "scope": "full_table_or_view",
                    "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
                }
            )
        (output / "export_manifest.json").write_text(json.dumps(manifest, indent=2))
    finally:
        conn.close()
    return manifest


if __name__ == "__main__":
    print(json.dumps(export(), indent=2))

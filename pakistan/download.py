"""Download complete public resources, retaining source metadata and checksums."""

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "pakistan"
RAW = DATA / "raw"
SOURCES = json.loads((Path(__file__).with_name("sources.json")).read_text())


def get(url, **kwargs):
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=60, **kwargs)
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def download(refresh=False):
    RAW.mkdir(parents=True, exist_ok=True)
    manifest_path = DATA / "download_manifest.json"
    old = (
        {r["id"]: r for r in json.loads(manifest_path.read_text())}
        if manifest_path.exists()
        else {}
    )
    manifest = []
    for source in SOURCES:
        suffix = {"zip": "zip", "ckan": "json", "pdf": "pdf", "html": "html", "xlsx": "xlsx"}[
            source["kind"]
        ]
        path = RAW / f"{source['id']}.{suffix}"
        if not refresh and path.exists() and source["id"] in old:
            entry = old[source["id"]]
            if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
                raise ValueError(f"Cached source checksum mismatch: {path}")
            manifest.append(entry)
            continue
        print(f"Downloading {source['title']}", flush=True)
        count = None
        if source["kind"] == "ckan":
            records = []
            total = None
            while total is None or len(records) < total:
                result = get(
                    "https://opendata.com.pk/api/3/action/datastore_search",
                    params={
                        "resource_id": source["resource_id"],
                        "offset": len(records),
                        "limit": 5000,
                        "sort": "_id asc",
                    },
                ).json()
                if not result.get("success"):
                    raise ValueError(f"CKAN failed: {source['id']}")
                batch = result["result"]
                total = batch["total"]
                if not batch["records"]:
                    raise ValueError("Incomplete pagination")
                records.extend(batch["records"])
            if len(records) != total or len({r["_id"] for r in records}) != total:
                raise ValueError("Inconsistent source pagination")
            payload = json.dumps(records, ensure_ascii=False).encode()
            count = len(records)
        else:
            payload = get(source["url"]).content
            if source["kind"] == "zip":
                from pakistan.rawalpindi import records
                count = sum(1 for _ in records(payload))
                if not count:
                    raise ValueError("Empty Rawalpindi archive")
            if source["kind"] == "pdf" and not payload.startswith(b"%PDF"):
                raise ValueError("Expected PDF")
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_bytes(payload)
        temp.replace(path)
        entry = {
            **source,
            "file": str(path.relative_to(ROOT)),
            "rows_downloaded": count,
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        manifest.append(entry)
        manifest_path.write_text(
            json.dumps(
                manifest
                + [v for k, v in old.items() if k not in {m["id"] for m in manifest}],
                indent=2,
            )
        )
    manifest_path.write_text(json.dumps(manifest, indent=2))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    download(parser.parse_args().refresh)

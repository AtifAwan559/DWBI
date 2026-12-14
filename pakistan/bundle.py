"""Package the installed snapshot, full CSV exports and provenance for local use."""

import json
from zipfile import ZipFile, ZIP_DEFLATED
from pakistan.build import DATA, DB, ROOT


def bundle():
    destination = DATA / "pakistan_dataset_bundle.zip"
    manifest = json.loads((DATA / "download_manifest.json").read_text())
    files = [ROOT / item["file"] for item in manifest]
    files += [DB, DATA / "download_manifest.json", DATA / "validation_report.json"]
    files += sorted((DATA / "exports").glob("*"))
    files += [
        ROOT / "README.md",
        ROOT / "docs/pakistan_model.md",
        ROOT / "pakistan/sources.json",
        ROOT / "sql/05_schema_pakistan.sql",
    ]
    with ZipFile(destination.with_suffix(".tmp"), "w", ZIP_DEFLATED) as archive:
        for file in files:
            archive.write(file, file.relative_to(ROOT))
    destination.with_suffix(".tmp").replace(destination)
    return destination


if __name__ == "__main__":
    print(bundle())

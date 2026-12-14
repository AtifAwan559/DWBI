"""Download, build, validate and export the Pakistan project."""

import argparse
from pakistan.download import download
from pakistan.build import build
from pakistan.export import export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh", action="store_true", help="Re-download registered public sources"
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Rebuild from checksum-verified cached downloads",
    )
    args = parser.parse_args()
    if args.refresh and args.offline:
        parser.error("--refresh and --offline are mutually exclusive")
    if not args.offline:
        download(refresh=args.refresh)
    report = build()
    outputs = export()
    print(
        f"Built {sum(report['counts'].values()):,} fact rows; exported {len(outputs)} full datasets."
    )


if __name__ == "__main__":
    main()

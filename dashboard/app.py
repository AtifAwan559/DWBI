"""Dashboard entry point. Pakistan is the default; the US project is retained."""

import os
from pathlib import Path
import runpy
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if os.getenv("WAREHOUSE_PROFILE", "pakistan").lower() == "us":
    runpy.run_path(str(Path(__file__).with_name("us_app.py")), run_name="__main__")
else:
    from dashboard.pakistan_app import main

    main()

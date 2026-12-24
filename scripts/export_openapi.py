"""Write backend/openapi.json, the contract the frontend types are generated from.

    python -m scripts.export_openapi [--check]
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app  # noqa: E402

TARGET = ROOT / "backend" / "openapi.json"


def main() -> int:
    contract = json.dumps(app.openapi(), indent=1, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        if TARGET.read_text(encoding="utf-8") != contract:
            print("backend/openapi.json is out of date. Run: python -m scripts.export_openapi", file=sys.stderr)
            return 1
        return 0
    TARGET.write_text(contract, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

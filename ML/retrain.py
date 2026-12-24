"""Retrain both models: ``python -m ML.retrain``.

Exits non-zero if either fails. The API reads the artifacts at start-up, so restart it (or
redeploy) afterwards.
"""

import sys
import traceback

from ML import train_forecast, train_segmentation


def main() -> int:
    failed = []
    for trainer in (train_forecast, train_segmentation):
        try:
            trainer.main()
        except Exception:
            traceback.print_exc()
            failed.append(trainer.__name__)
    if failed:
        print("FAILED:", ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

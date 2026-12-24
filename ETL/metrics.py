"""Run metrics: per-table row counts written to a small CSV report."""

import csv
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class TableMetric:
    table: str
    rows: int
    warnings: int


def write_report(metrics: list[TableMetric], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["table", "rows", "warnings"])
        writer.writeheader()
        writer.writerows(asdict(m) for m in metrics)

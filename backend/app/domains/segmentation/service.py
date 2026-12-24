"""Serves the artifacts written by ML/train_segmentation.py. No model runs in the API."""

from functools import lru_cache
from pathlib import Path

from app.domains.segmentation.schemas import SegmentationResponse

ARTIFACT = Path(__file__).resolve().parents[2] / "ml" / "segmentation" / "segmentation.json"


@lru_cache
def get_segmentation() -> SegmentationResponse:
    return SegmentationResponse.model_validate_json(ARTIFACT.read_bytes())

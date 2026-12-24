from fastapi import APIRouter

from app.domains.segmentation.schemas import SegmentationResponse
from app.domains.segmentation.service import get_segmentation
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/segmentation", tags=["Segmentation (ML)"])


@router.get("")
async def segmentation() -> APIResponse[SegmentationResponse]:
    """K-Means personas, quality metrics and a sampled 3-D PCA projection (whole platform)."""
    return APIResponse(data=get_segmentation())

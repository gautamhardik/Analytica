from pydantic import BaseModel


class Persona(BaseModel):
    cluster_id: int
    persona: str
    description: str
    customer_count: int
    customer_share_pct: float
    total_revenue: float
    revenue_share_pct: float
    avg_revenue: float
    avg_order_value: float
    avg_orders: float
    avg_items: float
    avg_recency_days: float
    avg_confidence: float
    top_categories: list[str]
    recommended_action: str


class SegmentationMetadata(BaseModel):
    model_version: str
    training_date: str
    reference_date: str
    total_customers: int
    clusters: int
    silhouette_score: float
    davies_bouldin: float
    calinski_harabasz: float
    stability_ari: float


class ClusterPoint(BaseModel):
    pc1: float
    pc2: float
    pc3: float
    cluster_id: int
    confidence: float


class SegmentationResponse(BaseModel):
    metadata: SegmentationMetadata
    personas: list[Persona]
    projection: list[ClusterPoint]

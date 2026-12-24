"""Cluster customers into personas and export them for the API.

    python -m ML.train_segmentation

Purchase features per customer are log-scaled, standardised and reduced with PCA, then
clustered with K-Means. K is the value between 4 and 8 with the best silhouette score.
"""

import csv
import gzip
import io
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import polars as pl
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text

from ETL.config import get_db_engine

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend" / "app" / "ml" / "segmentation"
SEED = 42
MODEL_VERSION = "2.0"
K_RANGE = range(4, 9)
SAMPLE_SIZE = 10_000
PROJECTION_POINTS = 3_000

CUSTOMER_SQL = """
    SELECT c.customer_unique_id, COUNT(DISTINCT f.order_id) AS orders,
           SUM(f.total_sales_amount) AS revenue, SUM(f.quantity) AS items,
           COUNT(DISTINCT COALESCE(p.product_category_name_english, 'uncategorized')) AS categories,
           AVG(f.freight_value) AS avg_freight, MIN(d.full_date) AS first_order, MAX(d.full_date) AS last_order
    FROM fact_sales f
    JOIN dim_customer c ON c.customer_key = f.customer_key
    JOIN dim_product p ON p.product_key = f.product_key
    JOIN dim_date d ON d.date_key = f.purchase_date_key
    GROUP BY c.customer_unique_id
    ORDER BY c.customer_unique_id
"""
CATEGORY_SQL = """
    SELECT c.customer_unique_id, p.product_category_name_english AS category
    FROM fact_sales f
    JOIN dim_customer c ON c.customer_key = f.customer_key
    JOIN dim_product p ON p.product_key = f.product_key
    WHERE p.product_category_name_english IS NOT NULL
    GROUP BY c.customer_unique_id, p.product_category_name_english
"""
FEATURES = ["recency_days", "orders", "revenue", "avg_order_value", "items_per_order", "categories",
            "avg_freight", "tenure_days"]

PERSONAS = {
    "Loyal Repeat Buyers": (
        "Came back for at least a second order.",
        "Reward the next order and ask for referrals; this is the only group with a proven habit."),
    "Basket Builders": (
        "Bought several items in a single order.",
        "Offer bundles and free-shipping thresholds that suit multi-item orders."),
    "Big-Ticket Buyers": (
        "One order with an above-average value.",
        "Follow up with accessories and care products for what they bought."),
    "Everyday Buyers": (
        "One small order.",
        "Keep contact cheap: a low-cost second-purchase offer in the same category."),
}


def query(sql: str) -> pl.DataFrame:
    with get_db_engine().connect() as conn:
        rows = conn.execute(text(sql))
        return pl.DataFrame(rows.fetchall(), schema=list(rows.keys()), orient="row", infer_schema_length=None)


def customer_features(raw: pl.DataFrame) -> tuple[pl.DataFrame, date]:
    """Purchase behaviour per customer; recency counts back from the last day in the data."""
    reference = raw["last_order"].max() + timedelta(days=1)
    df = raw.with_columns(
        pl.col("orders", "items", "categories").cast(pl.Int64), pl.col("revenue", "avg_freight").cast(pl.Float64),
    ).with_columns(
        (pl.lit(reference) - pl.col("last_order")).dt.total_days().alias("recency_days"),
        (pl.col("last_order") - pl.col("first_order")).dt.total_days().alias("tenure_days"),
        (pl.col("revenue") / pl.col("orders")).alias("avg_order_value"),
        (pl.col("items") / pl.col("orders")).alias("items_per_order"),
    )
    return df, reference


def name_personas(profiles: list[dict], average_revenue: float) -> list[str]:
    """Name each cluster after what sets it apart. Names must be unique.

    Recency is reported but not used: the clusters differ by under two weeks on average, so
    calling one of them "dormant" or "churned" would be wrong.
    """
    names = []
    for p in profiles:
        if p["avg_orders"] >= 1.5:
            names.append("Loyal Repeat Buyers")
        elif p["avg_items"] >= 1.5:
            names.append("Basket Builders")
        elif p["avg_revenue"] >= average_revenue:
            names.append("Big-Ticket Buyers")
        else:
            names.append("Everyday Buyers")
    for name in set(names):
        same = sorted((i for i, n in enumerate(names) if n == name), key=lambda i: -profiles[i]["avg_revenue"])
        for rank, i in enumerate(same[1:], start=2):
            names[i] = f"{name} {rank}"
    return names


def choose_k(points: np.ndarray) -> int:
    scores = {}
    for k in K_RANGE:
        labels = KMeans(k, random_state=SEED, n_init=5).fit_predict(points)
        scores[k] = silhouette_score(points, labels)
        print(f"  K={k}  silhouette {scores[k]:.4f}")
    return max(scores, key=scores.__getitem__)


def stability(points: np.ndarray, labels: np.ndarray, k: int, rng: np.random.Generator) -> float:
    """Mean agreement (adjusted Rand index) between the model and refits on random halves."""
    scores = []
    for seed in range(5):
        half = rng.choice(len(points), len(points) // 2, replace=False)
        refit = KMeans(k, random_state=seed, n_init=5).fit(points[half])
        scores.append(adjusted_rand_score(labels, refit.predict(points)))
    return float(np.mean(scores))


def confidence(distances: np.ndarray) -> np.ndarray:
    """1 at a cluster centre, 0 half way to the nearest other centre."""
    nearest = np.sort(distances, axis=1)[:, :2]
    return 1 - nearest[:, 0] / np.maximum(nearest[:, 1], 1e-9)


def main() -> None:
    df, reference = customer_features(query(CUSTOMER_SQL))
    print(f"{df.height:,} customers")
    scaled = StandardScaler().fit_transform(np.log1p(df.select(FEATURES).to_numpy().astype(float)))
    points = PCA(n_components=0.9, random_state=SEED).fit_transform(scaled)
    rng = np.random.default_rng(SEED)
    sample = rng.choice(len(points), min(SAMPLE_SIZE, len(points)), replace=False)

    k = choose_k(points[sample])
    model = KMeans(k, random_state=SEED, n_init=10).fit(points)
    labels = model.labels_
    df = df.with_columns(pl.Series("cluster_id", labels), pl.Series("confidence", confidence(model.transform(points))))

    profiles = df.group_by("cluster_id").agg(
        pl.len().alias("customer_count"), pl.col("revenue").sum().alias("total_revenue"),
        pl.col("revenue").mean().alias("avg_revenue"), pl.col("avg_order_value").mean(),
        pl.col("orders").mean().alias("avg_orders"), pl.col("items_per_order").mean().alias("avg_items"),
        pl.col("recency_days").mean().alias("avg_recency_days"), pl.col("confidence").mean().alias("avg_confidence"),
    ).sort("cluster_id").to_dicts()
    names = name_personas(profiles, df["revenue"].mean())

    categories = query(CATEGORY_SQL).join(df.select("customer_unique_id", "cluster_id"), on="customer_unique_id")
    revenue, customers = df["revenue"].sum(), df.height
    personas = []
    for profile, name in zip(profiles, names, strict=True):
        description, action = PERSONAS[next(base for base in PERSONAS if name.startswith(base))]
        top = (categories.filter(pl.col("cluster_id") == profile["cluster_id"]).group_by("category").len()
               .sort(["len", "category"], descending=[True, False]).head(5)["category"].to_list())
        personas.append({
            **{key: round(v, 3) if isinstance(v, float) else v for key, v in profile.items()},
            "persona": name, "description": description, "recommended_action": action, "top_categories": top,
            "customer_share_pct": round(profile["customer_count"] / customers * 100, 2),
            "revenue_share_pct": round(profile["total_revenue"] / revenue * 100, 2),
        })
        print(f"  {name:<22} {profile['customer_count']:>7,} customers  R$ {profile['avg_revenue']:8.2f} avg  "
              f"{profile['avg_orders']:.2f} orders  {profile['avg_items']:.2f} items  "
              f"{profile['avg_recency_days']:.0f} days ago")

    space = PCA(n_components=3, random_state=SEED).fit_transform(scaled)
    shown = np.sort(rng.choice(customers, min(PROJECTION_POINTS, customers), replace=False))
    artifact = {
        "metadata": {
            "model_version": MODEL_VERSION, "training_date": str(date.today()), "reference_date": str(reference),
            "total_customers": customers, "clusters": k,
            "silhouette_score": round(float(silhouette_score(points[sample], labels[sample])), 4),
            "davies_bouldin": round(float(davies_bouldin_score(points[sample], labels[sample])), 4),
            "calinski_harabasz": round(float(calinski_harabasz_score(points[sample], labels[sample])), 1),
            "stability_ari": round(stability(points[sample], labels[sample], k, rng), 4),
        },
        "personas": personas,
        "projection": [
            {"pc1": round(float(a), 3), "pc2": round(float(b), 3), "pc3": round(float(c), 3),
             "cluster_id": int(labels[i]), "confidence": round(float(df["confidence"][int(i)]), 3)}
            for i, (a, b, c) in zip(shown, space[shown], strict=True)
        ],
    }
    print(artifact["metadata"])

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "segmentation.json").write_text(json.dumps(artifact), encoding="utf-8")
    # mtime=0 keeps the file identical when nothing changed.
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["customer_unique_id", "cluster_id", "persona", "confidence_score", "model_version"])
    for customer, cluster, score in df.select("customer_unique_id", "cluster_id", "confidence").iter_rows():
        writer.writerow([customer, cluster, names[cluster], round(score, 4), MODEL_VERSION])
    (OUT / "assignments.csv.gz").write_bytes(gzip.compress(buffer.getvalue().encode(), mtime=0))


if __name__ == "__main__":
    main()

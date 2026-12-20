"""Strict Pydantic v2 contracts shared by analytics exports, FastAPI responses, and evals."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SnapshotMetadata(BaseModel):
    generated_at: str
    database_engine: str = "sqlite"
    schema_version: int
    period_days: int
    dataset_notice: str

class KpiSummary(BaseModel):
    total_revenue: float
    gross_profit: float
    gross_margin_pct: float
    total_orders: int
    avg_order_value: float
    units_sold: int
    total_customers: int
    active_shoppers: int
    total_products: int
    low_stock_products: int
    critical_stock_products: int
    total_views: int
    total_cart_adds: int
    view_to_cart_rate: float
    cart_to_order_rate: float
    abandoned_carts: int
    abandoned_value: float

class DailyTrendPoint(BaseModel):
    date: str
    orders: int
    revenue: float
    units_sold: int
    views: int

class CategoryMetric(BaseModel):
    slug: str
    name: str
    revenue: float
    gross_profit: float
    gross_margin_pct: float
    revenue_share_pct: float
    orders: int
    units_sold: int
    views: int
    cart_adds: int
    conversion_pct: float

class ProductMetric(BaseModel):
    product_id: int
    sku: str
    name: str
    category: str
    category_slug: str
    subcategory: str
    unit_price: float
    unit_cost: float
    stock_qty: int
    reorder_point: int
    image_path: str
    views: int
    cart_adds: int
    units_sold: int
    revenue: float
    gross_profit: float
    view_to_cart_pct: float
    conversion_pct: float
    days_of_cover: float
    stock_status: Literal["critical", "low", "healthy"]

class SegmentSummary(BaseModel):
    segment: Literal["vip", "active", "new", "inactive"]
    customers: int
    revenue: float
    share_pct: float

class CustomerRfm(BaseModel):
    customer_id: int
    full_name: str
    email: str
    country_code: str
    segment: Literal["vip", "active", "new", "inactive"]
    orders_count: int
    units_purchased: int
    total_spend: float
    avg_order_value: float
    views_count: int
    recency_days: int
    rfm_score: int
    last_order_date: str | None = None

class IngestionRunRecord(BaseModel):
    id: int
    filename: str
    file_sha256: str
    rows_read: int
    rows_accepted: int
    rows_deduplicated: int
    rows_rejected: int
    status: str
    created_at: str

class AnalyticsSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metadata: SnapshotMetadata
    kpis: KpiSummary
    daily_trend: list[DailyTrendPoint]
    categories: list[CategoryMetric]
    products: list[ProductMetric]
    segments: list[SegmentSummary]
    customers: list[CustomerRfm]
    ingestion_runs: list[IngestionRunRecord]
    sample_messy_csv: str

class CleanedOrderRow(BaseModel):
    row_number: int
    order_code: str
    order_date: str
    customer_email: str
    customer_name: str
    country_code: str
    sku: str
    quantity: int
    unit_price: float
    discount: float
    line_total: float
    status: Literal["paid", "pending", "cancelled"]

class RejectedRow(BaseModel):
    row_number: int
    field: str
    reason: str
    raw_values: dict[str, str] = Field(default_factory=dict)

class CleaningReport(BaseModel):
    filename: str
    file_sha256: str
    dry_run: bool
    status: Literal["completed", "partial", "dry_run", "failed"]
    rows_read: int
    rows_accepted: int
    rows_deduplicated: int
    rows_rejected: int
    orders_inserted: int = 0
    column_mapping: dict[str, str] = Field(default_factory=dict)
    valid_rows: list[CleanedOrderRow] = Field(default_factory=list)
    rejected_rows: list[RejectedRow] = Field(default_factory=list)
    quarantine_path: str | None = None

class EvalCheck(BaseModel):
    name: str
    passed: bool
    detail: str

class EvalReport(BaseModel):
    passed: bool
    total_checks: int
    passed_checks: int
    checks: list[EvalCheck]

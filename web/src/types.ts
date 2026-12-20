export interface SnapshotMetadata {
  generated_at: string;
  database_engine: string;
  schema_version: number;
  period_days: number;
  dataset_notice: string;
}

export interface KpiSummary {
  total_revenue: number;
  gross_profit: number;
  gross_margin_pct: number;
  total_orders: number;
  avg_order_value: number;
  units_sold: number;
  total_customers: number;
  active_shoppers: number;
  total_products: number;
  low_stock_products: number;
  critical_stock_products: number;
  total_views: number;
  total_cart_adds: number;
  view_to_cart_rate: number;
  cart_to_order_rate: number;
  abandoned_carts: number;
  abandoned_value: number;
}

export interface DailyTrendPoint {
  date: string;
  orders: number;
  revenue: number;
  units_sold: number;
  views: number;
}

export interface CategoryMetric {
  slug: string;
  name: string;
  revenue: number;
  gross_profit: number;
  gross_margin_pct: number;
  revenue_share_pct: number;
  orders: number;
  units_sold: number;
  views: number;
  cart_adds: number;
  conversion_pct: number;
}

export type StockStatus = "critical" | "low" | "healthy";

export interface ProductMetric {
  product_id: number;
  sku: string;
  name: string;
  category: string;
  category_slug: string;
  subcategory: string;
  unit_price: number;
  unit_cost: number;
  stock_qty: number;
  reorder_point: number;
  image_path: string;
  views: number;
  cart_adds: number;
  units_sold: number;
  revenue: number;
  gross_profit: number;
  view_to_cart_pct: number;
  conversion_pct: number;
  days_of_cover: number;
  stock_status: StockStatus;
}

export type SegmentName = "vip" | "active" | "new" | "inactive";

export interface SegmentSummary {
  segment: SegmentName;
  customers: number;
  revenue: number;
  share_pct: number;
}

export interface CustomerRfm {
  customer_id: number;
  full_name: string;
  email: string;
  country_code: string;
  segment: SegmentName;
  orders_count: number;
  units_purchased: number;
  total_spend: number;
  avg_order_value: number;
  views_count: number;
  recency_days: number;
  rfm_score: number;
  last_order_date: string | null;
}

export interface IngestionRunRecord {
  id: number;
  filename: string;
  file_sha256: string;
  rows_read: number;
  rows_accepted: number;
  rows_deduplicated: number;
  rows_rejected: number;
  status: string;
  created_at: string;
}

export interface AnalyticsSnapshot {
  metadata: SnapshotMetadata;
  kpis: KpiSummary;
  daily_trend: DailyTrendPoint[];
  categories: CategoryMetric[];
  products: ProductMetric[];
  segments: SegmentSummary[];
  customers: CustomerRfm[];
  ingestion_runs: IngestionRunRecord[];
  sample_messy_csv: string;
}

export interface CleanedOrderRow {
  row_number: number;
  order_code: string;
  order_date: string;
  customer_email: string;
  customer_name: string;
  country_code: string;
  sku: string;
  quantity: number;
  unit_price: number;
  discount: number;
  line_total: number;
  status: "paid" | "pending" | "cancelled";
}

export interface RejectedRow {
  row_number: number;
  field: string;
  reason: string;
  raw_values: Record<string, string>;
}

export interface CleaningReport {
  filename: string;
  file_sha256: string;
  dry_run: boolean;
  status: "completed" | "partial" | "dry_run" | "failed";
  rows_read: number;
  rows_accepted: number;
  rows_deduplicated: number;
  rows_rejected: number;
  orders_inserted?: number;
  column_mapping: Record<string, string>;
  valid_rows: CleanedOrderRow[];
  rejected_rows: RejectedRow[];
}

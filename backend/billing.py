"""Module 2 (Approach 1): exact cost of pipeline runs from the billing export.

The BigQuery query at the bottom only finds the rows; the plain functions above
it do the maths, so pytest can check them without Google. Each billing row is a
plain dict:

    {"run_id": "3022963184546873344", "pipeline": "sample-training" or None,
     "sku_description": "Vertex AI: Training/Pipelines on E2 Instance Core running in Mumbai",
     "currency": "INR",
     "cost": 0.250645,                 # before credits
     "currency_conversion_rate": 95.98875,  # export currency per 1 USD, on that day
     "credits": -0.250645,             # negative or 0
     "invoice_month": "202610",
     "usage_start": "2026-10-27T10:00:00Z", "usage_end": "2026-10-27T11:00:00Z"}

Costs stay in the export currency (e.g. INR); *_usd values are converted row by
row so they can be compared with the USD estimate. No rounding here: the
frontend rounds for display.
"""

from datetime import date, datetime, timedelta

from google.cloud import bigquery

CATEGORIES = ["compute", "storage", "network", "accelerator"]


def cost_category(sku_description):
    """Sort a billing SKU into accelerator / network / storage / compute."""
    text = sku_description.lower()
    # Most specific first: a GPU SKU name may also mention other words.
    if any(word in text for word in ["gpu", "tpu", "nvidia"]):
        return "accelerator"
    if any(word in text for word in ["network", "egress"]):
        return "network"
    if any(word in text for word in [" pd", "disk", "storage"]):
        return "storage"
    # Includes the per-run pipeline fee, which the estimate also counts as Compute.
    return "compute"


def is_run_fee(sku_description):
    """True for the per-run pipeline fee, which belongs to the run, not to a step."""
    return "pipeline job count" in sku_description.lower()


def row_cost_usd(row):
    """One row's cost in USD, using that row's own exchange rate."""
    # Never one average rate: a run's rows can come from days with different rates.
    return row["cost"] / row["currency_conversion_rate"]


def billing_period_label(invoice_month):
    """"202610" -> "October 2026"."""
    return datetime.strptime(invoice_month, "%Y%m").strftime("%B %Y")


def summarize_billing_rows(rows):
    """Total and per-category cost of one run's billing rows (None if there are none)."""
    if not rows:
        return None
    summary = {f"{category}_cost": 0 for category in CATEGORIES}
    for row in rows:
        summary[f"{cost_category(row['sku_description'])}_cost"] += row["cost"]

    invoice_months = sorted({row["invoice_month"] for row in rows})
    return {
        "total_cost": sum(row["cost"] for row in rows),
        **summary,
        "currency": rows[0]["currency"],
        "total_cost_usd": sum(row_cost_usd(row) for row in rows),
        "credits": sum(row["credits"] for row in rows),
        "billing_period": ", ".join(billing_period_label(month) for month in invoice_months),
        # ISO time strings sort the same way as the times they stand for.
        "usage_start": min(row["usage_start"] for row in rows),
        "usage_end": max(row["usage_end"] for row in rows),
    }


def allocate_to_tasks(rows, estimated_tasks):
    """Share a run's actual cost out over its steps, by each step's estimated share."""
    # Billing rows carry no step name, so we split by the estimate instead.
    fee_rows = [row for row in rows if is_run_fee(row["sku_description"])]
    training_rows = [row for row in rows if not is_run_fee(row["sku_description"])]
    training_cost = sum(row["cost"] for row in training_rows)
    training_usd = sum(row_cost_usd(row) for row in training_rows)
    estimated_total = sum(task["total_cost"] for task in estimated_tasks)

    entries = []
    for task in estimated_tasks:
        # Nothing to share by (all estimates 0): steps get 0, the cost stays at run level.
        share = task["total_cost"] / estimated_total if estimated_total else 0
        entries.append({
            "task_name": task["task_name"],
            "actual_cost": training_cost * share,
            "actual_cost_usd": training_usd * share,
        })

    # Nothing to share by: the training cost stays at run level.
    run_level_cost = 0 if estimated_total else training_cost
    run_level_usd = 0 if estimated_total else training_usd
    entries.append({
        "task_name": "Run level",
        "actual_cost": sum(row["cost"] for row in fee_rows) + run_level_cost,
        "actual_cost_usd": sum(row_cost_usd(row) for row in fee_rows) + run_level_usd,
    })
    return entries


def add_up_by(rows, key_name, key_of_row):
    """Total cost per key (e.g. per day), sorted by key. Keys with no rows are left out."""
    totals = {}
    for row in rows:
        key = key_of_row(row)
        if key not in totals:
            totals[key] = {key_name: key, "cost": 0, "cost_usd": 0}
        totals[key]["cost"] += row["cost"]
        totals[key]["cost_usd"] += row_cost_usd(row)
    return [totals[key] for key in sorted(totals)]


def daily_trend(rows):
    """Cost per day. Days are UTC on purpose: the export and invoice months use UTC."""
    return add_up_by(rows, "date", lambda row: row["usage_start"][:10])


def monthly_trend(rows):
    """Cost per month (UTC), e.g. "2026-10"."""
    return add_up_by(rows, "month", lambda row: row["usage_start"][:7])


def cost_per_pipeline(rows):
    """Cost and number of runs per pipeline (the PRD's "aggregate by Pipeline ID")."""
    totals = add_up_by(rows, "pipeline", lambda row: row["pipeline"] or "unknown")
    for entry in totals:
        run_ids = {row["run_id"] for row in rows if (row["pipeline"] or "unknown") == entry["pipeline"]}
        entry["runs"] = len(run_ids)
    return totals


def run_partition_window(create_time):
    """Days of the billing table to read for one run, as (from_date, to_date); to_date is exclusive."""
    created = date.fromisoformat(create_time[:10])
    # 1 day before covers time zones; 5 days after covers billing rows that arrive late.
    return str(created - timedelta(days=1)), str(created + timedelta(days=5))


def trends_partition_window(today):
    """The last 90 days including today, as (from_date, to_date); to_date is exclusive."""
    return str(today - timedelta(days=89)), str(today + timedelta(days=1))


# --- BigQuery query ---

# BigQuery refuses a query that would bill more than 100 MB instead of charging;
# worst case about $0.0006.
MAX_BYTES_BILLED = 100_000_000

# A table name can't be a query parameter, so {table} comes from config.yaml,
# which only the owner edits. All values are parameters (@run_id, ...), which
# protects against SQL injection.
# - _PARTITIONTIME: BigQuery reads only the days asked for, not the whole table.
# - Grouping by rate and day keeps rows with different exchange rates apart
#   and keeps the daily trend correct.
# - project.id = @project_id: an export can hold several projects (e.g. an organisation-wide
#   table), so only this portal's project is counted.
# - run_id '' means all runs (used by the trends).
BILLING_QUERY = """
WITH billing AS (
  SELECT
    (SELECT value FROM UNNEST(labels) WHERE key = 'vertex-ai-pipelines-run-billing-id') AS run_id,
    (SELECT value FROM UNNEST(labels) WHERE key = 'pipeline') AS pipeline,
    sku.description AS sku_description,
    currency, cost, currency_conversion_rate,
    (SELECT IFNULL(SUM(c.amount), 0) FROM UNNEST(credits) AS c) AS credits,
    invoice.month AS invoice_month,
    DATE(usage_start_time) AS usage_date,
    usage_start_time, usage_end_time
  FROM `{table}`
  WHERE _PARTITIONTIME >= TIMESTAMP(@from_date)
    AND _PARTITIONTIME < TIMESTAMP(@to_date)
    AND service.description = 'Vertex AI'
    AND project.id = @project_id
)
SELECT run_id, pipeline, sku_description, currency, currency_conversion_rate, invoice_month,
  SUM(cost) AS cost, SUM(credits) AS credits,
  MIN(usage_start_time) AS usage_start, MAX(usage_end_time) AS usage_end
FROM billing
WHERE run_id IS NOT NULL AND (@run_id = '' OR run_id = @run_id)
GROUP BY run_id, pipeline, sku_description, currency, currency_conversion_rate, invoice_month, usage_date
"""


def time_to_text(value):
    """A UTC datetime from BigQuery -> "2026-10-27T10:00:00Z", the shape billing rows use."""
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def query_billing_rows(project_id, table, from_date, to_date, run_id=""):
    """Vertex AI billing rows between two dates (to_date exclusive), for one run or all runs."""
    client = bigquery.Client(project=project_id)
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("project_id", "STRING", project_id),
            bigquery.ScalarQueryParameter("run_id", "STRING", run_id),
            bigquery.ScalarQueryParameter("from_date", "STRING", from_date),
            bigquery.ScalarQueryParameter("to_date", "STRING", to_date),
        ],
        maximum_bytes_billed=MAX_BYTES_BILLED,
    )
    results = client.query(BILLING_QUERY.format(table=table), job_config=job_config).result()
    return [
        {
            "run_id": row["run_id"],
            "pipeline": row["pipeline"],
            "sku_description": row["sku_description"],
            "currency": row["currency"],
            "cost": float(row["cost"]),
            "currency_conversion_rate": float(row["currency_conversion_rate"]),
            "credits": float(row["credits"]),
            "invoice_month": row["invoice_month"],
            "usage_start": time_to_text(row["usage_start"]),
            "usage_end": time_to_text(row["usage_end"]),
        }
        for row in results
    ]

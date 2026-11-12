"""Local SQLite database of pipeline runs (Part 9b).

The dashboard reads runs from here instead of asking Vertex AI on every page load.
Only plain SQL through Python's built-in sqlite3: no Vertex AI, no FastAPI, no settings.
Every function gets an open connection, so the tests can use a temporary file
and mock mode can use a database that lives only in memory.
"""

import json
import sqlite3

# A run in one of these states will not change any more, so it is never fetched again.
FINISHED_STATUSES = ["SUCCEEDED", "FAILED", "CANCELLED"]

# One column per dashboard field. Labels and details are dicts, so they are stored as JSON text.
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS runs (
    job_id           TEXT PRIMARY KEY,
    pipeline_name    TEXT,
    run_id           TEXT,
    status           TEXT,
    create_time      TEXT,
    start_time       TEXT,
    end_time         TEXT,
    duration_seconds INTEGER,
    template_name    TEXT,
    region           TEXT,
    trigger_type     TEXT,
    service_account  TEXT,
    project_id       TEXT,
    labels_json      TEXT,
    details_json     TEXT,
    estimated_cost   REAL,
    cost_confidence  TEXT,
    saved_at         TEXT DEFAULT CURRENT_TIMESTAMP
)
"""

# The columns save_run fills from the dashboard row (same names as job_to_dict's keys).
ROW_COLUMNS = ["job_id", "pipeline_name", "run_id", "status", "create_time", "start_time",
               "end_time", "duration_seconds", "template_name", "region", "trigger_type",
               "service_account", "project_id"]


def open_store(path):
    """Open (or create) the database file and make sure the runs table exists."""
    connection = sqlite3.connect(path)
    # Rows come back as sqlite3.Row, which turns into a dict with dict(row).
    connection.row_factory = sqlite3.Row
    connection.execute(CREATE_TABLE_SQL)
    return connection


def save_run(connection, run, details, estimated_cost=None, cost_confidence=None):
    """Insert a run, or replace it if its job_id is already stored (so a run is never there twice)."""
    values = {column: run.get(column) for column in ROW_COLUMNS}
    values["labels_json"] = json.dumps(run.get("labels") or {})
    values["details_json"] = json.dumps(details)
    values["estimated_cost"] = estimated_cost
    values["cost_confidence"] = cost_confidence
    columns = ", ".join(values)
    placeholders = ", ".join(f":{column}" for column in values)
    # Values go in as :named parameters, never pasted into the SQL text (no SQL injection).
    connection.execute(f"INSERT OR REPLACE INTO runs ({columns}) VALUES ({placeholders})", values)
    connection.commit()


def where_clause(search="", status="ALL", from_time="", to_time=""):
    """SQL WHERE text and its parameters for the dashboard filters ('' or 'ALL' = no filter)."""
    conditions = []
    parameters = []
    if search:
        # LIKE ignores upper/lower case for English letters, like the old browser-side search.
        conditions.append("pipeline_name LIKE ?")
        parameters.append(f"%{search.strip()}%")
    if status and status != "ALL":
        conditions.append("status = ?")
        parameters.append(status)
    # Times are ISO text in UTC, so comparing them as text compares them as times.
    if from_time:
        conditions.append("create_time >= ?")
        parameters.append(from_time)
    if to_time:
        conditions.append("create_time <= ?")
        parameters.append(to_time)
    if not conditions:
        return "", parameters
    return "WHERE " + " AND ".join(conditions), parameters


def row_to_run(row):
    """Turn a database row back into the same dict the dashboard got before Part 9."""
    run = {column: row[column] for column in ROW_COLUMNS}
    run["labels"] = json.loads(row["labels_json"])
    return run


def list_runs(connection, filters, limit, offset=0, newest_first=True):
    """One page of runs that match the filters, sorted by creation time."""
    where, parameters = where_clause(**filters)
    # Only one of two fixed words is put into the SQL, never text from the user.
    order = "DESC" if newest_first else "ASC"
    sql = f"SELECT * FROM runs {where} ORDER BY create_time {order} LIMIT ? OFFSET ?"
    rows = connection.execute(sql, parameters + [limit, offset]).fetchall()
    return [row_to_run(row) for row in rows]


def count_runs(connection, filters):
    """How many runs match the filters (for "1-10 of 35" under the table)."""
    where, parameters = where_clause(**filters)
    return connection.execute(f"SELECT COUNT(*) FROM runs {where}", parameters).fetchone()[0]


def get_unfinished_job_ids(connection):
    """Job IDs of stored runs that were still going last time; Refresh asks Vertex AI about these."""
    placeholders = ", ".join("?" for _ in FINISHED_STATUSES)
    sql = f"SELECT job_id FROM runs WHERE status NOT IN ({placeholders})"
    return [row["job_id"] for row in connection.execute(sql, FINISHED_STATUSES).fetchall()]


def newest_create_time(connection):
    """Creation time of the newest stored run, or None if the table is empty."""
    return connection.execute("SELECT MAX(create_time) FROM runs").fetchone()[0]


def cost_per_pipeline(connection):
    """Number of runs, total and average estimated cost for each pipeline, most expensive first (Part 9c)."""
    # SUM and AVG skip empty (NULL) costs; COUNT(estimated_cost) counts only runs that have one.
    sql = """
        SELECT pipeline_name,
               COUNT(*) AS runs,
               COUNT(*) - COUNT(estimated_cost) AS runs_without_estimate,
               SUM(estimated_cost) AS total_cost,
               AVG(estimated_cost) AS average_cost
        FROM runs
        GROUP BY pipeline_name
        ORDER BY total_cost DESC
    """
    return [dict(row) for row in connection.execute(sql).fetchall()]


def get_details(connection, job_id):
    """The stored details (steps, parameters, log links) of one run, or None if it isn't stored."""
    row = connection.execute("SELECT details_json FROM runs WHERE job_id = ?", [job_id]).fetchone()
    if row is None:
        return None
    return json.loads(row["details_json"])

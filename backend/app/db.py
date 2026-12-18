"""Database initialization and unified connection management (MySQL primary + SQLite test fallback)."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator

import pymysql
from pymysql.cursors import DictCursor

from .config import settings

SQLITE_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id TEXT UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    role TEXT NOT NULL DEFAULT 'Risk & Compliance Analyst',
    avatar_data TEXT NULL,
    theme_mode TEXT NOT NULL DEFAULT 'light',
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS complaint_clusters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    cluster_code TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    product_line TEXT NOT NULL,
    primary_channel TEXT NOT NULL,
    primary_region TEXT NOT NULL,
    complaint_count INTEGER NOT NULL DEFAULT 0,
    recent_7d_count INTEGER NOT NULL DEFAULT 0,
    baseline_7d_avg REAL NOT NULL DEFAULT 0.0,
    velocity_7d_pct REAL NOT NULL DEFAULT 0.0,
    cohesion_score REAL NOT NULL DEFAULT 0.0,
    severity_score REAL NOT NULL DEFAULT 0.0,
    avg_sentiment REAL NOT NULL DEFAULT 0.0,
    regulatory_count INTEGER NOT NULL DEFAULT 0,
    top_keywords_json TEXT NOT NULL DEFAULT '[]',
    channel_breakdown_json TEXT NOT NULL DEFAULT '{}',
    timeline_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'Active',
    solved_reason_index INTEGER NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(owner_user_id, cluster_code)
);

CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    external_ref TEXT NOT NULL,
    received_at TEXT NOT NULL,
    channel TEXT NOT NULL,
    product_line TEXT NOT NULL,
    region TEXT NOT NULL,
    customer_segment TEXT NOT NULL,
    severity TEXT NOT NULL,
    regulatory_flag TEXT NOT NULL DEFAULT 'None',
    raw_text TEXT NOT NULL,
    normalized_text TEXT NOT NULL,
    extracted_entities_json TEXT NOT NULL DEFAULT '{}',
    sentiment_score REAL NOT NULL DEFAULT 0.0,
    urgency_score REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'New',
    cluster_id INTEGER REFERENCES complaint_clusters(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    UNIQUE(owner_user_id, external_ref)
);

CREATE INDEX IF NOT EXISTS idx_complaints_owner_id ON complaints(owner_user_id);
CREATE INDEX IF NOT EXISTS idx_complaints_cluster_id ON complaints(cluster_id);
CREATE INDEX IF NOT EXISTS idx_complaints_received_at ON complaints(received_at);

CREATE TABLE IF NOT EXISTS root_cause_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    cluster_id INTEGER NOT NULL REFERENCES complaint_clusters(id) ON DELETE CASCADE,
    hypothesis_title TEXT NOT NULL,
    operational_category TEXT NOT NULL,
    executive_summary TEXT NOT NULL,
    confidence_score REAL NOT NULL,
    timeline_correlation TEXT NOT NULL,
    affected_systems_json TEXT NOT NULL DEFAULT '[]',
    five_whys_json TEXT NOT NULL DEFAULT '[]',
    ishikawa_factors_json TEXT NOT NULL DEFAULT '{}',
    evidence_quotes_json TEXT NOT NULL DEFAULT '[]',
    regulatory_assessment_json TEXT NOT NULL DEFAULT '{}',
    agent_trace_json TEXT NOT NULL DEFAULT '[]',
    investigator_mode TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rca_owner_id ON root_cause_analyses(owner_user_id);
CREATE INDEX IF NOT EXISTS idx_rca_cluster_id ON root_cause_analyses(cluster_id);

CREATE TABLE IF NOT EXISTS corrective_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    action_code TEXT NOT NULL,
    cluster_id INTEGER NOT NULL REFERENCES complaint_clusters(id) ON DELETE CASCADE,
    root_cause_id INTEGER REFERENCES root_cause_analyses(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    action_type TEXT NOT NULL,
    owner_department TEXT NOT NULL,
    priority TEXT NOT NULL,
    target_due_date TEXT NOT NULL,
    estimated_reduction_pct REAL NOT NULL,
    kpi_metric TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Proposed',
    impact_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(owner_user_id, action_code)
);

CREATE INDEX IF NOT EXISTS idx_actions_owner_id ON corrective_actions(owner_user_id);
CREATE INDEX IF NOT EXISTS idx_actions_cluster_id ON corrective_actions(cluster_id);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    run_type TEXT NOT NULL,
    complaints_processed INTEGER NOT NULL,
    clusters_discovered INTEGER NOT NULL,
    silhouette_score REAL NOT NULL,
    root_causes_generated INTEGER NOT NULL,
    actions_recommended INTEGER NOT NULL,
    duration_ms INTEGER NOT NULL,
    mode TEXT NOT NULL,
    notes TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    details TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

MYSQL_DDL_STATEMENTS: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        employee_id VARCHAR(32) UNIQUE NULL,
        full_name VARCHAR(120) NOT NULL,
        email VARCHAR(160) UNIQUE NOT NULL,
        role VARCHAR(100) NOT NULL DEFAULT 'Risk & Compliance Analyst',
        avatar_data MEDIUMTEXT NULL,
        theme_mode VARCHAR(16) NOT NULL DEFAULT 'light',
        password_hash VARCHAR(255) NOT NULL,
        created_at VARCHAR(32) NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS sessions (
        token VARCHAR(128) PRIMARY KEY,
        user_id INT NOT NULL,
        expires_at VARCHAR(32) NOT NULL,
        created_at VARCHAR(32) NOT NULL,
        INDEX idx_sessions_user_id (user_id),
        CONSTRAINT fk_sessions_user
            FOREIGN KEY (user_id) REFERENCES users(id)
            ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS complaint_clusters (
        id INT AUTO_INCREMENT PRIMARY KEY,
        owner_user_id INT NOT NULL,
        cluster_code VARCHAR(32) NOT NULL,
        title VARCHAR(255) NOT NULL,
        summary TEXT NOT NULL,
        product_line VARCHAR(64) NOT NULL,
        primary_channel VARCHAR(64) NOT NULL,
        primary_region VARCHAR(64) NOT NULL,
        complaint_count INT NOT NULL DEFAULT 0,
        recent_7d_count INT NOT NULL DEFAULT 0,
        baseline_7d_avg DOUBLE NOT NULL DEFAULT 0.0,
        velocity_7d_pct DOUBLE NOT NULL DEFAULT 0.0,
        cohesion_score DOUBLE NOT NULL DEFAULT 0.0,
        severity_score DOUBLE NOT NULL DEFAULT 0.0,
        avg_sentiment DOUBLE NOT NULL DEFAULT 0.0,
        regulatory_count INT NOT NULL DEFAULT 0,
        top_keywords_json LONGTEXT NOT NULL,
        channel_breakdown_json LONGTEXT NOT NULL,
        timeline_json LONGTEXT NOT NULL,
        status VARCHAR(32) NOT NULL DEFAULT 'Active',
        solved_reason_index INT NULL,
        created_at VARCHAR(32) NOT NULL,
        updated_at VARCHAR(32) NOT NULL,
        UNIQUE KEY uq_cluster_owner_code (owner_user_id, cluster_code),
        INDEX idx_clusters_owner_id (owner_user_id),
        CONSTRAINT fk_clusters_owner
            FOREIGN KEY (owner_user_id) REFERENCES users(id)
            ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS complaints (
        id INT AUTO_INCREMENT PRIMARY KEY,
        owner_user_id INT NOT NULL,
        external_ref VARCHAR(64) NOT NULL,
        received_at VARCHAR(32) NOT NULL,
        channel VARCHAR(64) NOT NULL,
        product_line VARCHAR(64) NOT NULL,
        region VARCHAR(64) NOT NULL,
        customer_segment VARCHAR(64) NOT NULL,
        severity VARCHAR(32) NOT NULL,
        regulatory_flag VARCHAR(32) NOT NULL DEFAULT 'None',
        raw_text MEDIUMTEXT NOT NULL,
        normalized_text MEDIUMTEXT NOT NULL,
        extracted_entities_json LONGTEXT NOT NULL,
        sentiment_score DOUBLE NOT NULL DEFAULT 0.0,
        urgency_score DOUBLE NOT NULL DEFAULT 0.0,
        status VARCHAR(32) NOT NULL DEFAULT 'New',
        cluster_id INT NULL,
        created_at VARCHAR(32) NOT NULL,
        UNIQUE KEY uq_complaints_owner_ref (owner_user_id, external_ref),
        INDEX idx_complaints_owner_id (owner_user_id),
        INDEX idx_complaints_cluster_id (cluster_id),
        INDEX idx_complaints_received_at (received_at),
        INDEX idx_complaints_product_line (product_line),
        INDEX idx_complaints_severity (severity),
        CONSTRAINT fk_complaints_owner
            FOREIGN KEY (owner_user_id) REFERENCES users(id)
            ON DELETE CASCADE,
        CONSTRAINT fk_complaints_cluster
            FOREIGN KEY (cluster_id) REFERENCES complaint_clusters(id)
            ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS root_cause_analyses (
        id INT AUTO_INCREMENT PRIMARY KEY,
        owner_user_id INT NOT NULL,
        cluster_id INT NOT NULL,
        hypothesis_title VARCHAR(255) NOT NULL,
        operational_category VARCHAR(128) NOT NULL,
        executive_summary TEXT NOT NULL,
        confidence_score DOUBLE NOT NULL,
        timeline_correlation TEXT NOT NULL,
        affected_systems_json LONGTEXT NOT NULL,
        five_whys_json LONGTEXT NOT NULL,
        ishikawa_factors_json LONGTEXT NOT NULL,
        evidence_quotes_json LONGTEXT NOT NULL,
        regulatory_assessment_json LONGTEXT NOT NULL,
        agent_trace_json LONGTEXT NOT NULL,
        investigator_mode VARCHAR(64) NOT NULL,
        created_at VARCHAR(32) NOT NULL,
        INDEX idx_rca_owner_id (owner_user_id),
        INDEX idx_rca_cluster_id (cluster_id),
        CONSTRAINT fk_rca_owner
            FOREIGN KEY (owner_user_id) REFERENCES users(id)
            ON DELETE CASCADE,
        CONSTRAINT fk_rca_cluster
            FOREIGN KEY (cluster_id) REFERENCES complaint_clusters(id)
            ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS corrective_actions (
        id INT AUTO_INCREMENT PRIMARY KEY,
        owner_user_id INT NOT NULL,
        action_code VARCHAR(32) NOT NULL,
        cluster_id INT NOT NULL,
        root_cause_id INT NULL,
        title VARCHAR(255) NOT NULL,
        description TEXT NOT NULL,
        action_type VARCHAR(64) NOT NULL,
        owner_department VARCHAR(128) NOT NULL,
        priority VARCHAR(32) NOT NULL,
        target_due_date VARCHAR(32) NOT NULL,
        estimated_reduction_pct DOUBLE NOT NULL,
        kpi_metric VARCHAR(255) NOT NULL,
        status VARCHAR(32) NOT NULL DEFAULT 'Proposed',
        impact_notes TEXT NOT NULL,
        created_at VARCHAR(32) NOT NULL,
        updated_at VARCHAR(32) NOT NULL,
        UNIQUE KEY uq_actions_owner_code (owner_user_id, action_code),
        INDEX idx_actions_owner_id (owner_user_id),
        INDEX idx_actions_cluster_id (cluster_id),
        INDEX idx_actions_status (status),
        CONSTRAINT fk_actions_owner
            FOREIGN KEY (owner_user_id) REFERENCES users(id)
            ON DELETE CASCADE,
        CONSTRAINT fk_actions_cluster
            FOREIGN KEY (cluster_id) REFERENCES complaint_clusters(id)
            ON DELETE CASCADE,
        CONSTRAINT fk_actions_rca
            FOREIGN KEY (root_cause_id) REFERENCES root_cause_analyses(id)
            ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS pipeline_runs (
        id INT AUTO_INCREMENT PRIMARY KEY,
        owner_user_id INT NOT NULL,
        run_type VARCHAR(64) NOT NULL,
        complaints_processed INT NOT NULL,
        clusters_discovered INT NOT NULL,
        silhouette_score DOUBLE NOT NULL,
        root_causes_generated INT NOT NULL,
        actions_recommended INT NOT NULL,
        duration_ms INT NOT NULL,
        mode VARCHAR(128) NOT NULL,
        notes TEXT NOT NULL,
        created_at VARCHAR(32) NOT NULL,
        INDEX idx_runs_owner_id (owner_user_id),
        CONSTRAINT fk_runs_owner
            FOREIGN KEY (owner_user_id) REFERENCES users(id)
            ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INT AUTO_INCREMENT PRIMARY KEY,
        entity_type VARCHAR(64) NOT NULL,
        entity_id VARCHAR(64) NOT NULL,
        action VARCHAR(64) NOT NULL,
        actor VARCHAR(160) NOT NULL,
        details TEXT NOT NULL,
        created_at VARCHAR(32) NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
]


class RowDict(dict):
    """Dictionary row supporting both column-name and positional integer access."""

    def __getitem__(self, key: str | int) -> Any:
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


def _convert_qmarks(sql: str) -> str:
    """Convert SQLite '?' placeholders outside single-quoted literals to MySQL '%s'."""
    out: list[str] = []
    in_quote = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            if in_quote and i + 1 < len(sql) and sql[i + 1] == "'":
                out.append("''")
                i += 2
                continue
            in_quote = not in_quote
            out.append(ch)
        elif ch == "?" and not in_quote:
            out.append("%s")
        elif ch == "%" and not in_quote:
            out.append("%%")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class MySQLCursorWrapper:
    def __init__(self, cursor: DictCursor) -> None:
        self._cursor = cursor

    @property
    def lastrowid(self) -> int:
        return int(self._cursor.lastrowid)

    @property
    def rowcount(self) -> int:
        return int(self._cursor.rowcount)

    def fetchone(self) -> RowDict | None:
        row = self._cursor.fetchone()
        return RowDict(row) if row is not None else None

    def fetchall(self) -> list[RowDict]:
        return [RowDict(r) for r in self._cursor.fetchall()]


class MySQLConnectionWrapper:
    def __init__(self, conn: pymysql.Connection) -> None:
        self._conn = conn

    def execute(self, sql: str, params: Iterable[Any] = ()) -> MySQLCursorWrapper:
        cur = self._conn.cursor()
        cur.execute(_convert_qmarks(sql), tuple(params))
        return MySQLCursorWrapper(cur)

    def executemany(self, sql: str, seq_of_params: Iterable[Iterable[Any]]) -> MySQLCursorWrapper:
        cur = self._conn.cursor()
        cur.executemany(_convert_qmarks(sql), [tuple(p) for p in seq_of_params])
        return MySQLCursorWrapper(cur)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def _connect_mysql() -> pymysql.Connection:
    return pymysql.connect(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=settings.mysql_database,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def ensure_parent_dir(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)


def _ensure_mysql_user_columns(conn: pymysql.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COLUMN_NAME
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'users'
            """,
            (settings.mysql_database,),
        )
        existing = {row["COLUMN_NAME"] for row in cur.fetchall()}
        if "avatar_data" not in existing:
            cur.execute("ALTER TABLE users ADD COLUMN avatar_data MEDIUMTEXT NULL")
        if "theme_mode" not in existing:
            cur.execute("ALTER TABLE users ADD COLUMN theme_mode VARCHAR(16) NOT NULL DEFAULT 'light'")
        cur.execute(
            """
            SELECT COLUMN_NAME
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'complaint_clusters'
            """,
            (settings.mysql_database,),
        )
        cl_existing = {row["COLUMN_NAME"] for row in cur.fetchall()}
        if "solved_reason_index" not in cl_existing:
            cur.execute("ALTER TABLE complaint_clusters ADD COLUMN solved_reason_index INT NULL")


def _ensure_sqlite_user_columns(conn: sqlite3.Connection) -> None:
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "avatar_data" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN avatar_data TEXT NULL")
    if "theme_mode" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN theme_mode TEXT NOT NULL DEFAULT 'light'")
    cl_cols = {row[1] for row in conn.execute("PRAGMA table_info(complaint_clusters)").fetchall()}
    if "solved_reason_index" not in cl_cols:
        conn.execute("ALTER TABLE complaint_clusters ADD COLUMN solved_reason_index INTEGER NULL")


def init_db(db_path: Path | None = None) -> Path:
    if settings.db_engine == "mysql" and db_path is None:
        conn = _connect_mysql()
        try:
            with conn.cursor() as cur:
                for stmt in MYSQL_DDL_STATEMENTS:
                    cur.execute(stmt)
            _ensure_mysql_user_columns(conn)
            with conn.cursor() as cur:
                cur.execute("UPDATE complaint_clusters SET status = 'Solved' WHERE status = 'Mitigated'")
                cur.execute("UPDATE corrective_actions SET status = 'Solved' WHERE status = 'Approved'")
            conn.commit()
        finally:
            conn.close()
        return Path(settings.mysql_database)

    target = db_path or settings.database_path
    ensure_parent_dir(target)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    try:
        conn.executescript(SQLITE_SCHEMA_SQL)
        _ensure_sqlite_user_columns(conn)
        conn.execute("UPDATE complaint_clusters SET status = 'Solved' WHERE status = 'Mitigated'")
        conn.execute("UPDATE corrective_actions SET status = 'Solved' WHERE status = 'Approved'")
        conn.commit()
    finally:
        conn.close()
    return target


@contextmanager
def get_db(db_path: Path | None = None) -> Iterator[Any]:
    if settings.db_engine == "mysql" and db_path is None:
        raw_conn = _connect_mysql()
        wrapper = MySQLConnectionWrapper(raw_conn)
        try:
            yield wrapper
            wrapper.commit()
        except Exception:
            wrapper.rollback()
            raise
        finally:
            wrapper.close()
        return

    target = db_path or settings.database_path
    ensure_parent_dir(target)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

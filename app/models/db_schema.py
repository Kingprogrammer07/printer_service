CREATE_PRINT_JOBS_TABLE = """
CREATE TABLE IF NOT EXISTS print_jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number    TEXT NOT NULL,
    user_code       TEXT NOT NULL,
    pdf_url         TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'PENDING',

    retry_count     INTEGER NOT NULL DEFAULT 0,
    next_retry_at   DATETIME,
    error_message   TEXT,

    file_path       TEXT,
    file_size_bytes INTEGER,

    created_at      DATETIME NOT NULL DEFAULT (datetime('now')),
    updated_at      DATETIME NOT NULL DEFAULT (datetime('now')),
    downloaded_at   DATETIME,
    printed_at      DATETIME,

    UNIQUE(order_number, user_code)
);
"""

CREATE_PRINT_JOBS_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_status ON print_jobs(status);",
    "CREATE INDEX IF NOT EXISTS idx_order_number ON print_jobs(order_number);",
    "CREATE INDEX IF NOT EXISTS idx_user_code ON print_jobs(user_code);",
    "CREATE INDEX IF NOT EXISTS idx_created_at ON print_jobs(created_at);",
    "CREATE INDEX IF NOT EXISTS idx_next_retry ON print_jobs(next_retry_at) WHERE status = 'FAILED';",
]


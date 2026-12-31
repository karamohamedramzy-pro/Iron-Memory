-- =====================================================================
-- Iron Memory - Database Schema (SQL version)
-- الذاكرة الحديدية - مخطط قاعدة البيانات (نسخة SQL)
-- =====================================================================
-- How to use:
--   * SQLite:      sqlite3 iron_memory.db < schema.sql
--   * MySQL/MariaDB/PHPMyAdmin: import this file (MySQL differences are
--     minor: replace INTEGER PRIMARY KEY AUTOINCREMENT with
--     INT AUTO_INCREMENT PRIMARY KEY and TEXT stays TEXT).
--   * PostgreSQL:  import as-is (adjust AUTOINCREMENT -> GENERATED
--     BY DEFAULT AS IDENTITY if needed).
--
-- IMPORTANT: the app expects the tables below. The API contract is:
--   GET  /api/...  -> JSON object with keys:
--                     notes, transactions, events, members
--   POST /api/...  -> accepts the same JSON object.
-- See the sync page inside the app for the exact JSON example.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Users: app accounts. api_token is used as X-API-Key for the REST API.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    email         TEXT UNIQUE NOT NULL,
    phone         TEXT,
    password_hash TEXT NOT NULL,
    api_token     TEXT,
    created_at    TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_phone
    ON users(phone) WHERE phone IS NOT NULL;

-- ---------------------------------------------------------------------
-- Notes: notes with a fixed gym category:
--   supplements = supplements & protein store
--   gym         = gym hall
--   other       = something else
-- MarkDown text is stored as plain text in content.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    content    TEXT,
    category   TEXT DEFAULT 'other',
    pinned     INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_notes_user ON notes(user_id);

-- ---------------------------------------------------------------------
-- Note shares: read | write permissions, identified by phone number.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS note_shares (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    note_id           INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    owner_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    shared_with_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    permission        TEXT NOT NULL DEFAULT 'read'
                      CHECK (permission IN ('read', 'write')),
    created_at        TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (note_id, shared_with_id)
);

-- ---------------------------------------------------------------------
-- Transactions (finances): type = income | expense
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type        TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    title       TEXT NOT NULL,
    amount      REAL NOT NULL,
    category    TEXT DEFAULT 'عام',
    date        TEXT NOT NULL,
    note        TEXT,
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_transactions_user_date
    ON transactions(user_id, date);

-- ---------------------------------------------------------------------
-- Events / appointments (with countdown computed by the app).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title          TEXT NOT NULL,
    description    TEXT,
    event_date     TEXT NOT NULL,
    category       TEXT DEFAULT 'عام',
    remind_before  INTEGER DEFAULT 0,
    created_at     TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_events_user ON events(user_id);

-- ---------------------------------------------------------------------
-- Members (gym subscribers)
--   gender: '' (unspecified) | 'male' | 'female'
--   paid_until: subscription is active while paid_until >= today.
--   Renewing adds 30 days (from paid_until if still active,
--   otherwise from today).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS members (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    full_name           TEXT NOT NULL,
    email               TEXT DEFAULT '',
    phone               TEXT DEFAULT '',
    gender              TEXT DEFAULT '' CHECK (gender IN ('', 'male', 'female')),
    birth_date          TEXT DEFAULT '',
    subscription_start  TEXT DEFAULT '',
    paid_until          TEXT DEFAULT '',
    notes               TEXT DEFAULT '',
    created_at          TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_members_user ON members(user_id);

-- ---------------------------------------------------------------------
-- Member visits: one row per gym check-in (attendance counter).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS member_visits (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id  INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL,
    visit_date TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_member_visits_member
    ON member_visits(member_id, visit_date);

-- ---------------------------------------------------------------------
-- Daily tasks (home panel)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    task_date  TEXT NOT NULL,
    text       TEXT NOT NULL,
    done       INTEGER DEFAULT 0 CHECK (done IN (0, 1)),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_tasks_user_date ON tasks(user_id, task_date, id);

-- ---------------------------------------------------------------------
-- Sync settings (external database connection per user).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sync_settings (
    user_id      INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    api_base_url TEXT DEFAULT '',
    api_endpoint TEXT DEFAULT '',
    api_key      TEXT DEFAULT '',
    enabled      INTEGER DEFAULT 0,
    last_sync_at TEXT,
    last_status  TEXT DEFAULT ''
);

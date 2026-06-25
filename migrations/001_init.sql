-- migrations/001_init.sql
-- SQLite-compatible schema for the Softlend Credit Profile & Loan Offer API.
--
-- This file is provided for documentation / manual-run purposes. In normal
-- operation, the app creates these same tables automatically on startup via
-- SQLAlchemy's metadata (see app/database.py + app/models/models.py), so a
-- fresh `softlend.db` is created the first time you run the server. This
-- script exists so the schema is visible and runnable independently of the
-- app, per the assessment's "DB schema in migrations/ folder, runnable as a
-- single command" requirement.
--
-- Run with:  sqlite3 softlend.db < migrations/001_init.sql

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS customers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            VARCHAR(100) NOT NULL,
    mobile          VARCHAR(15) NOT NULL UNIQUE,
    pan             VARCHAR(10) NOT NULL,
    cibil_score     INTEGER DEFAULT NULL,
    score_fetched_at TIMESTAMP DEFAULT NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (cibil_score IS NULL OR (cibil_score >= 300 AND cibil_score <= 900))
);

CREATE TABLE IF NOT EXISTS credit_gaps (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id           INTEGER NOT NULL,
    factor                VARCHAR(100) NOT NULL,
    current_value         VARCHAR(100) NOT NULL,
    ideal_value           VARCHAR(100) NOT NULL,
    impact                VARCHAR(10) NOT NULL CHECK (impact IN ('high', 'medium', 'low')),
    estimated_score_gain  INTEGER NOT NULL CHECK (estimated_score_gain > 0),
    action_description    TEXT NOT NULL,
    status                VARCHAR(10) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    resolved_at           TIMESTAMP DEFAULT NULL,
    created_at            TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE IF NOT EXISTS offers (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id         INTEGER NOT NULL,
    lender              VARCHAR(100) NOT NULL,
    amount              DECIMAL(12, 2) NOT NULL CHECK (amount > 0),
    interest_rate       DECIMAL(5, 2) NOT NULL CHECK (interest_rate > 0),
    tenure_months       INTEGER NOT NULL CHECK (tenure_months > 0),
    min_score_required  INTEGER NOT NULL DEFAULT 650 CHECK (min_score_required >= 300 AND min_score_required <= 900),
    status              VARCHAR(10) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'disbursed')),
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE INDEX IF NOT EXISTS idx_credit_gaps_customer_id ON credit_gaps(customer_id);
CREATE INDEX IF NOT EXISTS idx_offers_customer_id ON offers(customer_id);
CREATE INDEX IF NOT EXISTS idx_offers_status ON offers(status);

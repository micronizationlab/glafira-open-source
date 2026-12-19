-- First server-side PostgreSQL bootstrap. Domain repositories migrate separately.
CREATE SCHEMA IF NOT EXISTS glafira;

CREATE TABLE IF NOT EXISTS glafira.system_metadata (
    key text PRIMARY KEY,
    value jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

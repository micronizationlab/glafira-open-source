-- First server-side PostgreSQL bootstrap. Domain repositories are migrated
-- separately; this migration intentionally creates no inferred domain schema.
CREATE TABLE IF NOT EXISTS glafira.system_metadata (
    key text PRIMARY KEY,
    value jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

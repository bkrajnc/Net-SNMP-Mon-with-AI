-- ─── SQL patch: zaženi enkrat na strežniku ───────────────────────────────────
-- Dodaj v svojo PostgreSQL bazo:

CREATE TABLE IF NOT EXISTS topology_nodes (
    device_id   INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
    x           INTEGER DEFAULT 0,
    y           INTEGER DEFAULT 0,
    updated_at  TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS topology_edges (
    id          TEXT PRIMARY KEY,
    from_id     INTEGER NOT NULL,
    to_id       INTEGER NOT NULL,
    label       TEXT,
    link_type   TEXT DEFAULT 'manual',
    created_at  TIMESTAMP DEFAULT NOW()
);

-- Zaženi v kontejnerju:
-- docker exec -i net-snmpmon-db-1 psql -U netsnmp -d netsnmpmon < topology_patch.sql

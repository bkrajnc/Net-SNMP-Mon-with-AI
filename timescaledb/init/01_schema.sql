-- ═══════════════════════════════════════════════════════════
-- Net-SNMPMon — inicializacijska shema
-- Požene se ENKRAT ob prvem zagonu timescaledb containerja
-- ═══════════════════════════════════════════════════════════

-- Aktiviraj TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- ─────────────────────────────────────────────
-- NAPRAVE (devices)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS devices (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(128) NOT NULL,
    ip_address      INET NOT NULL UNIQUE,
    device_type     VARCHAR(64),              -- switch, router, ap, server...
    vendor          VARCHAR(64),              -- cisco, mikrotik, ubiquiti...
    model           VARCHAR(128),
    location        VARCHAR(256),
    snmp_community  VARCHAR(128) DEFAULT 'public',
    snmp_version    VARCHAR(4)   DEFAULT '2c',
    snmp_port       INTEGER      DEFAULT 161,
    -- SNMPv3 polja
    snmp_v3_user    VARCHAR(64),
    snmp_v3_auth    VARCHAR(128),
    snmp_v3_priv    VARCHAR(128),
    -- Status
    enabled         BOOLEAN      DEFAULT TRUE,
    created_at      TIMESTAMPTZ  DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- SNMP METRIKE — hypertable (time-series)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS snmp_metrics (
    time            TIMESTAMPTZ  NOT NULL,
    device_id       INTEGER      NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    metric_name     VARCHAR(128) NOT NULL,   -- cpu_util, mem_used, if_in_octets...
    metric_value    DOUBLE PRECISION,
    interface_idx   INTEGER,                 -- NULL za device-level metrike
    raw_oid         VARCHAR(256)             -- za debugging
);

-- Pretvori v TimescaleDB hypertable (particija po 7 dneh)
SELECT create_hypertable('snmp_metrics', 'time',
    chunk_time_interval => INTERVAL '7 days',
    if_not_exists => TRUE
);

-- Indeksi za hitre poizvedbe
CREATE INDEX IF NOT EXISTS idx_snmp_metrics_device_time
    ON snmp_metrics (device_id, time DESC);
CREATE INDEX IF NOT EXISTS idx_snmp_metrics_name_time
    ON snmp_metrics (metric_name, time DESC);

-- Avtomatski retention: hrani 1 leto, potem briši
SELECT add_retention_policy('snmp_metrics',
    INTERVAL '365 days',
    if_not_exists => TRUE
);

-- ─────────────────────────────────────────────
-- VMESNIKI (interfaces)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS interfaces (
    id              SERIAL PRIMARY KEY,
    device_id       INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    if_index        INTEGER NOT NULL,
    if_name         VARCHAR(64),
    if_descr        VARCHAR(256),
    if_type         INTEGER,
    if_speed        BIGINT,
    if_mac          MACADDR,
    if_admin_status SMALLINT,    -- 1=up, 2=down, 3=testing
    if_oper_status  SMALLINT,
    last_seen       TIMESTAMPTZ  DEFAULT NOW(),
    UNIQUE (device_id, if_index)
);

-- ─────────────────────────────────────────────
-- SYSLOG EVENTI — JSONB za fleksibilne formate
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS syslog_events (
    id              BIGSERIAL,
    received_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    source_ip       INET,
    device_id       INTEGER REFERENCES devices(id) ON DELETE SET NULL,
    -- RFC 5424 standardna polja
    facility        SMALLINT,    -- 0-23
    severity        SMALLINT,    -- 0-7 (0=emerg, 7=debug)
    hostname        VARCHAR(255),
    app_name        VARCHAR(48),
    proc_id         VARCHAR(128),
    msg_id          VARCHAR(32),
    message         TEXT,
    -- Surovi podatki + parsed key-value pari
    raw_message     TEXT,
    structured_data JSONB        DEFAULT '{}'
);

-- Hypertable za syslog (particija po 1 dnevu — veliko volumna)
SELECT create_hypertable('syslog_events', 'received_at',
    chunk_time_interval => INTERVAL '1 day',
    if_not_exists => TRUE
);

CREATE INDEX IF NOT EXISTS idx_syslog_source_time
    ON syslog_events (source_ip, received_at DESC);
CREATE INDEX IF NOT EXISTS idx_syslog_severity_time
    ON syslog_events (severity, received_at DESC);
CREATE INDEX IF NOT EXISTS idx_syslog_device_time
    ON syslog_events (device_id, received_at DESC);
-- Full-text iskanje po sporočilih
CREATE INDEX IF NOT EXISTS idx_syslog_message_fts
    ON syslog_events USING GIN (to_tsvector('english', COALESCE(message, '')));
-- JSONB iskanje
CREATE INDEX IF NOT EXISTS idx_syslog_structured
    ON syslog_events USING GIN (structured_data);

-- Syslog retention: hrani 90 dni
SELECT add_retention_policy('syslog_events',
    INTERVAL '90 days',
    if_not_exists => TRUE
);

-- ─────────────────────────────────────────────
-- ALARMI (alerts)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS alerts (
    id              SERIAL PRIMARY KEY,
    device_id       INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    alert_type      VARCHAR(64) NOT NULL,    -- down, high_cpu, syslog_crit...
    severity        VARCHAR(16) NOT NULL,    -- critical, warning, info
    message         TEXT,
    triggered_at    TIMESTAMPTZ DEFAULT NOW(),
    resolved_at     TIMESTAMPTZ,
    acknowledged    BOOLEAN     DEFAULT FALSE,
    ack_by          VARCHAR(64),
    ack_at          TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_alerts_device
    ON alerts (device_id, triggered_at DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_unresolved
    ON alerts (resolved_at) WHERE resolved_at IS NULL;

-- ─────────────────────────────────────────────
-- LLDP TOPOLOGY
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS lldp_neighbors (
    id                  SERIAL PRIMARY KEY,
    local_device_id     INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    local_port_id       VARCHAR(256),
    remote_chassis_id   VARCHAR(256),
    remote_port_id      VARCHAR(256),
    remote_sys_name     VARCHAR(256),
    remote_sys_descr    TEXT,
    remote_ip           INET,
    last_seen           TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (local_device_id, local_port_id, remote_chassis_id)
);

-- ─────────────────────────────────────────────
-- TESTNI DEVICE (za development)
-- ─────────────────────────────────────────────
INSERT INTO devices (name, ip_address, device_type, vendor, model, snmp_community)
VALUES
    ('CORE SWITCH Cisco 3560', '91.220.221.2', 'switch', 'cisco', 'WS-C3560-24P-S', 'public'),
    ('Test Router', '192.168.1.1', 'router', 'mikrotik', 'RB450G', 'public')
ON CONFLICT (ip_address) DO NOTHING;

-- ─────────────────────────────────────────────
-- CREDENTIALS
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS credentials (
    id                 SERIAL PRIMARY KEY,
    name               VARCHAR(128) NOT NULL UNIQUE,
    snmp_version       VARCHAR(4)   DEFAULT '2c',
    snmp_community     VARCHAR(128) DEFAULT 'public',
    snmp_v3_user       VARCHAR(64),
    snmp_v3_auth_proto VARCHAR(8)   DEFAULT 'SHA',
    snmp_v3_auth_pass  VARCHAR(128),
    snmp_v3_priv_proto VARCHAR(8)   DEFAULT 'AES',
    snmp_v3_priv_pass  VARCHAR(128),
    created_at         TIMESTAMPTZ  DEFAULT NOW()
);

INSERT INTO credentials (name, snmp_version, snmp_community)
VALUES ('public v2c','2c','public'),('public v1','1','public')
ON CONFLICT (name) DO NOTHING;

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(10)  NOT NULL DEFAULT 'viewer'
                  CHECK (role IN ('admin','viewer')),
    full_name     VARCHAR(100),
    created_at    TIMESTAMPTZ DEFAULT now(),
    last_login    TIMESTAMPTZ,
    active        BOOLEAN DEFAULT true
);

-- Default admin user (geslo: Admin@2026!)
INSERT INTO users (username, password_hash, role, full_name)
VALUES ('admin', '$2b$12$rAd7OfUJX2UYbjjrBrafQ.wRgCxkgqLn8GCu3C4E2mfqrQsqvNb3i', 'admin', 'Administrator')
ON CONFLICT (username) DO NOTHING;

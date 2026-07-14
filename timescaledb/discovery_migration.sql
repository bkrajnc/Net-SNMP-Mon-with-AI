-- ============================================================
-- Net-SNMPMon: Vendor Discovery System
-- ============================================================

-- Vendor profiles (OID prefix → vendor/model mapping)
CREATE TABLE IF NOT EXISTS vendor_profiles (
    id              SERIAL PRIMARY KEY,
    oid_prefix      VARCHAR(128) NOT NULL UNIQUE,  -- e.g. 1.3.6.1.4.1.232
    vendor          VARCHAR(64)  NOT NULL,          -- e.g. HPE
    os_name         VARCHAR(64),                    -- e.g. hpilo
    device_type     VARCHAR(64),                    -- e.g. management
    description     TEXT,
    icon_name       VARCHAR(64)  DEFAULT 'generic',
    created_at      TIMESTAMPTZ  DEFAULT now()
);

-- Discovered OIDs (result of the wizard for unknown devices)
CREATE TABLE IF NOT EXISTS discovered_oids (
    id              SERIAL PRIMARY KEY,
    device_id       INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    oid             VARCHAR(256) NOT NULL,
    oid_name        TEXT,                           -- name from MIB walk
    sample_value    TEXT,                           -- sample value
    value_type      VARCHAR(32),                    -- numeric/string/counter
    selected        BOOLEAN DEFAULT FALSE,          -- whether the user wants to monitor it
    metric_name     VARCHAR(128),                   -- what we name it
    unit            VARCHAR(32),
    category        VARCHAR(64),
    created_at      TIMESTAMPTZ DEFAULT now(),
    UNIQUE(device_id, oid)
);

-- Vendor profiles — basic data (HPE iLO, Cisco, Mikrotik...)
INSERT INTO vendor_profiles (oid_prefix, vendor, os_name, device_type, description, icon_name) VALUES
('1.3.6.1.4.1.232.9.4',  'HPE',      'hpilo',        'management', 'HPE Integrated Lights-Out 4/5', 'server'),
('1.3.6.1.4.1.232',      'HPE',      'hp',            'server',     'HPE Server (generic)',          'server'),
('1.3.6.1.4.1.9.1',      'Cisco',    'cisco-ios',     'router',     'Cisco IOS Router',             'router'),
('1.3.6.1.4.1.9.6',      'Cisco',    'cisco-catalyst', 'switch',    'Cisco Catalyst Switch',        'switch'),
('1.3.6.1.4.1.14988',    'Mikrotik', 'routeros',      'router',     'MikroTik RouterOS',            'router'),
('1.3.6.1.4.1.2636',     'Juniper',  'junos',         'router',     'Juniper JunOS',                'router'),
('1.3.6.1.4.1.3375',     'F5',       'bigip',         'loadbalancer','F5 BIG-IP',                   'server'),
('1.3.6.1.4.1.318',      'APC',      'apc',           'ups',        'APC UPS',                      'ups'),
('1.3.6.1.4.1.534',      'Eaton',    'eaton',         'ups',        'Eaton UPS',                    'ups'),
('1.3.6.1.4.1.1916',     'Extreme',  'exos',          'switch',     'Extreme Networks Switch',      'switch'),
('1.3.6.1.4.1.2021',     'NET-SNMP', 'linux',         'server',     'Linux (net-snmp)',             'server'),
('1.3.6.1.4.1.8072',     'NET-SNMP', 'linux',         'server',     'Linux (net-snmp v2)',          'server')
ON CONFLICT (oid_prefix) DO NOTHING;

-- OID templates for HPE iLO (CPQHLTH-MIB + CPQSM2-MIB)
-- Category first
INSERT INTO oid_categories (name) VALUES ('Temperature') ON CONFLICT DO NOTHING;
INSERT INTO oid_categories (name) VALUES ('Fans')        ON CONFLICT DO NOTHING;
INSERT INTO oid_categories (name) VALUES ('Power')       ON CONFLICT DO NOTHING;
INSERT INTO oid_categories (name) VALUES ('Health')      ON CONFLICT DO NOTHING;
INSERT INTO oid_categories (name) VALUES ('Memory')      ON CONFLICT DO NOTHING;

-- HPE iLO OID templates
INSERT INTO oid_templates (name, oid, mib, unit, description, vendor, is_table, multiplier) VALUES
('iLO CPU Temp',        '1.3.6.1.4.1.232.6.2.6.8.1.4.0.1',  'CPQHLTH-MIB', '°C',  'CPU temperature',           'hpilo', false, 1.0),
('iLO Ambient Temp',    '1.3.6.1.4.1.232.6.2.6.8.1.4.0.6',  'CPQHLTH-MIB', '°C',  'Ambient temperature',       'hpilo', false, 1.0),
('iLO Fan Status',      '1.3.6.1.4.1.232.6.2.6.7.1.9',      'CPQHLTH-MIB', '',    'Fan status table',          'hpilo', true,  1.0),
('iLO Fan Speed',       '1.3.6.1.4.1.232.6.2.6.7.1.12',     'CPQHLTH-MIB', '%',   'Fan speed %',               'hpilo', true,  1.0),
('iLO PSU Status',      '1.3.6.1.4.1.232.6.2.9.3.1.4',      'CPQHLTH-MIB', '',    'Power supply status',       'hpilo', true,  1.0),
('iLO PSU Capacity',    '1.3.6.1.4.1.232.6.2.9.3.1.7',      'CPQHLTH-MIB', 'W',   'PSU capacity',              'hpilo', true,  1.0),
('iLO Overall Health',  '1.3.6.1.4.1.232.6.2.6.7.1.9.0.1',  'CPQHLTH-MIB', '',    'Overall system health',    'hpilo', false, 1.0),
('iLO Mem Total',       '1.3.6.1.4.1.232.6.2.14.4.0',       'CPQHLTH-MIB', 'MB',  'Total RAM',                 'hpilo', false, 1.0),
('iLO Temp Table',      '1.3.6.1.4.1.232.6.2.6.8.1.4',      'CPQHLTH-MIB', '°C',  'All temperatures (table)',  'hpilo', true,  1.0),
('iLO Temp Names',      '1.3.6.1.4.1.232.6.2.6.8.1.3',      'CPQHLTH-MIB', '',    'Temp sensor names',         'hpilo', true,  1.0)
ON CONFLICT DO NOTHING;

COMMENT ON TABLE vendor_profiles  IS 'Net-SNMPMon: Vendor auto-detection based on sysObjectID';
COMMENT ON TABLE discovered_oids  IS 'Net-SNMPMon: Results of the SNMP walk wizard for unknown devices';

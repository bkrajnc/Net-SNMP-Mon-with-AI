-- ============================================
-- DB reset for test environment
-- Keeps: devices, configuration, templates
-- Deletes: metrics, logs, users, credentials
-- ============================================

-- Metrics (TimescaleDB - drop_chunks first)
SELECT drop_chunks('snmp_metrics', older_than => NOW() + interval '999 years');
TRUNCATE TABLE snmp_metrics;

-- Syslog
TRUNCATE TABLE syslog_events CASCADE;

-- Alerts
TRUNCATE TABLE alerts CASCADE;

-- AI analyses
TRUNCATE TABLE ai_device_analysis CASCADE;
TRUNCATE TABLE ai_device_svg CASCADE;

-- Notification log
TRUNCATE TABLE notification_log CASCADE;

-- Credentials
TRUNCATE TABLE credentials CASCADE;

-- Users - delete all except admin
DELETE FROM users WHERE username != 'admin';

-- Reset admin password to default (Admin@2026!)
UPDATE users SET 
    password_hash = '$2b$12$rAd7OfUJX2UYbjjrBrafQ.wRgCxkgqLn8GCu3C4E2mfqrQsqvNb3i',
    last_login = NULL
WHERE username = 'admin';

SELECT 'Reset complete!' as status;
SELECT username, role, active FROM users;

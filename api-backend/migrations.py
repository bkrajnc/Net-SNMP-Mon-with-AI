# =============================================================================
# Net-SNMPMon — Database migration system
# Copyright (C) 2026 Boris Krajnc s.p., Net-Prom
# License:  GNU General Public License v3.0
#           https://www.gnu.org/licenses/gpl-3.0.html
# =============================================================================

"""
Lightweight, idempotent DB migrations. Each migration's SQL must be safe to
re-run (e.g. INSERT ... ON CONFLICT DO NOTHING), since it only runs once per
version but the whole module runs on every startup.
"""

MIGRATIONS = [
    {
        "version": "001",
        "description": "Add license fields to system_settings",
        "sql": """
            INSERT INTO system_settings (key, value, updated_at) VALUES
                ('license_key', '', NOW()),
                ('license_status', 'unlicensed', NOW()),
                ('license_name', '', NOW()),
                ('license_email', '', NOW()),
                ('license_last_check', '', NOW())
            ON CONFLICT (key) DO NOTHING
        """,
    },
]


async def _ensure_schema_migrations_table(pool):
    async with pool.acquire() as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                id SERIAL PRIMARY KEY,
                version TEXT UNIQUE NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                description TEXT
            )
        """)


async def run_migrations(pool):
    await _ensure_schema_migrations_table(pool)

    for migration in MIGRATIONS:
        version = migration["version"]
        description = migration["description"]
        async with pool.acquire() as conn:
            already_applied = await conn.fetchval(
                "SELECT 1 FROM schema_migrations WHERE version=$1", version
            )
            if already_applied:
                print(f"Migration {version} already applied, skipping")
                continue

            async with conn.transaction():
                await conn.execute(migration["sql"])
                await conn.execute(
                    "INSERT INTO schema_migrations (version, description) VALUES ($1, $2)",
                    version, description,
                )
        print(f"Migration {version} applied: {description}")

# =============================================================================
# Net-SNMPMon — Network Monitoring System with AI Analysis
# Copyright (C) 2026 Boris Krajnc s.p., Net-Prom
# Website:  https://netsnmpmon.com
# GitHub:   https://github.com/bkrajnc/Net-SNMP-Mon-with-AI
# License:  GNU General Public License v3.0
#           https://www.gnu.org/licenses/gpl-3.0.html
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
# =============================================================================

"""
Net-SNMPMon — FastAPI Backend v3
"""
import os, asyncio, ipaddress, json
from contextlib import asynccontextmanager
from datetime import datetime
import asyncpg
import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from migrations import run_migrations

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "172.20.0.2"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "user":     os.getenv("DB_USER", "netadmin"),
    "password": os.getenv("DB_PASSWORD", "changeme123"),
    "database": os.getenv("DB_NAME", "netsnmpmon"),
}

pool: asyncpg.Pool = None

async def create_pool_with_retry():
    for attempt in range(10):
        try:
            p = await asyncpg.create_pool(**DB_CONFIG, min_size=3, max_size=20)
            print("DB connection successful!")
            return p
        except Exception as e:
            print(f"DB ({attempt+1}/10): {e}")
            await asyncio.sleep(3)
    raise RuntimeError("DB is not reachable!")

@asynccontextmanager
async def lifespan(app: FastAPI):
    global pool
    pool = await create_pool_with_retry()
    await run_migrations(pool)
    await _check_license_remote()
    yield
    await pool.close()

app = FastAPI(title="Net-SNMPMon API", version="0.3.0", lifespan=lifespan)
ALLOWED_ORIGINS = [origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")]
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["*"], allow_headers=["*"])

# ── HEALTH ────────────────────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}

# ── DEVICES ───────────────────────────────────────────────────────────────────
@app.get("/api/devices")
async def get_devices():
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT d.id, d.name, d.ip_address::text, d.device_type, d.vendor,
                   d.model, d.location, d.enabled, d.created_at,
                   d.snmp_community, d.snmp_version,
                   d.monitor_type, d.url, d.check_interval, d.reachable,
                   d.vendor_profile, d.sys_object_id, d.discovery_status, d.last_discovered,
                   c.id as credential_id, c.name as credential_name
            FROM devices d
            LEFT JOIN credentials c ON c.snmp_community = d.snmp_community
                AND c.snmp_version = d.snmp_version
            ORDER BY d.ip_address
        """)
    return [dict(r) for r in rows]



@app.post("/api/devices/test-snmp")
async def test_snmp(body: dict):
    """Test SNMP connection with the given credential."""
    import subprocess
    ip = body.get("ip","").replace("/32","")
    credential_id = body.get("credential_id")
    port = int(body.get("port", 161))

    async with pool.acquire() as conn:
        if credential_id:
            cred = await conn.fetchrow(
                "SELECT snmp_version, snmp_community FROM credentials WHERE id=$1",
                int(credential_id)
            )
            if not cred:
                return {"ok": False, "error": "Credential not found"}
            version   = cred["snmp_version"] or "2c"
            community = cred["snmp_community"] or "public"
        else:
            return {"ok": False, "error": "No credential provided"}

    try:
        r = subprocess.run(
            ["snmpget", "-v", version, "-c", community,
             "-Oqv", "-t", "3", "-r", "1",
             f"{ip}:{port}", "1.3.6.1.2.1.1.3.0"],
            capture_output=True, text=True, timeout=5
        )
        ok = r.returncode == 0 and "Timeout" not in r.stdout and r.stdout.strip() != ""
        return {"ok": ok, "response": r.stdout.strip()[:100]}
    except Exception as e:
        return {"ok": False, "error": str(e)}

@app.put("/api/devices/{device_id}")
async def update_device(device_id: int, device: dict):
    """Update device — name, IP, SNMP settings, credential, location."""
    async with pool.acquire() as conn:
        credential_id = device.get("credential_id") or None
        # If credential provided — fetch community and version from it
        if credential_id:
            cred = await conn.fetchrow(
                "SELECT snmp_version, snmp_community FROM credentials WHERE id=$1",
                int(credential_id)
            )
            if cred:
                snmp_version   = cred["snmp_version"]
                snmp_community = cred["snmp_community"]
            else:
                credential_id  = None
                snmp_version   = device.get("snmp_version", "2c")
                snmp_community = device.get("snmp_community", "public")
        else:
            snmp_version   = device.get("snmp_version", "2c")
            snmp_community = device.get("snmp_community", "public")

        await conn.execute("""
            UPDATE devices SET
                name           = $2,
                ip_address     = $3::inet,
                snmp_version   = $4,
                snmp_community = $5,
                snmp_port      = $6,
                location       = $7,
                device_type    = $8,
                monitor_type   = $9,
                url            = $10,
                check_interval = $11,
                updated_at     = NOW()
            WHERE id = $1
        """,
            device_id,
            device.get("name"),
            device.get("ip_address"),
            snmp_version,
            snmp_community,
            int(device.get("snmp_port", 161)),
            device.get("location", ""),
            device.get("device_type", ""),
            device.get("monitor_type", "snmp"),
            device.get("url") or None,
            int(device.get("check_interval", 60))
        )
        row = await conn.fetchrow(
            """SELECT id, name, ip_address::text, snmp_version, snmp_community,
               snmp_port, location, device_type, monitor_type, url, check_interval
               FROM devices WHERE id=$1""",
            device_id
        )
    return dict(row)

@app.get("/api/devices/{device_id}")
async def get_device(device_id: int):
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, name, ip_address::text, device_type, vendor, model, location, snmp_community, snmp_version, snmp_port, enabled, monitor_type, url, check_interval, notify_enabled FROM devices WHERE id=$1", device_id
        )
    if not row: raise HTTPException(404, "Not found")
    return dict(row)

@app.post("/api/devices")
async def add_device(device: dict):
    import socket as _socket
    from urllib.parse import urlparse
    # For HTTP devices — resolve actual IP from URL
    if device.get("monitor_type") == "http" and device.get("url"):
        try:
            hostname = urlparse(device["url"]).hostname or ""
            if hostname:
                device["ip_address"] = _socket.gethostbyname(hostname)
                print(f"[API] Resolved {hostname} -> {device['ip_address']}")
        except Exception as e:
            print(f"[API] DNS resolve failed: {e}")
            device["ip_address"] = "0.0.0.1"
    async with pool.acquire() as conn:
        # Read community from credentials if credential_id is provided
        community    = device.get("snmp_community", "public")
        snmp_version = device.get("snmp_version", "2c")
        cred_id = device.get("credential_id")
        if cred_id:
            cred = await conn.fetchrow(
                "SELECT snmp_community, snmp_version FROM credentials WHERE id=$1", int(cred_id))
            if cred:
                community    = cred["snmp_community"] or community
                snmp_version = cred["snmp_version"] or snmp_version
        try:
            row = await conn.fetchrow(
                """INSERT INTO devices (name, ip_address, device_type, vendor, model, location,
                                       snmp_community, snmp_version, snmp_port,
                                       monitor_type, url, check_interval, enabled)
                   VALUES ($1,$2::inet,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13) RETURNING id""",
                device["name"], device["ip_address"], device.get("device_type"),
                device.get("vendor"), device.get("model"), device.get("location"),
                community, snmp_version,
                device.get("snmp_port", 161),
                device.get("monitor_type","snmp"),
                device.get("url") or None,
                int(device.get("check_interval", 60)),
                device.get("enabled", True)
            )
        except Exception as e:
            if "unique" in str(e).lower() or "duplicate" in str(e).lower():
                raise HTTPException(409, "Device with this IP and monitor type already exists")
            raise HTTPException(500, str(e))
    return {"id": row["id"], "status": "created"}

@app.delete("/api/devices/{device_id}")
async def delete_device(device_id: int):
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT id FROM devices WHERE id=$1", device_id)
        if not row: raise HTTPException(404, "Not found")
        await conn.execute("DELETE FROM devices WHERE id=$1", device_id)
    return {"status": "deleted", "id": device_id}

# duplicate PUT removed



# ── THRESHOLDS ────────────────────────────────────────────────────────────────
@app.get("/api/devices/{device_id}/thresholds")
async def get_thresholds(device_id: int):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM device_thresholds WHERE device_id=$1 ORDER BY metric_name",
            device_id
        )
    return [dict(r) for r in rows]

@app.put("/api/devices/{device_id}/thresholds")
async def save_threshold(device_id: int, body: dict):
    """Save or update threshold for one metric."""
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO device_thresholds 
                (device_id, metric_name, threshold_hi, threshold_lo, severity, enabled)
            VALUES ($1,$2,$3,$4,$5,$6)
            ON CONFLICT (device_id, metric_name) DO UPDATE SET
                threshold_hi = $3,
                threshold_lo = $4,
                severity     = $5,
                enabled      = $6
        """,
            device_id,
            body.get("metric_name"),
            body.get("threshold_hi"),
            body.get("threshold_lo"),
            body.get("severity", "warning"),
            body.get("enabled", True)
        )
    return {"status": "saved"}

@app.delete("/api/devices/{device_id}/thresholds/{metric_name}")
async def delete_threshold(device_id: int, metric_name: str):
    async with pool.acquire() as conn:
        await conn.execute(
            "DELETE FROM device_thresholds WHERE device_id=$1 AND metric_name=$2",
            device_id, metric_name
        )
    return {"status": "deleted"}

@app.get("/api/thresholds/all")
async def get_all_thresholds():
    """All active thresholds for poller."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT t.*, d.name as device_name, d.notify_enabled
            FROM device_thresholds t
            JOIN devices d ON d.id = t.device_id
            WHERE t.enabled = TRUE AND d.notify_enabled = TRUE
        """)
    return [dict(r) for r in rows]

@app.put("/api/devices/{device_id}/notify")
async def set_notify(device_id: int, body: dict):
    """Enable/disable notifications for device."""
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE devices SET notify_enabled=$1 WHERE id=$2",
            body.get("enabled", False), device_id
        )
    return {"status": "updated"}

# ── NOTIFICATION PROXY ────────────────────────────────────────────────────────
NOTIFY_URL = os.getenv("NOTIFY_URL", "http://172.20.0.8:8200")

@app.get("/api/notify/config")
async def proxy_notify_config():
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{NOTIFY_URL}/config")
        return r.json()

@app.put("/api/notify/config")
async def proxy_notify_config_update(updates: dict):
    async with httpx.AsyncClient() as client:
        r = await client.put(f"{NOTIFY_URL}/config", json=updates)
        return r.json()

@app.get("/api/notify/test/{channel}")
async def proxy_notify_test(channel: str):
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{NOTIFY_URL}/test/{channel}")
        return r.json()

@app.get("/api/notify/log")
async def proxy_notify_log(limit: int = 50):
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{NOTIFY_URL}/log?limit={limit}")
        return r.json()

# ── METRICS ───────────────────────────────────────────────────────────────────
@app.get("/api/metrics/{device_id}")
async def get_metrics(
    device_id: int, metric: str = "cpu_util", hours: int = 24,
    date_from: str | None = Query(None, alias="from"),
    date_to: str | None = Query(None, alias="to"),
):
    # Try all name variants (original, _bps, lowercase with underscores)
    def name_variants(m):
        snake = m.lower().replace(" ", "_")
        snake_hc = snake.replace("if_in_octets_hc", "if_in_hc").replace("if_out_octets_hc", "if_out_hc")
        # Ce ime ze vsebuje _bps, ne dodajaj se enkrat
        if m.endswith("_bps"):
            variants = [m, snake_hc, snake]
        else:
            variants = [snake_hc + "_bps", snake + "_bps", m + "_bps", snake_hc, snake, m]
        return list(dict.fromkeys(variants))  # deduplicate
    async with pool.acquire() as conn:
        for name in name_variants(metric):
            if date_from and date_to:
                from_dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
                to_dt = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
                rows = await conn.fetch(
                    """SELECT time, metric_value FROM snmp_metrics
                       WHERE device_id=$1 AND metric_name=$2
                         AND time >= $3 AND time <= $4
                       ORDER BY time DESC LIMIT 5000""",
                    device_id, name, from_dt, to_dt
                )
            else:
                rows = await conn.fetch(
                    """SELECT time, metric_value FROM snmp_metrics
                       WHERE device_id=$1 AND metric_name=$2 AND time > NOW()-($3||' hours')::interval
                       ORDER BY time DESC LIMIT 1000""",
                    device_id, name, str(hours)
                )
            if rows:
                return [{"time": r["time"].isoformat(), "value": r["metric_value"]} for r in rows]
    return []

@app.get("/api/metrics/{device_id}/latest")
async def get_latest_metrics(device_id: int):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT DISTINCT ON (metric_name) metric_name, metric_value, time
               FROM snmp_metrics WHERE device_id=$1 ORDER BY metric_name, time DESC""",
            device_id
        )
    return {r["metric_name"]: {"value": r["metric_value"], "time": r["time"].isoformat()} for r in rows}


@app.get("/api/monitor/status")
async def get_monitor_status():
    """Batch endpoint - vrne vse ping+http naprave z metrikami v enem klicu."""
    async with pool.acquire() as conn:
        # All monitored devices
        devices = await conn.fetch("""
            SELECT id, name, ip_address::text, monitor_type, url, reachable
            FROM devices
            WHERE monitor_type IN ('ping', 'http') AND enabled=TRUE
            ORDER BY name
        """)

        if not devices:
            return {"ping": [], "http": []}

        device_ids = [d["id"] for d in devices]

        # Latest metrics for all devices at once — ONE SQL call!
        latest = await conn.fetch("""
            SELECT DISTINCT ON (device_id, metric_name)
                device_id, metric_name, metric_value, time
            FROM snmp_metrics
            WHERE device_id = ANY($1)
            ORDER BY device_id, metric_name, time DESC
        """, device_ids)

        # History for sparkline — last 2 hours, ONE SQL call!
        history = await conn.fetch("""
            SELECT device_id, metric_name, metric_value, time
            FROM snmp_metrics
            WHERE device_id = ANY($1)
              AND metric_name IN ('ping_rtt_avg', 'http_response_ms')
              AND time > NOW() - INTERVAL '2 hours'
            ORDER BY device_id, metric_name, time ASC
        """, device_ids)

    # Group metrics by device_id
    metrics_map = {}
    for r in latest:
        did = r["device_id"]
        if did not in metrics_map:
            metrics_map[did] = {}
        metrics_map[did][r["metric_name"]] = r["metric_value"]

    # Group history by device_id
    history_map = {}
    for r in history:
        did = r["device_id"]
        if did not in history_map:
            history_map[did] = []
        history_map[did].append({
            "time": r["time"].isoformat(),
            "value": r["metric_value"]
        })

    # Build result
    result = {"ping": [], "http": []}
    for d in devices:
        did = d["id"]
        entry = {
            "id": did,
            "name": d["name"],
            "ip_address": d["ip_address"].replace("/32", ""),
            "monitor_type": d["monitor_type"],
            "url": d["url"],
            "reachable": d["reachable"],
            "metrics": metrics_map.get(did, {}),
            "history": history_map.get(did, [])
        }
        result[d["monitor_type"]].append(entry)

    return result

# ── SYSLOG ────────────────────────────────────────────────────────────────────
@app.get("/api/syslog")
async def get_syslog(
    limit: int=100, severity: int|None=None, device_id: int|None=None,
    search: str|None=None, hours: int=24,
    source_ip: str|None=None,
    date_from: str|None=None, date_to: str|None=None
):
    conditions = []
    params = []; idx = 1

    # Time filter
    if date_from and date_to:
        conditions.append(f"received_at >= ${idx}::timestamptz"); params.append(date_from); idx+=1
        conditions.append(f"received_at <= ${idx}::timestamptz"); params.append(date_to); idx+=1
    elif date_from:
        conditions.append(f"received_at >= ${idx}::timestamptz"); params.append(date_from); idx+=1
    elif date_to:
        conditions.append(f"received_at <= ${idx}::timestamptz"); params.append(date_to); idx+=1
    else:
        conditions.append(f"received_at > NOW()-(${ idx}||' hours')::interval"); params.append(str(hours)); idx+=1

    if severity is not None:
        conditions.append(f"severity<=${idx}"); params.append(severity); idx+=1
    if device_id is not None:
        conditions.append(f"device_id=${idx}"); params.append(device_id); idx+=1
    if source_ip:
        conditions.append(f"source_ip::text=${idx}"); params.append(source_ip); idx+=1
    if search:
        conditions.append(f"message ILIKE ${idx}"); params.append(f"%{search}%"); idx+=1

    params.append(limit)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            f"""SELECT id, received_at, source_ip::text, device_id, facility, severity, hostname, app_name, message
                FROM syslog_events {where} ORDER BY received_at DESC LIMIT ${idx}""",
            *params
        )
    return [dict(r) for r in rows]

@app.get("/api/syslog/sources")
async def get_syslog_sources():
    """Return list of unique source IPs from syslog."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT DISTINCT source_ip::text as ip FROM syslog_events
               WHERE source_ip IS NOT NULL ORDER BY ip"""
        )
    return [r['ip'] for r in rows]

@app.get("/api/syslog/stats")
async def get_syslog_stats():
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT severity, COUNT(*) as count FROM syslog_events WHERE received_at > NOW()-INTERVAL '24 hours' GROUP BY severity ORDER BY severity"
        )
    return [{"severity": r["severity"], "count": r["count"]} for r in rows]

# ── ALERTS ────────────────────────────────────────────────────────────────────
@app.get("/api/alerts")
async def get_alerts(resolved: bool=False):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT a.id, a.device_id, d.name as device_name, a.alert_type, a.severity,
                      a.message, a.triggered_at, a.resolved_at, a.acknowledged
               FROM alerts a LEFT JOIN devices d ON d.id=a.device_id
               WHERE ($1 OR a.resolved_at IS NULL) ORDER BY a.triggered_at DESC LIMIT 200""",
            resolved
        )
    return [dict(r) for r in rows]

@app.post("/api/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: int):
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE alerts SET acknowledged=true, ack_at=now(), ack_by='user' WHERE id=$1",
            alert_id
        )
    return {"status": "acknowledged"}

@app.post("/api/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: int):
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE alerts SET resolved_at=now() WHERE id=$1",
            alert_id
        )
    return {"status": "resolved"}

@app.get("/api/alerts/snooze")
async def get_snooze():
    """Return snooze-until timestamp."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT value FROM notification_config WHERE key='snooze_until' LIMIT 1"
        )
    if row:
        return {"snooze_until": row["value"]}
    return {"snooze_until": None}

@app.post("/api/alerts/snooze")
async def set_snooze(body: dict):
    """Set snooze for X minutes."""
    import datetime
    minutes = int(body.get("minutes", 60))
    until = (datetime.datetime.utcnow() + datetime.timedelta(minutes=minutes)).isoformat()
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO notification_config (key, value) VALUES ('snooze_until', $1)
               ON CONFLICT (key) DO UPDATE SET value=$1""",
            until
        )
    return {"snooze_until": until, "minutes": minutes}

@app.delete("/api/alerts/snooze")
async def clear_snooze():
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM notification_config WHERE key='snooze_until'")
    return {"status": "cleared"}

# ── TOPOLOGY ──────────────────────────────────────────────────────────────────

# ── CREDENTIALS ───────────────────────────────────────────────────────────────
@app.get("/api/credentials")
async def get_credentials():
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, name, snmp_version, snmp_community, snmp_v3_user, snmp_v3_auth_proto, snmp_v3_priv_proto, created_at FROM credentials ORDER BY name")
    return [dict(r) for r in rows]

@app.post("/api/credentials")
async def add_credential(cred: dict):
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """INSERT INTO credentials (name, snmp_version, snmp_community,
               snmp_v3_user, snmp_v3_auth_proto, snmp_v3_auth_pass, snmp_v3_priv_proto, snmp_v3_priv_pass)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id""",
            cred["name"], cred.get("snmp_version","2c"), cred.get("snmp_community","public"),
            cred.get("snmp_v3_user"), cred.get("snmp_v3_auth_proto","SHA"),
            cred.get("snmp_v3_auth_pass"), cred.get("snmp_v3_priv_proto","AES"),
            cred.get("snmp_v3_priv_pass")
        )
    return {"id": row["id"], "status": "created"}

@app.put("/api/credentials/{cred_id}")
async def update_credential(cred_id: int, cred: dict):
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT id FROM credentials WHERE id=$1", cred_id)
        if not row: raise HTTPException(404, "Not found")
        # Update community only if not empty (do not overwrite with ***)
        if cred.get("snmp_community") and "*" not in cred["snmp_community"]:
            await conn.execute("""
                UPDATE credentials SET name=$1, snmp_version=$2, snmp_community=$3,
                snmp_v3_user=$4, snmp_v3_auth_proto=$5, snmp_v3_priv_proto=$6 WHERE id=$7""",
                cred["name"], cred["snmp_version"], cred["snmp_community"],
                cred.get("snmp_v3_user"), cred.get("snmp_v3_auth_proto","SHA"),
                cred.get("snmp_v3_priv_proto","AES"), cred_id
            )
        else:
            await conn.execute("""
                UPDATE credentials SET name=$1, snmp_version=$2,
                snmp_v3_user=$3, snmp_v3_auth_proto=$4, snmp_v3_priv_proto=$5 WHERE id=$6""",
                cred["name"], cred["snmp_version"],
                cred.get("snmp_v3_user"), cred.get("snmp_v3_auth_proto","SHA"),
                cred.get("snmp_v3_priv_proto","AES"), cred_id
            )
    return {"status": "updated"}

@app.delete("/api/credentials/{cred_id}")
async def delete_credential(cred_id: int):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM credentials WHERE id=$1", cred_id)
    return {"status": "deleted"}

# ── DISCOVERY ─────────────────────────────────────────────────────────────────
async def _get_targets(scan_type: str, ip_input: str) -> list:
    if scan_type == "single":
        return [ip_input.strip()]
    elif scan_type == "cidr":
        net = ipaddress.ip_network(ip_input.strip(), strict=False)
        return [str(h) for h in net.hosts()][:254]
    elif scan_type == "range":
        start, end = ip_input.split("-")
        s = ipaddress.ip_address(start.strip())
        e = ipaddress.ip_address(end.strip())
        return [str(ipaddress.ip_address(i)) for i in range(int(s), int(e)+1)][:254]
    elif scan_type == "list":
        return [ip.strip() for ip in ip_input.split(",") if ip.strip()][:50]
    return []

VENDOR_MAP = [
    ("cisco",    ["cisco"]),
    ("mikrotik", ["mikrotik","routeros"]),
    ("ubiquiti", ["ubiquiti","airmax","unifi"]),
    ("juniper",  ["juniper"]),
    ("extreme",  ["extremexos","extreme networks","extreme"]),
    ("hp",       ["hp ","hewlett","procurve","aruba"]),
    ("linux",    ["linux"]),
    ("windows",  ["windows"]),
]

async def _probe(ip: str, community: str, monitored_ips: set) -> dict:
    result = {"ip": ip, "icmp": False, "snmp": False,
              "sysname": None, "sysdescr": None, "vendor": None,
              "monitored": ip in monitored_ips}
    try:
        proc = await asyncio.create_subprocess_exec(
            "ping", "-c", "1", "-W", "1", ip,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL
        )
        await asyncio.wait_for(proc.wait(), timeout=2)
        result["icmp"] = proc.returncode == 0
    except Exception:
        pass
    try:
        from pysnmp.hlapi.v3arch.asyncio import (
            SnmpEngine, CommunityData, UdpTransportTarget,
            ContextData, ObjectType, ObjectIdentity, get_cmd
        )
        transport = await UdpTransportTarget.create((ip, 161), timeout=2, retries=0)
        err, err_st, _, vbs = await get_cmd(
            SnmpEngine(), CommunityData(community, mpModel=0 if version=="1" else 1), transport, ContextData(),
            ObjectType(ObjectIdentity("1.3.6.1.2.1.1.5.0")),
            ObjectType(ObjectIdentity("1.3.6.1.2.1.1.1.0")),
        )
        if not err and not err_st:
            result["snmp"] = True
            result["icmp"] = True
            result["sysname"]  = str(vbs[0][1]) if vbs else None
            sysdescr = str(vbs[1][1])[:150] if len(vbs) > 1 else ""
            result["sysdescr"] = sysdescr
            d = sysdescr.lower()
            for vendor, keywords in VENDOR_MAP:
                if any(k in d for k in keywords):
                    result["vendor"] = vendor
                    break
    except Exception:
        pass
    return result

@app.post("/api/discovery/scan2")
async def discovery_scan2(req: dict):
    try:
        targets = await _get_targets(req.get("scan_type","single"), req.get("ip",""))
    except Exception as e:
        raise HTTPException(400, f"Invalid IP format: {e}")

    async with pool.acquire() as conn:
        mon_rows = await conn.fetch("SELECT ip_address::text FROM devices WHERE enabled=TRUE")
    monitored_ips = {r["ip_address"].replace("/32","") for r in mon_rows}

    community = "public"
    cred_id = req.get("credential_id")
    if cred_id:
        async with pool.acquire() as conn:
            cred = await conn.fetchrow("SELECT * FROM credentials WHERE id=$1", int(cred_id))
            if cred: community = cred["snmp_community"] or "public"

    sem = asyncio.Semaphore(32)
    async def probe_limited(ip):
        async with sem:
            return await _probe(ip, community, monitored_ips)

    all_results = await asyncio.gather(*[probe_limited(ip) for ip in targets])
    found = [r for r in all_results if r["icmp"] or r["snmp"]]
    return {
        "total_scanned": len(targets),
        "found": len(found),
        "monitored": len([r for r in found if r["monitored"]]),
        "results": found
    }

@app.post("/api/discovery/scan_stream")
async def discovery_scan_stream(req: dict):
    """SSE stream — yields devices as they are found."""
    try:
        targets = await _get_targets(req.get("scan_type","single"), req.get("ip",""))
    except Exception as e:
        raise HTTPException(400, f"Error: {e}")

    async with pool.acquire() as conn:
        mon_rows = await conn.fetch("SELECT ip_address::text FROM devices WHERE enabled=TRUE")
    monitored_ips = {r["ip_address"].replace("/32","") for r in mon_rows}

    community = "public"
    cred_id = req.get("credential_id")
    if cred_id:
        async with pool.acquire() as conn:
            cred = await conn.fetchrow("SELECT * FROM credentials WHERE id=$1", int(cred_id))
            if cred: community = cred["snmp_community"] or "public"

    total = len(targets)

    async def generate():
        # Send total count at the start
        yield f"data: {json.dumps({'type':'start','total':total})}\n\n"

        sem = asyncio.Semaphore(32)
        completed = 0
        found = 0

        async def probe_and_emit(ip):
            nonlocal completed, found
            async with sem:
                result = await _probe(ip, community, monitored_ips)
            completed += 1
            if result["icmp"] or result["snmp"]:
                found += 1
                yield_data = {
                    "type": "found",
                    "completed": completed,
                    "total": total,
                    "found": found,
                    "result": result
                }
                return json.dumps(yield_data)
            else:
                return json.dumps({"type":"progress","completed":completed,"total":total,"found":found})

        tasks = [probe_and_emit(ip) for ip in targets]
        for coro in asyncio.as_completed(tasks):
            data = await coro
            yield f"data: {data}\n\n"

        yield f"data: {json.dumps({'type':'done','total':total,'found':found})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@app.post("/api/discovery/add")
async def discovery_add(req: dict):
    async with pool.acquire() as conn:
        existing = await conn.fetchrow("SELECT id FROM devices WHERE ip_address=$1::inet", req["ip"])
        if existing: return {"status": "exists", "id": existing["id"]}
        community = "public"; snmp_version = req.get("snmp_version") or "2c"
        cred_id = req.get("credential_id")
        if cred_id:
            cred = await conn.fetchrow("SELECT * FROM credentials WHERE id=$1", int(cred_id))
            if cred:
                community    = cred["snmp_community"] or "public"
                snmp_version = cred["snmp_version"] or "2c"
        # Override from request (if provided)
        if req.get("snmp_version"): snmp_version = req["snmp_version"]
        row = await conn.fetchrow(
            """INSERT INTO devices (name, ip_address, device_type, vendor, snmp_community, snmp_version)
               VALUES ($1,$2::inet,$3,$4,$5,$6) RETURNING id""",
            req.get("name", req["ip"]), req["ip"],
            req.get("device_type","unknown"), req.get("vendor"),
            community, snmp_version
        )
    return {"status": "added", "id": row["id"]}

# ── WEBSOCKET ─────────────────────────────────────────────────────────────────
class ConnectionManager:
    def __init__(self): self.active: list[WebSocket] = []
    async def connect(self, ws: WebSocket):
        await ws.accept(); self.active.append(ws)
    def disconnect(self, ws: WebSocket):
        if ws in self.active: self.active.remove(ws)

manager = ConnectionManager()

@app.websocket("/ws/syslog")
async def ws_syslog(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True: await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
# ── OID CATEGORIES, TEMPLATES, DEVICE OIDs, DISCOVERY ────────────────────────

@app.get("/api/oid/categories")
async def get_oid_categories():
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM oid_categories ORDER BY sort")
    return [dict(r) for r in rows]

@app.get("/api/oid/templates")
async def get_oid_templates(vendor: str | None = None):
    async with pool.acquire() as conn:
        if vendor:
            rows = await conn.fetch(
                "SELECT * FROM oid_templates WHERE vendor=$1 OR vendor='generic' ORDER BY category_id, name",
                vendor
            )
        else:
            rows = await conn.fetch("SELECT * FROM oid_templates ORDER BY category_id, name")
    return [dict(r) for r in rows]


@app.get("/api/oid/device/{device_id}/active")
async def get_active_device_oids(device_id: int):
    """Return all active OIDs for device (tier 1) — including custom."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT
                d.id,
                d.tier,
                d.enabled,
                COALESCE(t.name, d.custom_name, d.custom_oid) as name,
                COALESCE(t.oid, d.custom_oid) as oid,
                COALESCE(t.unit, d.custom_unit, '') as unit,
                COALESCE(t.description, '') as description,
                CASE WHEN t.id IS NOT NULL THEN 'template' ELSE 'custom' END as oid_type,
                t.id as template_id,
                m.metric_value as last_value,
                m.time as last_time
            FROM device_oids d
            LEFT JOIN oid_templates t ON t.id = d.oid_template_id
            LEFT JOIN LATERAL (
                SELECT metric_value, time FROM snmp_metrics
                WHERE device_id=$1
                AND (raw_oid LIKE COALESCE(t.oid, d.custom_oid)||'%'
                     OR metric_name LIKE COALESCE(t.name, d.custom_name, '')||'%')
                ORDER BY time DESC LIMIT 1
            ) m ON TRUE
            WHERE d.device_id = $1 AND d.tier = 1
            ORDER BY d.enabled DESC, name
        """, device_id)
    return [dict(r) for r in rows]

@app.put("/api/oid/device/{device_id}/active/{oid_id}")
async def update_active_oid(device_id: int, oid_id: int, data: dict):
    """Update name, unit or status of an OID."""
    async with pool.acquire() as conn:
        if 'enabled' in data:
            await conn.execute(
                "UPDATE device_oids SET enabled=$1 WHERE id=$2 AND device_id=$3",
                data['enabled'], oid_id, device_id)
        if 'name' in data:
            await conn.execute(
                "UPDATE device_oids SET custom_name=$1 WHERE id=$2 AND device_id=$3",
                data['name'], oid_id, device_id)
        if 'unit' in data:
            await conn.execute(
                "UPDATE device_oids SET custom_unit=$1 WHERE id=$2 AND device_id=$3",
                data['unit'], oid_id, device_id)
    return {"status": "updated"}

@app.delete("/api/oid/device/{device_id}/active/{oid_id}")
async def delete_active_oid(device_id: int, oid_id: int):
    """Remove OID from monitoring."""
    async with pool.acquire() as conn:
        await conn.execute(
            "DELETE FROM device_oids WHERE id=$1 AND device_id=$2",
            oid_id, device_id)
    return {"status": "deleted"}

@app.get("/api/oid/device/{device_id}")
async def get_device_oids(device_id: int):
    """Return all OID templates with flag whether active for this device."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT t.*,
                   CASE WHEN d.id IS NOT NULL THEN TRUE ELSE FALSE END as device_enabled,
                   d.id as device_oid_id,
                   m.metric_value as last_value
            FROM oid_templates t
            LEFT JOIN device_oids d ON d.oid_template_id = t.id AND d.device_id = $1 AND d.enabled=TRUE
            LEFT JOIN LATERAL (
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND raw_oid LIKE t.oid||'%'
                ORDER BY time DESC LIMIT 1
            ) m ON TRUE
            ORDER BY t.category_id, t.name
        """, device_id)
    result = [dict(r) for r in rows]
    for r in result:
        r['supported'] = None  # will be set by discovery
    return result

@app.post("/api/oid/device/{device_id}/enable")
async def enable_device_oid(device_id: int, req: dict):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO device_oids (device_id, oid_template_id, enabled)
            VALUES ($1, $2, TRUE)
            ON CONFLICT (device_id, oid_template_id) DO UPDATE SET enabled=TRUE
        """, device_id, req["template_id"])
    return {"status": "enabled"}

@app.post("/api/oid/device/{device_id}/disable")
async def disable_device_oid(device_id: int, req: dict):
    async with pool.acquire() as conn:
        await conn.execute("""
            DELETE FROM device_oids WHERE device_id=$1 AND oid_template_id=$2
        """, device_id, req["template_id"])
    return {"status": "disabled"}

@app.post("/api/oid/device/{device_id}/custom")
async def add_custom_oid(device_id: int, req: dict):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO device_oids (device_id, custom_name, custom_oid, custom_unit, enabled)
            VALUES ($1, $2, $3, $4, TRUE)
        """, device_id, req["name"], req["oid"], req.get("unit",""))
    return {"status": "added"}

@app.post("/api/oid/discover/{device_id}")
async def discover_device_oids(device_id: int):
    """SSE stream — test which OIDs the device supports."""
    import json
    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT ip_address::text, snmp_community, snmp_version FROM devices WHERE id=$1",
            device_id
        )
        templates = await conn.fetch("SELECT id, oid, name FROM oid_templates ORDER BY category_id")

    if not device:
        raise HTTPException(404, "Device not found")

    ip = device["ip_address"].replace("/32","")
    community = device["snmp_community"] or "public"
    version   = device["snmp_version"] or "2c"
    total = len(templates)

    async def generate():
        yield f"data: {json.dumps({'type':'start','total':total})}\n\n"

        supported = 0
        from pysnmp.hlapi.v3arch.asyncio import (
            SnmpEngine, CommunityData, UdpTransportTarget,
            ContextData, ObjectType, ObjectIdentity, get_cmd
        )
        engine = SnmpEngine()

        for i, tmpl in enumerate(templates):
            oid = tmpl["oid"]
            # Strip trailing .0 for test
            test_oid = oid.rstrip('.0') if oid.endswith('.0') else oid
            result = False
            try:
                transport = await UdpTransportTarget.create((ip, 161), timeout=2, retries=0)
                err, err_st, _, vbs = await get_cmd(
                    engine, CommunityData(community, mpModel=0 if version=="1" else 1), transport, ContextData(),
                    ObjectType(ObjectIdentity(oid))
                )
                if not err and not err_st:
                    val = str(vbs[0][1]) if vbs else ""
                    if "No Such" not in val and "noSuchInstance" not in val:
                        result = True
                        supported += 1
            except Exception:
                pass

            yield f"data: {json.dumps({'type':'progress','checked':i+1,'total':total,'oid':oid,'result':result,'supported':supported})}\n\n"

        yield f"data: {json.dumps({'type':'done','total':total,'supported':supported})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})

@app.get("/api/metrics/{device_id}/interfaces")
async def get_interface_metrics(device_id: int, hours: int = 6):
    """Return interface data with history for graphs."""
    async with pool.acquire() as conn:
        # Find all interface indexes that have bps data
        idx_rows = await conn.fetch("""
            SELECT DISTINCT
                regexp_replace(metric_name, '^if_in_hc\.(.+)_bps$', '\\1') as idx
            FROM snmp_metrics
            WHERE device_id = $1
              AND metric_name ~ '^if_in_hc\..+_bps$'
              AND time > NOW() - ($2 || ' hours')::interval
        """, device_id, str(hours))

        if not idx_rows:
            return []

        interfaces = []
        for row in idx_rows:
            idx = row['idx']

            # Latest bps
            in_bps_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=ANY($2::text[])
                ORDER BY time DESC LIMIT 1
            """, device_id, [f"if_in_hc.{idx}_bps", f"IF In Octets.{idx}"])

            out_bps_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=ANY($2::text[])
                ORDER BY time DESC LIMIT 1
            """, device_id, [f"if_out_hc.{idx}_bps", f"IF Out Octets.{idx}"])

            # Status
            status_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=$2
                ORDER BY time DESC LIMIT 1
            """, device_id, f"if_status.{idx}")

            # Total (absolute value)
            in_total_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=ANY($2::text[])
                ORDER BY time DESC LIMIT 1
            """, device_id, [f"if_in_hc.{idx}", f"IF In Octets.{idx}"])

            out_total_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=ANY($2::text[])
                ORDER BY time DESC LIMIT 1
            """, device_id, [f"if_out_hc.{idx}", f"IF Out Octets.{idx}"])

            # History for graphs (only ports with traffic)
            in_bps = in_bps_row['metric_value'] if in_bps_row else 0
            out_bps = out_bps_row['metric_value'] if out_bps_row else 0

            history_in = []
            history_out = []

            if (in_bps or 0) > 0 or (out_bps or 0) > 0:
                hist_in = await conn.fetch("""
                    SELECT time, metric_value as value FROM snmp_metrics
                    WHERE device_id=$1 AND metric_name=$2
                      AND time > NOW() - ($3 || ' hours')::interval
                    ORDER BY time ASC
                """, device_id, [f"if_in_hc.{idx}_bps", f"IF In Octets.{idx}"], str(hours))

                hist_out = await conn.fetch("""
                    SELECT time, metric_value as value FROM snmp_metrics
                    WHERE device_id=$1 AND metric_name=$2
                      AND time > NOW() - ($3 || ' hours')::interval
                    ORDER BY time ASC
                """, device_id, [f"if_out_hc.{idx}_bps", f"IF Out Octets.{idx}"], str(hours))

                history_in  = [{"time": r["time"].isoformat(), "value": r["value"]} for r in hist_in]
                history_out = [{"time": r["time"].isoformat(), "value": r["value"]} for r in hist_out]

            interfaces.append({
                "idx":       idx,
                "in_bps":    float(in_bps or 0),
                "out_bps":   float(out_bps or 0),
                "status":    int(status_row['metric_value']) if status_row else None,
                "in_total":  float(in_total_row['metric_value']) if in_total_row else 0,
                "out_total": float(out_total_row['metric_value']) if out_total_row else 0,
                "history_in":  history_in,
                "history_out": history_out,
                "visible":   False,
            })

    # Sort by idx
    interfaces.sort(key=lambda x: int(x['idx']) if x['idx'].isdigit() else 0)
    return interfaces


# ── SNMP WALK DISCOVERY — full walk + classification + storage ────────────────

# OID -> MIB/name mapping for known OIDs
OID_KNOWN = {
    "1.3.6.1.2.1.1.1.0":  {"name": "sysDescr",       "group": "System",    "type": "info"},
    "1.3.6.1.2.1.1.3.0":  {"name": "sysUpTime",      "group": "System",    "type": "gauge",   "unit": "uptime"},
    "1.3.6.1.2.1.1.5.0":  {"name": "sysName",        "group": "System",    "type": "info"},
    "1.3.6.1.2.1.1.6.0":  {"name": "sysLocation",    "group": "System",    "type": "info"},
    "1.3.6.1.2.1.1.4.0":  {"name": "sysContact",     "group": "System",    "type": "info"},
    # IF-MIB
    "1.3.6.1.2.1.2.2.1.2":  {"name": "ifDescr",      "group": "Interface", "type": "info"},
    "1.3.6.1.2.1.2.2.1.5":  {"name": "ifSpeed",      "group": "Interface", "type": "gauge",   "unit": "bps"},
    "1.3.6.1.2.1.2.2.1.8":  {"name": "ifOperStatus", "group": "Interface", "type": "status"},
    "1.3.6.1.2.1.2.2.1.10": {"name": "ifInOctets",   "group": "Interface", "type": "counter", "unit": "bytes"},
    "1.3.6.1.2.1.2.2.1.16": {"name": "ifOutOctets",  "group": "Interface", "type": "counter", "unit": "bytes"},
    "1.3.6.1.2.1.2.2.1.14": {"name": "ifInErrors",   "group": "Interface", "type": "counter"},
    "1.3.6.1.2.1.2.2.1.20": {"name": "ifOutErrors",  "group": "Interface", "type": "counter"},
    "1.3.6.1.2.1.31.1.1.1.6":  {"name": "ifHCInOctets",  "group": "Interface", "type": "counter", "unit": "bytes"},
    "1.3.6.1.2.1.31.1.1.1.10": {"name": "ifHCOutOctets", "group": "Interface", "type": "counter", "unit": "bytes"},
    "1.3.6.1.2.1.31.1.1.1.15": {"name": "ifHighSpeed",   "group": "Interface", "type": "gauge",   "unit": "Mbps"},
    # HOST-RESOURCES
    "1.3.6.1.2.1.25.2.2.0":    {"name": "hrMemorySize",  "group": "Memory",    "type": "gauge",   "unit": "KB"},
    "1.3.6.1.2.1.25.3.3.1.2":  {"name": "hrProcessorLoad","group": "CPU",      "type": "gauge",   "unit": "%"},
    # UCD-SNMP (Linux)
    "1.3.6.1.4.1.2021.11.9.0":  {"name": "ssCpuUser",    "group": "CPU",       "type": "gauge",   "unit": "%"},
    "1.3.6.1.4.1.2021.11.10.0": {"name": "ssCpuSystem",  "group": "CPU",       "type": "gauge",   "unit": "%"},
    "1.3.6.1.4.1.2021.11.11.0": {"name": "ssCpuIdle",    "group": "CPU",       "type": "gauge",   "unit": "%"},
    "1.3.6.1.4.1.2021.4.5.0":   {"name": "memTotalReal", "group": "Memory",    "type": "gauge",   "unit": "KB"},
    "1.3.6.1.4.1.2021.4.11.0":  {"name": "memAvailReal", "group": "Memory",    "type": "gauge",   "unit": "KB"},
    # Cisco
    "1.3.6.1.4.1.9.2.1.56.0":   {"name": "Cisco CPU 5sec", "group": "CPU",     "type": "gauge",   "unit": "%"},
    "1.3.6.1.4.1.9.2.1.57.0":   {"name": "Cisco CPU 1min", "group": "CPU",     "type": "gauge",   "unit": "%"},
    "1.3.6.1.4.1.9.2.1.58.0":   {"name": "Cisco CPU 5min", "group": "CPU",     "type": "gauge",   "unit": "%"},
    # Extreme
    "1.3.6.1.4.1.1916.1.32.1.2.0": {"name": "Extreme CPU",   "group": "CPU",   "type": "gauge",   "unit": "%"},
    "1.3.6.1.4.1.1916.1.1.1.8.0":  {"name": "Extreme Temp",  "group": "Env",   "type": "gauge",   "unit": "°C"},
    # MikroTik
    "1.3.6.1.4.1.14988.1.1.3.14.0": {"name": "MikroTik CPU",  "group": "CPU",  "type": "gauge",   "unit": "%"},
    "1.3.6.1.4.1.14988.1.1.3.4.0":  {"name": "MikroTik RAM Total","group":"Memory","type":"gauge", "unit": "bytes"},
    "1.3.6.1.4.1.14988.1.1.3.5.0":  {"name": "MikroTik RAM Free", "group":"Memory","type":"gauge", "unit": "bytes"},
    "1.3.6.1.4.1.14988.1.1.3.8.0":  {"name": "MikroTik Voltage",  "group":"Env",  "type":"gauge",  "unit": "V"},
    "1.3.6.1.4.1.14988.1.1.3.10.0": {"name": "MikroTik Temp",     "group":"Env",  "type":"gauge",  "unit": "°C"},
}

def classify_oid(oid_str: str, value_str: str) -> dict:
    """Classify OID — determine type, group and name."""
    # Check known OIDs (without index)
    for known_oid, info in OID_KNOWN.items():
        if oid_str.startswith(known_oid.rstrip('.0')):
            result = info.copy()
            result['oid'] = oid_str
            result['value'] = value_str
            return result

    # Auto-classify by value
    try:
        num = float(value_str)
        # Determine group by OID prefix
        if oid_str.startswith("1.3.6.1.2.1.2.") or oid_str.startswith("1.3.6.1.2.1.31."):
            group = "Interface"
        elif oid_str.startswith("1.3.6.1.2.1.25."):
            group = "Host Resources"
        elif oid_str.startswith("1.3.6.1.2.1.4."):
            group = "IP"
        elif oid_str.startswith("1.3.6.1.2.1.6."):
            group = "TCP"
        elif oid_str.startswith("1.3.6.1.4.1."):
            group = "Vendor"
        else:
            group = "Other"

        # Type by value
        if num > 1e9:
            oid_type = "counter"
        elif 0 <= num <= 100 and oid_str.endswith('.0'):
            oid_type = "gauge"
        else:
            oid_type = "gauge"

        return {
            "oid": oid_str,
            "name": f"OID {oid_str.split('.')[-3:][-1]}",
            "group": group,
            "type": oid_type,
            "value": value_str,
            "unit": "",
        }
    except (ValueError, TypeError):
        return {
            "oid": oid_str,
            "name": f"OID {oid_str}",
            "group": "Info",
            "type": "info",
            "value": value_str,
            "unit": "",
        }


@app.post("/api/oid/walk/{device_id}")
async def walk_device_oids(device_id: int):
    """
    Full SNMP walk on device — SSE stream.
    Returns all OIDs with values, classified by type.
    """
    import json as _json

    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT ip_address::text, snmp_community, snmp_version FROM devices WHERE id=$1",
            device_id
        )
    if not device:
        raise HTTPException(404, "Device not found")

    ip        = device["ip_address"].replace("/32", "")
    community = device["snmp_community"] or "public"

    version   = device["snmp_version"] or "2c"
    async def generate():
        from pysnmp.hlapi.v3arch.asyncio import (
            SnmpEngine, CommunityData, UdpTransportTarget,
            ContextData, ObjectType, ObjectIdentity, next_cmd
        )

        engine     = SnmpEngine()
        start_oid  = "1.3.6.1"
        current    = start_oid
        count      = 0
        found      = 0
        max_oids   = 2000

        yield f"data: {_json.dumps({'type':'start'})}\n\n"

        while count < max_oids:
            try:
                transport = await UdpTransportTarget.create(
                    (ip, 161), timeout=3, retries=0
                )
                err, err_st, _, vbs = await next_cmd(
                    engine, CommunityData(community, mpModel=0 if version=="1" else 1), transport, ContextData(),
                    ObjectType(ObjectIdentity(current))
                )
                if err:
                    break

                stop = False
                for o, val in vbs:
                    oid_str = str(o)
                    val_str = str(val)

                    if not oid_str.startswith("1.3.6.1"):
                        stop = True
                        break
                    if "No Such" in val_str or "End of MIB" in val_str:
                        stop = True
                        break

                    # Skip empty values
                    if val_str.strip() == "" or val_str == "0x":
                        current = oid_str
                        count += 1
                        continue

                    classified = classify_oid(oid_str, val_str)
                    found += 1
                    count += 1
                    current = oid_str

                    yield f"data: {_json.dumps({'type':'oid','count':count,'found':found,'data':classified})}\n\n"

                if stop:
                    break

            except Exception as e:
                break

        yield f"data: {_json.dumps({'type':'done','total':count,'found':found})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@app.post("/api/oid/save/{device_id}")
async def save_discovered_oids(device_id: int, req: dict):
    """Save selected OIDs from walk discovery for monitoring."""
    oids = req.get("oids", [])
    saved = 0

    async with pool.acquire() as conn:
        for oid_def in oids:
            oid     = oid_def.get("oid")
            name    = oid_def.get("name", oid)
            unit    = oid_def.get("unit", "")
            disp    = oid_def.get("display_type", "gauge")
            is_tbl  = oid_def.get("is_table", False)

            # Check if OID already exists as template
            tmpl = await conn.fetchrow(
                "SELECT id FROM oid_templates WHERE oid=$1", oid
            )

            if tmpl:
                tmpl_id = tmpl["id"]
            else:
                # Create new template
                row = await conn.fetchrow(
                    """INSERT INTO oid_templates
                       (category_id, name, oid, unit, vendor, is_table, description)
                       VALUES (
                           (SELECT id FROM oid_categories WHERE name='Custom'),
                           $1,$2,$3,'generic',$4,$5
                       ) RETURNING id""",
                    name, oid, unit, is_tbl,
                    f"Discovered OID - {disp}"
                )
                tmpl_id = row["id"]

            # Add to device_oids
            await conn.execute(
                """INSERT INTO device_oids (device_id, oid_template_id, enabled)
                   VALUES ($1,$2,TRUE)
                   ON CONFLICT (device_id, oid_template_id) DO UPDATE SET enabled=TRUE""",
                device_id, tmpl_id
            )
            saved += 1

    return {"status": "saved", "count": saved}


# ── INTERFACE NAMES — updated endpoint ───────────────────────────────────────

# Interfaces filtered out (loopback, virtual, internal)
IF_FILTER_OUT = [
    'lo', 'loop', 'imq', 'npi', 'teql', 'sit', 'tunl',
    'gre', 'ip6tnl', 'dummy', 'bond', 'ifb'
]

def should_filter_interface(descr: str, name: str) -> bool:
    """Return True if interface should be filtered out."""
    d = (descr or '').lower()
    n = (name or '').lower()
    for f in IF_FILTER_OUT:
        if d.startswith(f) or n.startswith(f):
            return True
    return False

def friendly_name(idx: str, descr: str, name: str) -> str:
    """Return a friendly interface name."""
    if descr and descr.strip():
        # Extreme: "X440-24t Port 1" -> "Port 1"
        if 'port' in descr.lower():
            parts = descr.split()
            port_idx = next((i for i,p in enumerate(parts) if p.lower()=='port'), None)
            if port_idx is not None:
                return ' '.join(parts[port_idx:])
        return descr.strip()
    if name and name.strip():
        return name.strip()
    return f'Interface {idx}'

@app.get("/api/metrics/{device_id}/interfaces/v2")
async def get_interface_metrics_v2(device_id: int, hours: int = 6, show_virtual: bool = False):
    """Return interface data with proper names."""
    async with pool.acquire() as conn:
        # Fetch interface names
        if_names = await conn.fetch(
            "SELECT if_index, if_descr, if_name FROM interface_names WHERE device_id=$1",
            device_id
        )
        names_map = {r['if_index']: r for r in if_names}

        # Find all interface indexes with bps data
        idx_rows = await conn.fetch("""
            SELECT DISTINCT
                CASE
                    WHEN metric_name ~ '^if_in_hc\..+_bps$'
                        THEN regexp_replace(metric_name, '^if_in_hc\.(.+)_bps$', '\\1')
                    WHEN metric_name ~ '^IF In Octets\..+'
                        THEN regexp_replace(metric_name, '^IF In Octets\.(.+)$', '\\1')
                END as idx
            FROM snmp_metrics
            WHERE device_id=$1
              AND (metric_name ~ '^if_in_hc\..+_bps$'
                OR metric_name ~ '^IF In Octets\..+')
              AND time > NOW() - ($2 || ' hours')::interval
        """, device_id, str(hours))

        if not idx_rows:
            return []

        interfaces = []
        for row in idx_rows:
            idx = row['idx']
            name_info = names_map.get(idx, {})
            descr = name_info.get('if_descr', '') if name_info else ''
            iname = name_info.get('if_name', '') if name_info else ''

            # Filter virtual interfaces
            if not show_virtual and should_filter_interface(descr, iname):
                continue

            # Zadnji bps
            in_bps_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=ANY($2::text[])
                ORDER BY time DESC LIMIT 1
            """, device_id, [f"if_in_hc.{idx}_bps", f"IF In Octets.{idx}"])

            out_bps_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=ANY($2::text[])
                ORDER BY time DESC LIMIT 1
            """, device_id, [f"if_out_hc.{idx}_bps", f"IF Out Octets.{idx}"])

            status_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=$2
                ORDER BY time DESC LIMIT 1
            """, device_id, f"if_status.{idx}")

            in_total_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=ANY($2::text[])
                ORDER BY time DESC LIMIT 1
            """, device_id, [f"if_in_hc.{idx}", f"IF In Octets.{idx}"])

            out_total_row = await conn.fetchrow("""
                SELECT metric_value FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=ANY($2::text[])
                ORDER BY time DESC LIMIT 1
            """, device_id, [f"if_out_hc.{idx}", f"IF Out Octets.{idx}"])

            in_bps  = float(in_bps_row['metric_value'])  if in_bps_row  else 0
            out_bps = float(out_bps_row['metric_value']) if out_bps_row else 0

            history_in = []; history_out = []
            if in_bps > 0 or out_bps > 0:
                hist_in = await conn.fetch("""
                    SELECT time, metric_value as value FROM snmp_metrics
                    WHERE device_id=$1 AND metric_name=ANY($2::text[])
                      AND time > NOW() - ($3 || ' hours')::interval
                    ORDER BY time ASC
                """, device_id, [f"if_in_hc.{idx}_bps", f"IF In Octets.{idx}"], str(hours))
                hist_out = await conn.fetch("""
                    SELECT time, metric_value as value FROM snmp_metrics
                    WHERE device_id=$1 AND metric_name=ANY($2::text[])
                      AND time > NOW() - ($3 || ' hours')::interval
                    ORDER BY time ASC
                """, device_id, [f"if_out_hc.{idx}_bps", f"IF Out Octets.{idx}"], str(hours))
                history_in  = [{"time": r["time"].isoformat(), "value": r["value"]} for r in hist_in]
                history_out = [{"time": r["time"].isoformat(), "value": r["value"]} for r in hist_out]

            interfaces.append({
                "idx":          idx,
                "friendly_name": friendly_name(idx, descr, iname),
                "if_descr":     descr,
                "if_name":      iname,
                "in_bps":       in_bps,
                "out_bps":      out_bps,
                "status":       int(status_row['metric_value']) if status_row else None,
                "in_total":     float(in_total_row['metric_value'])  if in_total_row  else 0,
                "out_total":    float(out_total_row['metric_value']) if out_total_row else 0,
                "history_in":   history_in,
                "history_out":  history_out,
                "visible":      in_bps > 0 or out_bps > 0,
            })

    interfaces.sort(key=lambda x: int(x['idx']) if x['idx'].isdigit() else 0)
    return interfaces


@app.get("/api/devices/{device_id}/sysinfo")
async def get_device_sysinfo(device_id: int):
    """Return system info — direct SNMP GET + uptime from DB."""
    import subprocess

    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT ip_address, snmp_community, snmp_version FROM devices WHERE id=$1",
            device_id
        )
        uptime_row = await conn.fetchrow("""
            SELECT metric_value FROM snmp_metrics
            WHERE device_id=$1 AND metric_name='sys_uptime'
            ORDER BY time DESC LIMIT 1
        """, device_id)

    if not device:
        return {}

    ip        = str(device['ip_address'])
    community = device['snmp_community'] or 'public'
    version   = device['snmp_version'] or '2c'

    result = {}

    # Uptime from DB (already numeric — ticks/100 = seconds)
    if uptime_row:
        ticks = int(uptime_row['metric_value'])
        seconds = ticks // 100
        days, rem = divmod(seconds, 86400)
        hours, rem = divmod(rem, 3600)
        mins = rem // 60
        result['sys_uptime'] = f"{days}d {hours}h {mins}m"
        result['sys_uptime_ticks'] = ticks

    # Direct SNMP GET for string OIDs
    sys_oids = {
        '1.3.6.1.2.1.1.1.0': 'sys_descr',
        '1.3.6.1.2.1.1.5.0': 'sys_name',
        '1.3.6.1.2.1.1.6.0': 'sys_location',
        '1.3.6.1.2.1.1.4.0': 'sys_contact',
    }

    for oid, key in sys_oids.items():
        try:
            cmd = ["snmpget", "-v", version, "-c", community, "-Oqv", ip, oid]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
            val = r.stdout.strip().strip('"')
            if val and not val.startswith('No Such') and not val.startswith('Timeout'):
                result[key] = val
        except Exception:
            pass

    return result


# ─── ENERGY / kWh ENDPOINT ───────────────────────────────────────────────────

@app.get("/api/devices/{device_id}/energy")
async def get_energy(
    device_id: int,
    metrics: str,           # comma-separated metric names
    hours: float = 24,
    from_ts: str = None,    # ISO timestamp, optional
    to_ts: str = None       # ISO timestamp, optional
):
    """Calculate energy consumption (kWh) for given metrics over a time period.
    Uses trapezoidal integration: SUM(W * interval_s) / 3600000
    """
    metric_list = [m.strip() for m in metrics.split(",") if m.strip()]
    if not metric_list:
        return {"error": "No metrics specified"}

    async with pool.acquire() as conn:
        # Determine time filter
        if from_ts and to_ts:
            time_filter = "AND time >= $3::timestamptz AND time <= $4::timestamptz"
            params = [device_id, metric_list, from_ts, to_ts]
        else:
            time_filter = f"AND time >= NOW() - INTERVAL '{hours} hours'"
            params = [device_id, metric_list]

        rows = await conn.fetch(f"""
            WITH intervals AS (
                SELECT
                    metric_name,
                    metric_value,
                    time,
                    EXTRACT(EPOCH FROM (
                        LEAD(time) OVER (PARTITION BY metric_name ORDER BY time) - time
                    )) as interval_s
                FROM snmp_metrics
                WHERE device_id=$1
                  AND metric_name = ANY($2::text[])
                  {time_filter}
            )
            SELECT
                metric_name,
                ROUND(CAST(SUM(metric_value * interval_s) / 3600000 AS numeric), 4) as kwh,
                ROUND(CAST(AVG(metric_value) AS numeric), 2) as avg_w,
                ROUND(CAST(MAX(metric_value) AS numeric), 2) as max_w,
                COUNT(*) as samples
            FROM intervals
            WHERE interval_s IS NOT NULL
              AND interval_s < 300
            GROUP BY metric_name
            ORDER BY metric_name
        """, *params)

        result = []
        total_kwh = 0
        for r in rows:
            kwh = float(r["kwh"] or 0)
            total_kwh += kwh
            result.append({
                "metric_name": r["metric_name"],
                "kwh": kwh,
                "avg_w": float(r["avg_w"] or 0),
                "max_w": float(r["max_w"] or 0),
                "samples": r["samples"]
            })

        return {
            "metrics": result,
            "total_kwh": round(total_kwh, 4),
            "hours": hours,
            "period_label": f"{hours}h" if not from_ts else f"{from_ts} → {to_ts}"
        }

# ─── DASHBOARD GRID LAYOUT ────────────────────────────────────────────────────

@app.get("/api/devices/{device_id}/dashboard")
async def get_dashboard(device_id: int):
    """Return grid layout. Migrates from device_widgets if not found."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT layout FROM device_dashboard WHERE device_id=$1", device_id
        )
        if row:
            layout = row["layout"]
            if isinstance(layout, str):
                import json
                layout = json.loads(layout)
            return {"layout": layout}

        # Migration from device_widgets
        widgets = await conn.fetch("""
            SELECT metric_name, widget_type, position, width, label, settings
            FROM device_widgets WHERE device_id=$1 ORDER BY position
        """, device_id)

        if not widgets:
            return {"layout": []}

        # Each widget = its own row, width determines cols
        rows = []
        for i, w in enumerate(widgets):
            cols = max(1, min(4, w["width"] or 1))
            cells = [{"id": f"c{i}_0", "metric_name": w["metric_name"],
                      "widget_type": w["widget_type"],
                      "label": w["label"] or "",
                      "settings": dict(w["settings"] or {}) if isinstance(w["settings"], dict) else {}}]
            # Empty cells for remaining columns
            for j in range(1, cols):
                cells.append({"id": f"c{i}_{j}", "metric_name": None,
                              "widget_type": None, "label": "", "settings": {}})
            rows.append({"id": f"row_{i}", "height": 200, "cols": cols,
                         "cells": cells})

        # Save migration
        import json
        await conn.execute("""
            INSERT INTO device_dashboard (device_id, layout)
            VALUES ($1, $2)
            ON CONFLICT (device_id) DO UPDATE SET layout=$2, updated_at=NOW()
        """, device_id, json.dumps(rows))

        return {"layout": rows}


@app.post("/api/devices/{device_id}/dashboard")
async def save_dashboard(device_id: int, body: dict):
    """Save grid layout."""
    import json
    layout = body.get("layout", [])
    layout_str = json.dumps(layout) if not isinstance(layout, str) else layout
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO device_dashboard (device_id, layout)
            VALUES ($1, $2::jsonb)
            ON CONFLICT (device_id) DO UPDATE SET layout=$2::jsonb, updated_at=NOW()
        """, device_id, layout_str)
    return {"ok": True}

# ─── TOPOLOGY ─────────────────────────────────────────────────────────────────

# SQL for initialization:
TOPOLOGY_SQL = """
CREATE TABLE IF NOT EXISTS topology_nodes (
    device_id   INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
    x           INTEGER DEFAULT 0,
    y           INTEGER DEFAULT 0,
    updated_at  TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS topology_edges (
    id          TEXT PRIMARY KEY,
    from_id     INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    to_id       INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    label       TEXT,
    link_type   TEXT DEFAULT 'manual',  -- 'lldp' | 'manual'
    created_at  TIMESTAMP DEFAULT NOW()
);
"""

@app.get("/api/topology")
async def get_topology():
    """Return saved node positions and edges."""
    async with pool.acquire() as conn:
        node_rows = await conn.fetch("SELECT device_id as id, x, y, icon_url FROM topology_nodes")
        edge_rows = await conn.fetch(
            "SELECT id, from_id as \"from\", to_id as \"to\", label, link_type FROM topology_edges"
        )
    return {
        "nodes": [dict(r) for r in node_rows],
        "edges": [dict(r) for r in edge_rows],
    }


@app.post("/api/topology/save")
async def save_topology(data: dict):
    """Save node positions and edges."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            # Save positions
            for n in data.get("nodes", []):
                await conn.execute(
                    """INSERT INTO topology_nodes (device_id, x, y, icon_url, updated_at)
                       VALUES ($1, $2, $3, $4, NOW())
                       ON CONFLICT (device_id) DO UPDATE SET x=$2, y=$3, icon_url=$4, updated_at=NOW()""",
                    n["id"], n["x"], n["y"], n.get("icon_url")
                )
            # Save edges — delete old, insert new
            await conn.execute("DELETE FROM topology_edges")
            for e in data.get("edges", []):
                await conn.execute(
                    """INSERT INTO topology_edges (id, from_id, to_id, label, link_type)
                       VALUES ($1, $2, $3, $4, $5)
                       ON CONFLICT (id) DO NOTHING""",
                    e["id"], e["from"], e["to"],
                    e.get("label"), e.get("link_type", "manual")
                )
    return {"status": "saved"}


@app.post("/api/topology/lldp-scan")
async def lldp_scan():
    """
    LLDP scan of all devices — queries LLDP-MIB.
    Returns list of discovered links.
    """
    import asyncio
    from easysnmp import Session, EasySNMPTimeoutError, EasySNMPError

    # LLDP OID-i
    LLDP_REM_SYSNAME  = '1.0.8802.1.1.2.1.4.1.1.9'   # Neighbor name
    LLDP_REM_PORTID   = '1.0.8802.1.1.2.1.4.1.1.7'   # Neighbor port ID
    LLDP_REM_MGMT_IP  = '1.0.8802.1.1.2.1.4.2.1.4'   # Neighbor management IP
    LLDP_LOC_PORTID   = '1.0.8802.1.1.2.1.3.7.1.3'   # Local port description

    async with pool.acquire() as conn:
        devices = await conn.fetch(
            "SELECT d.id, d.name, d.ip_address, c.snmp_community, c.snmp_version "
            "FROM devices d "
            "LEFT JOIN credentials c ON d.credential_id = c.id "
            "WHERE d.ip_address IS NOT NULL"
        )

    links = []

    def scan_device(dev):
        """Synchronous SNMP LLDP walk for one device."""
        dev_links = []
        try:
            community = dev['snmp_community'] or 'public'
            session = Session(
                hostname=dev['ip_address'],
                community=community,
                version=2,
                timeout=3,
                retries=1,
            )

            # Walk LLDP Remote System Name
            try:
                neighbors = session.walk(LLDP_REM_SYSNAME)
            except (EasySNMPTimeoutError, EasySNMPError):
                return []

            # Walk Local Port descriptions
            try:
                local_ports = {str(lp.oid_index): lp.value
                               for lp in session.walk(LLDP_LOC_PORTID)}
            except Exception:
                local_ports = {}

            # Walk Remote Port ID
            try:
                rem_ports = {str(rp.oid_index): rp.value
                             for rp in session.walk(LLDP_REM_PORTID)}
            except Exception:
                rem_ports = {}

            # Walk Remote Mgmt IP
            try:
                rem_ips = {}
                for ip_entry in session.walk(LLDP_REM_MGMT_IP):
                    # Index format: time_mark.local_port.remote_idx.addr_subtype.ip1.ip2.ip3.ip4
                    parts = str(ip_entry.oid_index).split('.')
                    if len(parts) >= 4:
                        key = '.'.join(parts[:3])  # time_mark.local_port.remote_idx
                        if ip_entry.value and ip_entry.value != '':
                            # Build IP from last 4 octets
                            ip_parts = parts[-4:]
                            rem_ips[key] = '.'.join(ip_parts)
            except Exception:
                rem_ips = {}

            for neighbor in neighbors:
                oid_parts = str(neighbor.oid_index).split('.')
                if len(oid_parts) >= 3:
                    local_port_idx = oid_parts[1]
                    rem_idx = oid_parts[2]
                    key = f"0.{local_port_idx}.{rem_idx}"

                    dev_links.append({
                        'local_device': dev['name'],
                        'local_ip': dev['ip_address'],
                        'local_port': local_ports.get(local_port_idx, f'port-{local_port_idx}'),
                        'neighbor_name': neighbor.value,
                        'neighbor_port': rem_ports.get(str(neighbor.oid_index), '—'),
                        'neighbor_ip': rem_ips.get(key, ''),
                    })

        except Exception as e:
            print(f"LLDP scan error {dev['name']}: {e}")

        return dev_links

    # Scan all devices in parallel
    loop = asyncio.get_event_loop()
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [loop.run_in_executor(executor, scan_device, dict(dev)) for dev in devices]
        results = await asyncio.gather(*futures)

    for dev_links in results:
        links.extend(dev_links)

    # Deduplicate (A→B == B→A)
    seen = set()
    unique_links = []
    for link in links:
        key = tuple(sorted([link['local_device'], link['neighbor_name']]))
        if key not in seen:
            seen.add(key)
            unique_links.append(link)

    return {"links": unique_links, "count": len(unique_links)}

# ─── TOPOLOGY INTERFACE ENDPOINTS ────────────────────────────────────────────

@app.get("/api/devices/{device_id}/interfaces")
async def get_device_interfaces(device_id: int):
    """
    Return list of device interfaces with name, status and current bps.
    Source: interface_names table + latest snmp_metrics data.
    """
    async with pool.acquire() as conn:
        # Fetch interface names from interface_names
        iface_rows = await conn.fetch("""
            SELECT if_index, if_name, if_descr, if_alias, if_speed
            FROM interface_names
            WHERE device_id = $1
            ORDER BY if_index::integer
        """, device_id)

        # Fetch latest if_status per interface
        status_rows = await conn.fetch("""
            SELECT DISTINCT ON (metric_name)
                metric_name,
                metric_value,
                time
            FROM snmp_metrics
            WHERE device_id = $1
              AND metric_name LIKE 'if_status.%'
            ORDER BY metric_name, time DESC
        """, device_id)

        # Fetch latest bps per interface
        bps_in_rows = await conn.fetch("""
            SELECT DISTINCT ON (metric_name)
                metric_name,
                metric_value,
                time
            FROM snmp_metrics
            WHERE device_id = $1
              AND metric_name LIKE 'if_in_hc.%_bps'
            ORDER BY metric_name, time DESC
        """, device_id)

        bps_out_rows = await conn.fetch("""
            SELECT DISTINCT ON (metric_name)
                metric_name,
                metric_value,
                time
            FROM snmp_metrics
            WHERE device_id = $1
              AND metric_name LIKE 'if_out_hc.%_bps'
            ORDER BY metric_name, time DESC
        """, device_id)

    # Build status map by idx
    status_map = {}
    for r in status_rows:
        idx = r['metric_name'].replace('if_status.', '')
        status_map[idx] = int(r['metric_value'])  # 1=up, 2=down

    # Build bps maps by idx
    bps_in_map = {}
    for r in bps_in_rows:
        idx = r['metric_name'].replace('if_in_hc.', '').replace('_bps', '')
        bps_in_map[idx] = r['metric_value']

    bps_out_map = {}
    for r in bps_out_rows:
        idx = r['metric_name'].replace('if_out_hc.', '').replace('_bps', '')
        bps_out_map[idx] = r['metric_value']

    # If interface_names is empty, build list from snmp_metrics
    if not iface_rows:
        all_idx = set(status_map.keys()) | set(bps_in_map.keys())
        result = []
        for idx in sorted(all_idx, key=lambda x: int(x) if x.isdigit() else 0):
            status = status_map.get(idx, 0)
            result.append({
                "if_index": idx,
                "if_name": f"Interface {idx}",
                "if_descr": f"idx {idx}",
                "if_alias": "",
                "if_speed": None,
                "oper_status": status,  # 1=up, 2=down
                "status_label": "up" if status == 1 else "down",
                "bps_in": bps_in_map.get(idx, 0),
                "bps_out": bps_out_map.get(idx, 0),
            })
        return result

    # Build result iz interface_names
    result = []
    for row in iface_rows:
        idx = str(row['if_index'])
        status = status_map.get(idx, 0)
        name = row['if_name'] or row['if_descr'] or f"if{idx}"
        alias = row['if_alias'] or ""
        label = f"{name}" + (f" ({alias})" if alias else "")
        result.append({
            "if_index": idx,
            "if_name": name,
            "if_descr": row['if_descr'] or "",
            "if_alias": alias,
            "if_label": label,
            "if_speed": row['if_speed'],
            "oper_status": status,
            "status_label": "up" if status == 1 else ("down" if status == 2 else "unknown"),
            "bps_in": bps_in_map.get(idx, 0),
            "bps_out": bps_out_map.get(idx, 0),
        })
    return result


@app.get("/api/topology/edge/{edge_id}/stats")
async def get_edge_stats(edge_id: str):
    """
    Return live stats for a link (edge).
    edge_id format: 'lldp-{from_id}-{to_id}' or 'manual-{from_id}-{to_id}'
    Requires from_if_idx and to_if_idx from topology_edges.
    """
    async with pool.acquire() as conn:
        edge = await conn.fetchrow(
            "SELECT * FROM topology_edges WHERE id = $1", edge_id
        )
        if not edge:
            return {"error": "Edge not found"}

        from_id    = edge['from_id']
        to_id      = edge['to_id']
        from_if    = edge['from_if_idx']
        to_if      = edge['to_if_idx']

        async def get_latest(device_id, if_idx, metric_prefix):
            if not if_idx:
                return None
            row = await conn.fetchrow(f"""
                SELECT metric_value, time FROM snmp_metrics
                WHERE device_id=$1 AND metric_name=$2
                ORDER BY time DESC LIMIT 1
            """, device_id, f"{metric_prefix}.{if_idx}")
            return dict(row) if row else None

        # Status of both interfaces
        from_status = await get_latest(from_id, from_if, 'if_status')
        to_status   = await get_latest(to_id,   to_if,   'if_status')

        # BPS
        from_in  = await get_latest(from_id, from_if, 'if_in_hc') 
        from_out = await get_latest(from_id, from_if, 'if_out_hc')
        to_in    = await get_latest(to_id,   to_if,   'if_in_hc')
        to_out   = await get_latest(to_id,   to_if,   'if_out_hc')

        # Interface names
        from_iface = await conn.fetchrow(
            "SELECT if_name, if_alias, if_speed FROM interface_names WHERE device_id=$1 AND if_index=$2",
            from_id, from_if
        )
        to_iface = await conn.fetchrow(
            "SELECT if_name, if_alias, if_speed FROM interface_names WHERE device_id=$1 AND if_index=$2",
            to_id, to_if
        )

        from_dev = await conn.fetchrow("SELECT name FROM devices WHERE id=$1", from_id)
        to_dev   = await conn.fetchrow("SELECT name FROM devices WHERE id=$1", to_id)

    def bps_fmt(val):
        if val is None:
            return None
        v = float(val)
        if v >= 1_000_000_000:
            return f"{v/1_000_000_000:.2f} Gbps"
        if v >= 1_000_000:
            return f"{v/1_000_000:.2f} Mbps"
        if v >= 1_000:
            return f"{v/1_000:.2f} Kbps"
        return f"{v:.0f} bps"

    return {
        "edge_id": edge_id,
        "from": {
            "device_id": from_id,
            "device_name": from_dev['name'] if from_dev else str(from_id),
            "if_idx": from_if,
            "if_name": from_iface['if_name'] if from_iface else from_if,
            "if_alias": from_iface['if_alias'] if from_iface else "",
            "if_speed": from_iface['if_speed'] if from_iface else None,
            "oper_status": int(from_status['metric_value']) if from_status else 0,
            "status_label": "up" if from_status and int(from_status['metric_value']) == 1 else "down",
            "bps_in":  bps_fmt(from_in['metric_value']  if from_in  else None),
            "bps_out": bps_fmt(from_out['metric_value'] if from_out else None),
            "bps_in_raw":  float(from_in['metric_value'])  if from_in  else 0,
            "bps_out_raw": float(from_out['metric_value']) if from_out else 0,
        },
        "to": {
            "device_id": to_id,
            "device_name": to_dev['name'] if to_dev else str(to_id),
            "if_idx": to_if,
            "if_name": to_iface['if_name'] if to_iface else to_if,
            "if_alias": to_iface['if_alias'] if to_iface else "",
            "if_speed": to_iface['if_speed'] if to_iface else None,
            "oper_status": int(to_status['metric_value']) if to_status else 0,
            "status_label": "up" if to_status and int(to_status['metric_value']) == 1 else "down",
            "bps_in":  bps_fmt(to_in['metric_value']  if to_in  else None),
            "bps_out": bps_fmt(to_out['metric_value'] if to_out else None),
            "bps_in_raw":  float(to_in['metric_value'])  if to_in  else 0,
            "bps_out_raw": float(to_out['metric_value']) if to_out else 0,
        },
        "link_up": (
            (from_status and int(from_status['metric_value']) == 1) and
            (to_status   and int(to_status['metric_value'])   == 1)
        ),
    }


@app.get("/api/topology/edge/{edge_id}/history")
async def get_edge_history(edge_id: str, minutes: int = 60):
    """Return bps time graph for both ends of the link."""
    async with pool.acquire() as conn:
        edge = await conn.fetchrow(
            "SELECT from_id, to_id, from_if_idx, to_if_idx FROM topology_edges WHERE id=$1",
            edge_id
        )
        if not edge:
            return []

        async def get_history(device_id, if_idx, metric):
            if not if_idx:
                return []
            rows = await conn.fetch(f"""
                SELECT
                    time_bucket('1 minute', time) AS bucket,
                    AVG(metric_value) AS avg_bps
                FROM snmp_metrics
                WHERE device_id=$1
                  AND metric_name=$2
                  AND time > NOW() - INTERVAL '{minutes} minutes'
                GROUP BY bucket
                ORDER BY bucket ASC
            """, device_id, f"{metric}.{if_idx}_bps")
            return [{"t": r['bucket'].isoformat(), "v": round(r['avg_bps'] or 0, 2)} for r in rows]

        from_in  = await get_history(edge['from_id'], edge['from_if_idx'], 'if_in_hc')
        from_out = await get_history(edge['from_id'], edge['from_if_idx'], 'if_out_hc')
        to_in    = await get_history(edge['to_id'],   edge['to_if_idx'],   'if_in_hc')
        to_out   = await get_history(edge['to_id'],   edge['to_if_idx'],   'if_out_hc')

    return {
        "from_in":  from_in,
        "from_out": from_out,
        "to_in":    to_in,
        "to_out":   to_out,
    }



# ── Discovery endpoints ───────────────────────────────────
from fastapi import Request as _FRequest

@app.post("/api/devices/{device_id}/discover")
async def run_discovery_v2(device_id: int):
    from discovery import discover_device
    async with pool.acquire() as conn:
        device = await conn.fetchrow("SELECT id FROM devices WHERE id = $1", device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return await discover_device(pool, device_id)

@app.post("/api/devices/{device_id}/test_now")
async def test_device_now(device_id: int):
    """Manual trigger za ping/http test - izven rednega intervala"""
    import asyncio, time
    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT id, ip_address, monitor_type, url FROM devices WHERE id = $1", device_id
        )
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    monitor_type = device['monitor_type']
    result = {}

    if monitor_type == 'ping':
        import subprocess
        ip = str(device['ip_address']).replace('/32','')
        try:
            proc = await asyncio.create_subprocess_exec(
                'ping', '-c', '4', '-W', '2', ip,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
            output = stdout.decode()
            # Parse RTT
            import re
            rtt_match = re.search(r'rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)', output)
            loss_match = re.search(r'(\d+)% packet loss', output)
            result = {
                'reachable': proc.returncode == 0,
                'rtt_min': float(rtt_match.group(1)) if rtt_match else None,
                'rtt_avg': float(rtt_match.group(2)) if rtt_match else None,
                'rtt_max': float(rtt_match.group(3)) if rtt_match else None,
                'loss_pct': float(loss_match.group(1)) if loss_match else 100.0,
            }
        except Exception as e:
            result = {'reachable': False, 'error': str(e)}

    elif monitor_type == 'http':
        url = device['url'] or f"http://{str(device['ip_address']).replace('/32','')}"
        try:
            import httpx
            t0 = time.monotonic()
            async with httpx.AsyncClient(verify=False, follow_redirects=True, timeout=10) as client:
                resp = await client.get(url)
                elapsed = (time.monotonic() - t0) * 1000
                result = {
                    'reachable': resp.status_code < 500,
                    'status_code': resp.status_code,
                    'response_ms': round(elapsed, 1),
                }
        except Exception as e:
            result = {'reachable': False, 'error': str(e)}
    else:
        raise HTTPException(status_code=400, detail="test_now is only for ping/http devices")

    return {'device_id': device_id, 'monitor_type': monitor_type, 'result': result, 'timestamp': time.time()}

@app.post("/api/devices/{device_id}/discover/apply")
async def apply_discovery_v2(device_id: int, req: _FRequest):
    from discovery import apply_wizard_selection
    body = await req.json()
    return await apply_wizard_selection(pool, device_id, body.get("selected_oids", []), save_as_profile=body.get("save_as_profile"))

@app.get("/api/devices/{device_id}/discover/results")
async def discovery_results_v2(device_id: int):
    from discovery import get_discovery_results
    rows = await get_discovery_results(pool, device_id)
    return {"device_id": device_id, "oids": rows, "total": len(rows)}



# ── DEVICE WIDGETS ────────────────────────────────────────────────────────────
@app.get("/api/devices/{device_id}/widgets")
async def get_widgets(device_id: int):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT id, metric_name, widget_type, width, label, settings FROM device_widgets WHERE device_id=$1 ORDER BY position",
            device_id
        )
    return [{"id": r["id"], "metric_name": r["metric_name"], "widget_type": r["widget_type"],
             "width": r["width"], "label": r["label"] or "", "settings": r["settings"] or {}} for r in rows]

@app.post("/api/devices/{device_id}/widgets")
async def save_widgets(device_id: int, body: dict):
    widgets = body.get("widgets", [])
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM device_widgets WHERE device_id=$1", device_id)
        for i, w in enumerate(widgets):
            await conn.execute(
                """INSERT INTO device_widgets (device_id, metric_name, widget_type, width, label, settings, position)
                   VALUES ($1,$2,$3,$4,$5,$6,$7)""",
                device_id, w["metric_name"], w.get("widget_type","value"),
                w.get("width",1), w.get("label",""), json.dumps(w.get("settings",{})), i
            )
    return {"ok": True}

# ── HOME DASHBOARD ──────────────────────────────────────────────
@app.get("/api/home-dashboard")
async def get_home_dashboard():
    import json as _json
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT layout FROM home_dashboard WHERE id=1")
        if row:
            val = row["layout"]
            if isinstance(val, str):
                val = _json.loads(val)
            return {"layout": val}
        return {"layout": []}

@app.put("/api/home-dashboard")
async def save_home_dashboard(body: dict):
    layout = body.get("layout", [])
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO home_dashboard (id, layout) VALUES (1, $1::jsonb)
            ON CONFLICT (id) DO UPDATE SET layout=$1::jsonb, updated_at=now()
        """, __import__('json').dumps(layout) if isinstance(layout, list) else layout)
    return {"ok": True}

# ── OID LOOKUP / TRANSLATE ──────────────────────────────────────
@app.get("/api/oid/translate")
async def oid_translate(oid: str):
    """Translate numeric OID to name from MIB database."""
    import subprocess, re
    oid_clean = oid.strip().lstrip('.')
    try:
        r = subprocess.run(
            ["snmptranslate", "-m", "ALL", f".{oid_clean}"],
            capture_output=True, text=True, timeout=5
        )
        result = r.stdout.strip()
        if result and r.returncode == 0:
            return {"oid": oid_clean, "name": result, "found": True}
        # Try without leading dot
        r2 = subprocess.run(
            ["snmptranslate", "-m", "ALL", oid_clean],
            capture_output=True, text=True, timeout=5
        )
        result2 = r2.stdout.strip()
        if result2 and r2.returncode == 0:
            return {"oid": oid_clean, "name": result2, "found": True}
    except Exception as e:
        pass
    return {"oid": oid_clean, "name": oid_clean, "found": False}

@app.post("/api/oid/translate-bulk")
async def oid_translate_bulk(body: dict):
    """Translate a list of OIDs at once."""
    import subprocess
    oids = body.get("oids", [])
    results = {}
    for oid in oids[:200]:  # max 200
        oid_clean = oid.strip().lstrip('.')
        try:
            r = subprocess.run(
                ["snmptranslate", "-m", "ALL", f".{oid_clean}"],
                capture_output=True, text=True, timeout=3
            )
            name = r.stdout.strip()
            results[oid] = name if (name and r.returncode == 0) else oid
        except:
            results[oid] = oid
    return results

@app.post("/api/devices/{device_id}/snmpwalk")
async def snmp_walk_device(device_id: int, body: dict):
    """Execute SNMP walk on device and return results with MIB names."""
    import subprocess, re
    base_oid = body.get("oid", "1.3.6.1.2.1")
    async with pool.acquire() as conn:
        device = await conn.fetchrow("SELECT * FROM devices WHERE id=$1", device_id)
        if not device:
            return {"error": "Device not found"}
    ip = str(device["ip_address"]).replace("/32", "")
    version = device["snmp_version"] or "2c"
    community = device["snmp_community"] or "public"
    port = device["snmp_port"] or 161
    try:
        r = subprocess.run(
            ["snmpwalk", "-v", version, "-c", community,
             "-On", "-Oq", "-t", "5", "-r", "1",
             f"{ip}:{port}", base_oid],
            capture_output=True, text=True, timeout=30
        )
        lines = []
        for line in r.stdout.strip().split("\n")[:500]:
            line = line.strip()
            if not line:
                continue
            parts = line.split(" ", 1)
            if len(parts) == 2:
                oid_part, val = parts
                lines.append({"oid": oid_part.lstrip("."), "value": val.strip()})
        return {"results": lines, "count": len(lines), "base_oid": base_oid}
    except subprocess.TimeoutExpired:
        return {"error": "Timeout — device not responding", "results": []}
    except Exception as e:
        return {"error": str(e), "results": []}

# ── AUTH ──────────────────────────────────────────────────────────────────────
import bcrypt
from jose import JWTError, jwt
from datetime import datetime, timedelta
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY environment variable not set")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 480  # 8 hours

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return {"username": username, "role": payload.get("role")}
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ── LICENSE ───────────────────────────────────────────────────────────────────
import time as _time
from fastapi import Request
from fastapi.responses import JSONResponse

LICENSE_ACTIVATE_URL = "https://netsnmpmon.com/api/index.php?action=activate"
LICENSE_CHECK_URL = "https://netsnmpmon.com/api/index.php?action=check"
LICENSE_CACHE_TTL = 60  # seconds
LICENSE_GRACE_PERIOD_DAYS = 30
LICENSE_EXEMPT_PATHS = ("/api/license/", "/api/auth/login", "/api/health")

_license_cache = {"status": "unlicensed", "checked_at": 0.0}

async def _fetch_license_status(force: bool = False) -> str:
    """Cached license_status lookup, refreshed from the DB at most once per LICENSE_CACHE_TTL."""
    now = _time.monotonic()
    if not force and (now - _license_cache["checked_at"]) < LICENSE_CACHE_TTL:
        return _license_cache["status"]
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT value FROM system_settings WHERE key='license_status'")
    _license_cache["status"] = row["value"] if row else "unlicensed"
    _license_cache["checked_at"] = now
    return _license_cache["status"]

@app.middleware("http")
async def license_check_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and not any(path == p or path.startswith(p) for p in LICENSE_EXEMPT_PATHS):
        status_ = await _fetch_license_status()
        if status_ != "active":
            return JSONResponse(
                status_code=403,
                content={"detail": "No valid license. Please activate at /api/license/activate"},
            )
    return await call_next(request)

@app.get("/api/license/status")
async def license_status():
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT key, value FROM system_settings WHERE key = ANY($1)",
            ["license_status", "license_key", "license_name", "license_email"],
        )
    data = {r["key"]: r["value"] for r in rows}
    return {
        "status": data.get("license_status", "unlicensed"),
        "key": data.get("license_key"),
        "name": data.get("license_name"),
        "email": data.get("license_email"),
    }

@app.post("/api/license/activate")
async def activate_license(data: dict, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")

    license_key = (data.get("license_key") or "").strip()
    if not license_key:
        raise HTTPException(status_code=400, detail="license_key is required")

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(LICENSE_ACTIVATE_URL, json={
                "license_key": license_key,
            })
        result = resp.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Could not reach license server: {e}")

    valid = bool(result.get("valid"))
    message = result.get("message") or result.get("error") or ""

    if valid:
        license_name = result.get("name") or result.get("license_name") or ""
        license_email = result.get("email") or result.get("license_email") or ""
        async with pool.acquire() as conn:
            for key, value in (
                ("license_key", license_key),
                ("license_status", "active"),
                ("license_name", license_name),
                ("license_email", license_email),
                ("license_last_check", ""),
            ):
                await conn.execute("""
                    INSERT INTO system_settings (key, value, updated_at)
                    VALUES ($1, $2, NOW())
                    ON CONFLICT (key) DO UPDATE SET value=$2, updated_at=NOW()
                """, key, value)
        _license_cache["status"] = "active"
        _license_cache["checked_at"] = _time.monotonic()

    return {"valid": valid, "message": message}

async def _set_license_status(new_status: str):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO system_settings (key, value, updated_at)
            VALUES ('license_status', $1, NOW())
            ON CONFLICT (key) DO UPDATE SET value=$1, updated_at=NOW()
        """, new_status)
    _license_cache["status"] = new_status
    _license_cache["checked_at"] = _time.monotonic()

async def _set_license_last_check(timestamp: datetime):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO system_settings (key, value, updated_at)
            VALUES ('license_last_check', $1, NOW())
            ON CONFLICT (key) DO UPDATE SET value=$1, updated_at=NOW()
        """, timestamp.isoformat())

async def _handle_license_check_failure():
    """Remote check failed (network error/timeout): fall back to the last successful validation."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT value FROM system_settings WHERE key='license_last_check'")

    last_check = None
    if row and row["value"]:
        try:
            last_check = datetime.fromisoformat(row["value"])
        except ValueError:
            last_check = None

    if last_check is not None:
        days_since = (datetime.utcnow() - last_check).total_seconds() / 86400
        if days_since < LICENSE_GRACE_PERIOD_DAYS:
            print(f"License check: NETWORK ERROR - using cached status (last verified {days_since:.1f} days ago)")
            return

    print("License check: NETWORK ERROR - grace period expired (>30 days), requiring re-activation")
    await _set_license_status("unlicensed")

async def _check_license_remote():
    """Re-validate the stored license_key against the remote license server on startup."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT value FROM system_settings WHERE key='license_key'")
    license_key = row["value"] if row else None
    if not license_key:
        print("License check: no license_key configured")
        return

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(LICENSE_CHECK_URL, json={"license_key": license_key})
        result = resp.json()
        valid = bool(result.get("valid"))
    except Exception:
        await _handle_license_check_failure()
        return

    if valid:
        print("License check: VALID")
        await _set_license_status("active")
        await _set_license_last_check(datetime.utcnow())
    else:
        print("License check: INVALID - license revoked on remote server")
        await _set_license_status("unlicensed")

@app.post("/api/devices/{device_id}/generate-vendor-profile")
async def generate_vendor_profile(device_id: int, current_user: dict = Depends(get_current_user)):
    """Generate vendor profile JSON from active device OIDs and save to custom/."""
    if current_user['role'] != 'admin':
        raise HTTPException(403, "Admin only")

    async with pool.acquire() as conn:
        device = await conn.fetchrow("""
            SELECT id, name, ip_address::text, device_type, vendor, model,
                   sys_object_id, snmp_community, snmp_version, snmp_port
            FROM devices WHERE id=$1
        """, device_id)
        if not device:
            raise HTTPException(404, "Device not found")

        oids = await conn.fetch("""
            SELECT
                COALESCE(t.name, d.custom_name)    AS name,
                COALESCE(t.oid,  d.custom_oid)     AS oid,
                COALESCE(d.custom_unit, t.unit, '') AS unit,
                d.tier,
                t.is_table
            FROM device_oids d
            LEFT JOIN oid_templates t ON t.id = d.oid_template_id
            WHERE d.device_id=$1 AND d.enabled=TRUE
            ORDER BY d.tier, COALESCE(t.name, d.custom_name)
        """, device_id)

    if not oids:
        raise HTTPException(400, "Device has no active OIDs. Run Discovery first.")

    d = dict(device)
    vendor      = (d.get("vendor") or "unknown").lower().replace(" ", "_")
    device_type = (d.get("device_type") or "unknown").lower().replace(" ", "_")
    sysoid      = d.get("sys_object_id") or ""

    profile = {
        "name":           f"{d.get('vendor','').title()} {d.get('model') or device_type.title()}",
        "vendor":         vendor,
        "device_type":    device_type,
        "sysoid_prefix":  sysoid,
        "generated_from": f"device_id={device_id} ({d['name']})",
        "oids": []
    }

    for row in oids:
        r = dict(row)
        if not r.get("oid") or not r.get("name"):
            continue
        profile["oids"].append({
            "name":     r["name"],
            "oid":      r["oid"],
            "is_table": bool(r.get("is_table", False)),
            "unit":     r.get("unit") or "",
            "tier":     r.get("tier") or 1,
        })

    import json as _json
    from pathlib import Path
    custom_dir = Path("/app/vendor_profiles/custom")
    custom_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{vendor}_{device_type}.json"
    filepath = custom_dir / filename
    with open(filepath, "w") as f:
        _json.dump(profile, f, indent=2)

    return {
        "ok":        True,
        "filename":  filename,
        "filepath":  str(filepath),
        "oid_count": len(profile["oids"]),
        "profile":   profile,
    }

@app.post("/api/auth/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    async with pool.acquire() as conn:
        user = await conn.fetchrow(
            "SELECT * FROM users WHERE username=$1 AND active=TRUE", form_data.username)
        if not user:
            raise HTTPException(status_code=401, detail="Incorrect username or password")
        if not bcrypt.checkpw(form_data.password.encode(), user['password_hash'].encode()):
            raise HTTPException(status_code=401, detail="Incorrect username or password")
        await conn.execute("UPDATE users SET last_login=NOW() WHERE id=$1", user['id'])
        token = create_access_token({"sub": user['username'], "role": user['role'], "full_name": user['full_name']})
        return {"access_token": token, "token_type": "bearer", "role": user['role'], "username": user['username'], "full_name": user['full_name']}


# ── SYSLOG RULES ─────────────────────────────────────────────────────────────

@app.get("/api/syslog/rules")
async def get_syslog_rules():
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT r.*, d.name as device_name,
                   h.hit_count, h.last_hit
            FROM syslog_rules r
            LEFT JOIN devices d ON d.id = r.device_id
            LEFT JOIN syslog_rule_hits h ON h.rule_id = r.id
            ORDER BY r.id
        """)
    return [dict(r) for r in rows]

@app.post("/api/syslog/rules")
async def create_syslog_rule(data: dict, user=Depends(get_current_user)):
    if user['role'] != 'admin':
        raise HTTPException(403, "Admin only")
    async with pool.acquire() as conn:
        row = await conn.fetchrow("""
            INSERT INTO syslog_rules
                (name, description, enabled, device_id, source_ip, severity_max, facility,
                 app_name, match_type, match_pattern, alert_severity, alert_type,
                 notify, create_alert, cooldown_sec, is_advanced)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16)
            RETURNING *
        """,
            data.get('name',''),
            data.get('description'),
            data.get('enabled', True),
            data.get('device_id'),
            data.get('source_ip') or None,
            data.get('severity_max'),
            data.get('facility'),
            data.get('app_name'),
            data.get('match_type','contains'),
            data.get('match_pattern'),
            data.get('alert_severity','warning'),
            data.get('alert_type','syslog'),
            data.get('notify', True),
            data.get('create_alert', True),
            data.get('cooldown_sec', 300),
            data.get('is_advanced', False),
        )
    return dict(row)

@app.put("/api/syslog/rules/{rule_id}")
async def update_syslog_rule(rule_id: int, data: dict, user=Depends(get_current_user)):
    if user['role'] != 'admin':
        raise HTTPException(403, "Admin only")
    async with pool.acquire() as conn:
        row = await conn.fetchrow("""
            UPDATE syslog_rules SET
                name=$1, description=$2, enabled=$3, device_id=$4, source_ip=$5,
                severity_max=$6, facility=$7, app_name=$8, match_type=$9,
                match_pattern=$10, alert_severity=$11, alert_type=$12,
                notify=$13, create_alert=$14, cooldown_sec=$15,
                is_advanced=$16, updated_at=NOW()
            WHERE id=$17 RETURNING *
        """,
            data.get('name',''),
            data.get('description'),
            data.get('enabled', True),
            data.get('device_id'),
            data.get('source_ip') or None,
            data.get('severity_max'),
            data.get('facility'),
            data.get('app_name'),
            data.get('match_type','contains'),
            data.get('match_pattern'),
            data.get('alert_severity','warning'),
            data.get('alert_type','syslog'),
            data.get('notify', True),
            data.get('create_alert', True),
            data.get('cooldown_sec', 300),
            data.get('is_advanced', False),
            rule_id,
        )
    if not row:
        raise HTTPException(404, "Rule not found")
    return dict(row)

@app.delete("/api/syslog/rules/{rule_id}")
async def delete_syslog_rule(rule_id: int, user=Depends(get_current_user)):
    if user['role'] != 'admin':
        raise HTTPException(403, "Admin only")
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM syslog_rules WHERE id=$1", rule_id)
    return {"status": "deleted"}

@app.patch("/api/syslog/rules/{rule_id}/toggle")
async def toggle_syslog_rule(rule_id: int, user=Depends(get_current_user)):
    if user['role'] != 'admin':
        raise HTTPException(403, "Admin only")
    async with pool.acquire() as conn:
        row = await conn.fetchrow("""
            UPDATE syslog_rules SET enabled = NOT enabled, updated_at=NOW()
            WHERE id=$1 RETURNING id, enabled
        """, rule_id)
    if not row:
        raise HTTPException(404, "Rule not found")
    return {"id": row["id"], "enabled": row["enabled"]}

@app.post("/api/syslog/rules/{rule_id}/test")
async def test_syslog_rule(rule_id: int, data: dict, user=Depends(get_current_user)):
    """Test rule against a sample message."""
    async with pool.acquire() as conn:
        rule = await conn.fetchrow("SELECT * FROM syslog_rules WHERE id=$1", rule_id)
    if not rule:
        raise HTTPException(404, "Rule not found")
    rule = dict(rule)
    import re
    test_msg = data.get('message','')
    test_sev  = data.get('severity', 3)
    test_app  = data.get('app_name','')
    parsed = {'message': test_msg, 'severity': test_sev,
              'app_name': test_app, 'facility': data.get('facility')}
    # Simuliraj rule_matches
    match = True
    reasons = []
    if rule['severity_max'] is not None:
        if test_sev > rule['severity_max']:
            match = False
            reasons.append(f"severity {test_sev} > max {rule['severity_max']}")
    if rule['app_name']:
        if rule['app_name'].lower() not in test_app.lower():
            match = False
            reasons.append(f"app_name '{test_app}' does not contain '{rule['app_name']}'")
    if rule['match_pattern']:
        mt = rule['match_type'] or 'contains'
        if mt == 'contains':
            if rule['match_pattern'].lower() not in test_msg.lower():
                match = False
                reasons.append(f"message does not contain '{rule['match_pattern']}'")
        elif mt == 'regex':
            try:
                if not re.search(rule['match_pattern'], test_msg, re.IGNORECASE):
                    match = False
                    reasons.append(f"regex '{rule['match_pattern']}' does not match")
            except re.error as e:
                match = False
                reasons.append(f"invalid regex: {e}")
        elif mt == 'exact':
            if rule['match_pattern'].lower() != test_msg.lower():
                match = False
                reasons.append(f"message is not exactly '{rule['match_pattern']}'")
    return {
        "match": match,
        "rule_name": rule['name'],
        "reasons": reasons if not match else ["✅ All conditions satisfied"],
        "would_alert": match and rule['create_alert'],
        "would_notify": match and rule['notify'],
    }


@app.get("/api/auth/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return current_user

@app.get("/api/users")
async def get_users(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, username, role, full_name, created_at, last_login, active FROM users ORDER BY id")
        return [dict(r) for r in rows]

@app.post("/api/users")
async def create_user(data: dict, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    hashed = bcrypt.hashpw(data['password'].encode(), bcrypt.gensalt(12)).decode()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "INSERT INTO users (username, password_hash, role, full_name) VALUES ($1,$2,$3,$4) RETURNING id",
            data['username'], hashed, data.get('role','viewer'), data.get('full_name',''))
        return {"id": row['id'], "message": "User created"}

@app.put("/api/users/{user_id}")
async def update_user(user_id: int, data: dict, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    async with pool.acquire() as conn:
        if 'password' in data and data['password']:
            hashed = bcrypt.hashpw(data['password'].encode(), bcrypt.gensalt(12)).decode()
            await conn.execute("UPDATE users SET password_hash=$1 WHERE id=$2", hashed, user_id)
        await conn.execute(
            "UPDATE users SET role=$1, full_name=$2, active=$3 WHERE id=$4",
            data.get('role','viewer'), data.get('full_name',''), data.get('active', True), user_id)
        return {"message": "Updated"}

@app.delete("/api/users/{user_id}")
async def delete_user(user_id: int, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM users WHERE id=$1 AND username != 'admin'", user_id)
        return {"message": "Deleted"}

# ── SYSTEM SETTINGS ───────────────────────────────────────────────────────────

import subprocess, io
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
import bcrypt

@app.get("/api/system/info")
async def system_info(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    async with pool.acquire() as conn:
        # DB sizes by table
        tables = await conn.fetch("""
            SELECT tablename,
                   pg_size_pretty(pg_total_relation_size('public.'||tablename)) as size,
                   pg_total_relation_size('public.'||tablename) as size_bytes
            FROM pg_tables
            WHERE schemaname='public'
            ORDER BY pg_total_relation_size('public.'||tablename) DESC
        """)
        # Total DB size
        db_size = await conn.fetchrow("""
            SELECT pg_size_pretty(pg_database_size(current_database())) as total,
                   pg_database_size(current_database()) as total_bytes
        """)
        # Row counts in key tables
        counts = {}
        for tbl in ['syslog_events','snmp_metrics','alerts','notification_log']:
            try:
                row = await conn.fetchrow(f"SELECT count(*) as n FROM {tbl}")
                counts[tbl] = row['n']
            except:
                counts[tbl] = 0

    # Docker container status
    containers = []
    try:
        result = subprocess.run(
            ['docker', 'ps', '--format', '{{.Names}}\t{{.Status}}\t{{.Image}}'],
            capture_output=True, text=True, timeout=5
        )
        for line in result.stdout.strip().split('\n'):
            if line:
                parts = line.split('\t')
                if len(parts) == 3:
                    containers.append({
                        'name': parts[0],
                        'status': parts[1],
                        'image': parts[2]
                    })
    except:
        pass

    return {
        "db_size": dict(db_size),
        "tables": [dict(t) for t in tables],
        "row_counts": counts,
        "containers": containers,
    }

@app.get("/api/system/settings")
async def get_system_settings(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT key, value FROM system_settings ORDER BY key")
        return {r['key']: r['value'] for r in rows}

@app.put("/api/system/settings")
async def update_system_settings(data: dict, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    async with pool.acquire() as conn:
        for key, value in data.items():
            await conn.execute("""
                INSERT INTO system_settings (key, value, updated_at)
                VALUES ($1, $2, NOW())
                ON CONFLICT (key) DO UPDATE SET value=$2, updated_at=NOW()
            """, key, str(value))
    return {"message": "Settings saved"}

@app.post("/api/system/cleanup")
async def run_cleanup(data: dict, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")

    results = {}
    print(f"CLEANUP REQUEST DATA: {data}")
    async with pool.acquire() as conn:
        # Syslog cleanup
        if data.get('syslog'):
            days = int(data.get('syslog_days', 90))
            r = await conn.fetchrow(
                f"WITH d AS (DELETE FROM syslog_events WHERE received_at < NOW() - '{days} days'::interval RETURNING 1) SELECT count(*) as n FROM d"
            )
            results['syslog'] = r['n']

        # SNMP metrics cleanup
        if data.get('metrics'):
            days = int(data.get('metrics_days', 365))
            r = await conn.fetchrow(
                f"WITH d AS (DELETE FROM snmp_metrics WHERE time < NOW() - '{days} days'::interval RETURNING 1) SELECT count(*) as n FROM d"
            )
            results['metrics'] = r['n']

        # Alerts cleanup
        if data.get('alerts'):
            days = int(data.get('alerts_days', 180))
            n = await conn.fetchval(
                "SELECT count(*) FROM alerts WHERE triggered_at < NOW() - ($1 * interval '1 day') AND resolved_at IS NOT NULL",
                days
            )
            await conn.execute(
                "DELETE FROM alerts WHERE triggered_at < NOW() - ($1 * interval '1 day') AND resolved_at IS NOT NULL",
                days
            )
            results['alerts'] = n

        # Notification log cleanup
        if data.get('notify_log'):
            days = int(data.get('notify_log_days', 90))
            r = await conn.fetchrow(
                f"WITH d AS (DELETE FROM notification_log WHERE sent_at < NOW() - '{days} days'::interval RETURNING 1) SELECT count(*) as n FROM d"
            )
            results['notify_log'] = r['n']

        # Discovery results cleanup
        if data.get('discovery'):
            r = await conn.fetchrow(
                "WITH d AS (DELETE FROM discovery_results WHERE created_at < NOW() - interval '30 days' RETURNING 1) SELECT count(*) as n FROM d"
            )
            results['discovery'] = r['n']

    return {"deleted": results}

@app.post("/api/system/vacuum")
async def run_vacuum(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    async with pool.acquire() as conn:
        # VACUUM ANALYZE on key tables
        for tbl in ['syslog_events', 'snmp_metrics', 'alerts', 'notification_log', 'devices']:
            try:
                await conn.execute(f"VACUUM ANALYZE {tbl}")
            except:
                pass
    return {"message": "VACUUM ANALYZE complete"}

# Tabele za selective backup
BACKUP_GROUPS = {
    "config": {
        "label": "SNMP configuration",
        "tables": ["devices", "credentials", "device_oids", "device_thresholds",
                   "device_widgets", "device_dashboard", "home_dashboard",
                   "oid_templates", "oid_categories", "oid_value_maps",
                   "vendor_profiles", "discovered_oids", "interface_names",
                   "notification_config"]
    },
    "users": {
        "label": "Users",
        "tables": ["users"]
    },
    "topology": {
        "label": "Topology",
        "tables": ["topology_nodes", "topology_edges", "lldp_neighbors"]
    },
    "alerts": {
        "label": "Alarms & notifications",
        "tables": ["alerts", "notification_log"]
    },
    "syslog": {
        "label": "Syslog",
        "tables": ["syslog_events"]
    },
    "metrics": {
        "label": "SNMP Metrics",
        "tables": ["snmp_metrics"]
    },
}

@app.get("/api/system/backup/sizes")
async def backup_sizes(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    async with pool.acquire() as conn:
        sizes = {}
        for group, info in BACKUP_GROUPS.items():
            total = 0
            for tbl in info["tables"]:
                try:
                    # Check if it's a hypertable (TimescaleDB)
                    is_hyper = await conn.fetchval(
                        "SELECT count(*) FROM timescaledb_information.hypertables WHERE hypertable_name=$1",
                        tbl
                    )
                    if is_hyper:
                        row = await conn.fetchrow(
                            "SELECT hypertable_size(format('%I.%I', hypertable_schema, hypertable_name)::regclass) as s "
                            "FROM timescaledb_information.hypertables WHERE hypertable_name=$1",
                            tbl
                        )
                    else:
                        row = await conn.fetchrow(
                            "SELECT pg_total_relation_size($1::regclass) as s",
                            f"public.{tbl}"
                        )
                    if row and row["s"]:
                        total += row["s"]
                except:
                    pass
            sizes[group] = {
                "label": info["label"],
                "size_bytes": total,
                "size_pretty": ""
            }
        # Convert to human-readable
        for g in sizes:
            b = sizes[g]["size_bytes"]
            if b > 1e9:   sizes[g]["size_pretty"] = f"{b/1e9:.1f} GB"
            elif b > 1e6: sizes[g]["size_pretty"] = f"{b/1e6:.1f} MB"
            elif b > 1e3: sizes[g]["size_pretty"] = f"{b/1e3:.1f} KB"
            else:         sizes[g]["size_pretty"] = f"{b} B"
        return sizes

@app.get("/api/system/backup")
async def download_backup(
    groups: str = "config",
    current_user: dict = Depends(get_current_user)
):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")

    db_host = os.getenv("DB_HOST", "172.20.0.2")
    db_user = os.getenv("DB_USER", "netadmin")
    db_pass = os.getenv("DB_PASSWORD", "changeme123")
    db_name = os.getenv("DB_NAME", "netsnmpmon")

    # Determine tables
    selected_groups = groups.split(",")
    tables = []
    labels = []
    for g in selected_groups:
        if g in BACKUP_GROUPS:
            tables.extend(BACKUP_GROUPS[g]["tables"])
            labels.append(BACKUP_GROUPS[g]["label"])

    if not tables:
        raise HTTPException(status_code=400, detail="No group selected")

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename  = f"netsnmpmon_backup_{'_'.join(selected_groups)}_{timestamp}.sql"

    env = os.environ.copy()
    env["PGPASSWORD"] = db_pass

    # Build pg_dump command with -t for each table
    # For TimescaleDB hypertables also add chunk tables
    cmd = ["pg_dump", "-h", db_host, "-U", db_user, "-d", db_name, "--no-password", "-F", "p"]
    
    async with pool.acquire() as conn:
        for tbl in tables:
            cmd.extend(["-t", f"public.{tbl}"])
            # Preveri ali je hypertable in dodaj chunke
            try:
                chunks = await conn.fetch(
                    """SELECT chunk_schema || '.' || chunk_name as chunk
                       FROM timescaledb_information.chunks
                       WHERE hypertable_name = $1""",
                    tbl
                )
                for chunk in chunks:
                    cmd.extend(["-t", chunk["chunk"]])
            except:
                pass

    try:
        result = subprocess.run(cmd, capture_output=True, env=env, timeout=600)
        if result.returncode != 0:
            raise HTTPException(status_code=500, detail=f"pg_dump error: {result.stderr.decode()}")

        return StreamingResponse(
            io.BytesIO(result.stdout),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=500, detail="pg_dump timeout (>600s)")
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail="pg_dump not installed")

# ── BACKGROUND BACKUP SISTEM ──────────────────────────────────────────────────

import threading, time
from pathlib import Path

BACKUP_DIR = Path("/tmp/netsnmpmon_backups")
BACKUP_DIR.mkdir(exist_ok=True)
BACKUP_RETENTION_MINUTES = 30

# In-memory job tracker
backup_jobs = {}  # job_id -> { status, progress, filename, created_at, size, error }

def _run_backup_job(job_id, db_host, db_user, db_pass, db_name, tables, filename):
    """Runs pg_dump in a background thread."""
    import subprocess, os
    from pathlib import Path
    from datetime import datetime

    filepath = BACKUP_DIR / filename
    env = os.environ.copy()
    env["PGPASSWORD"] = db_pass

    cmd = ["pg_dump", "-h", db_host, "-U", db_user, "-d", db_name, "--no-password", "-F", "p"]
    for tbl in tables:
        cmd.extend(["-t", tbl])

    backup_jobs[job_id]["status"] = "running"
    backup_jobs[job_id]["started_at"] = datetime.utcnow().isoformat()

    try:
        proc = subprocess.Popen(cmd, stdout=open(filepath, 'wb'), stderr=subprocess.PIPE, env=env)
        backup_jobs[job_id]["pid"] = proc.pid

        while proc.poll() is None:
            try:
                size = filepath.stat().st_size
                backup_jobs[job_id]["size"] = size
            except:
                pass
            time.sleep(2)

        proc.wait()
        if proc.returncode == 0:
            final_size = filepath.stat().st_size
            backup_jobs[job_id]["status"]   = "done"
            backup_jobs[job_id]["size"]     = final_size
            backup_jobs[job_id]["filepath"] = str(filepath)
            # Auto-delete po BACKUP_RETENTION_MINUTES
            def auto_delete():
                time.sleep(BACKUP_RETENTION_MINUTES * 60)
                try:
                    filepath.unlink()
                    backup_jobs[job_id]["status"] = "expired"
                except:
                    pass
            threading.Thread(target=auto_delete, daemon=True).start()
            # Avtomatska notifikacija
            def send_auto_notify(jid, size, labels, retain_min):
                import httpx, os as _os
                from datetime import datetime as _dt
                notify_url = _os.getenv("NOTIFY_URL", "http://172.20.0.8:8200")
                s = size
                if s > 1e9:   sp = f"{s/1e9:.1f} GB"
                elif s > 1e6: sp = f"{s/1e6:.1f} MB"
                elif s > 1e3: sp = f"{s/1e3:.1f} KB"
                else:         sp = f"{s} B"
                label_str = ", ".join(labels) if labels else "—"
                msg = (f"Backup is ready! "
                       f"Content: {label_str}. "
                       f"Size: {sp}. "
                       f"Available for {retain_min} minutes. "
                       f"Net-SNMPMon - System - Backup")
                unique_type = f"backup_{_dt.utcnow().strftime('%Y%m%d%H%M%S')}"
                try:
                    resp = httpx.post(f"{notify_url}/notify", json={
                        "device_id": 0,
                        "device_name": "Net-SNMPMon",
                        "alert_type": unique_type,
                        "severity": "info",
                        "message": msg,
                        "resolved": False
                    }, timeout=15)
                except Exception as e:
                    print(f"Auto notify error: {e}")
            threading.Thread(
                target=send_auto_notify,
                args=(job_id, final_size, backup_jobs[job_id].get("labels",[]), BACKUP_RETENTION_MINUTES),
                daemon=True
            ).start()
        else:
            err = proc.stderr.read().decode()
            backup_jobs[job_id]["status"] = "error"
            backup_jobs[job_id]["error"]  = err
    except Exception as e:
        backup_jobs[job_id]["status"] = "error"
        backup_jobs[job_id]["error"]  = str(e)

@app.post("/api/system/backup/start")
async def start_backup(data: dict, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")

    db_host = os.getenv("DB_HOST", "172.20.0.2")
    db_user = os.getenv("DB_USER", "netadmin")
    db_pass = os.getenv("DB_PASSWORD", "changeme123")
    db_name = os.getenv("DB_NAME", "netsnmpmon")

    selected_groups = data.get("groups", ["config"])
    tables = []
    labels = []
    for g in selected_groups:
        if g in BACKUP_GROUPS:
            tables.extend(BACKUP_GROUPS[g]["tables"])
            labels.append(BACKUP_GROUPS[g]["label"])

    # Add TimescaleDB chunks for hypertables
    async with pool.acquire() as conn:
        extra_tables = []
        for tbl in tables:
            try:
                chunks = await conn.fetch(
                    """SELECT chunk_schema || '.' || chunk_name as chunk
                       FROM timescaledb_information.chunks
                       WHERE hypertable_name = $1""", tbl
                )
                for chunk in chunks:
                    extra_tables.append(chunk["chunk"])
            except:
                pass
        all_tables = [f"public.{t}" for t in tables] + extra_tables

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    groups_str = "_".join(selected_groups)
    filename = f"netsnmpmon_backup_{groups_str}_{timestamp}.sql"
    job_id = f"{timestamp}_{groups_str}"

    backup_jobs[job_id] = {
        "status": "starting",
        "size": 0,
        "filename": filename,
        "created_at": datetime.utcnow().isoformat(),
        "groups": selected_groups,
        "labels": labels,
        "filepath": None,
        "error": None,
        "expires_in_minutes": BACKUP_RETENTION_MINUTES,
    }

    # Start in background thread
    t = threading.Thread(
        target=_run_backup_job,
        args=(job_id, db_host, db_user, db_pass, db_name, all_tables, filename),
        daemon=True
    )
    t.start()

    return {"job_id": job_id, "filename": filename}

@app.get("/api/system/backup/status/{job_id}")
async def backup_status(job_id: str, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    if job_id not in backup_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = backup_jobs[job_id]
    # Estimate progress based on expected size
    expected = 0
    async with pool.acquire() as conn:
        for g in job.get("groups", []):
            if g in BACKUP_GROUPS:
                for tbl in BACKUP_GROUPS[g]["tables"]:
                    try:
                        is_hyper = await conn.fetchval(
                            "SELECT count(*) FROM timescaledb_information.hypertables WHERE hypertable_name=$1", tbl)
                        if is_hyper:
                            row = await conn.fetchrow(
                                "SELECT hypertable_size(format('%I.%I', hypertable_schema, hypertable_name)::regclass) as s "
                                "FROM timescaledb_information.hypertables WHERE hypertable_name=$1", tbl)
                        else:
                            row = await conn.fetchrow(
                                "SELECT pg_total_relation_size($1::regclass) as s", f"public.{tbl}")
                        if row and row["s"]:
                            expected += row["s"]
                    except:
                        pass
    pct = 0
    if expected > 0 and job["size"] > 0:
        pct = min(99, int((job["size"] / expected) * 100))
    if job["status"] == "done":
        pct = 100
    return {**job, "progress_pct": pct, "expected_bytes": expected}

@app.get("/api/system/backup/download/{job_id}")
async def download_backup_job(job_id: str, token: str = None):
    # Verify token from query parameter or Authorization header
    if not token:
        raise HTTPException(status_code=401, detail="Token missing")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        role = payload.get("role")
        if role != "admin":
            raise HTTPException(status_code=403, detail="Admin access only")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    if job_id not in backup_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = backup_jobs[job_id]
    if job["status"] != "done":
        raise HTTPException(status_code=400, detail=f"Backup not complete: {job['status']}")
    filepath = Path(job["filepath"])
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File no longer available (expired)")
    def iter_file(path, chunk=4*1024*1024):  # 4MB chunks
        with open(path, "rb") as f:
            while True:
                data = f.read(chunk)
                if not data:
                    break
                yield data

    file_size = filepath.stat().st_size
    return StreamingResponse(
        iter_file(str(filepath)),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename={job['filename']}",
            "Content-Length": str(file_size),
        }
    )

@app.post("/api/system/backup/notify/{job_id}")
async def notify_backup_ready(job_id: str, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access only")
    if job_id not in backup_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = backup_jobs[job_id]
    size_pretty = ""
    s = job.get("size", 0)
    if s > 1e9:   size_pretty = f"{s/1e9:.1f} GB"
    elif s > 1e6: size_pretty = f"{s/1e6:.1f} MB"
    elif s > 1e3: size_pretty = f"{s/1e3:.1f} KB"
    else:         size_pretty = f"{s} B"

    notify_url = os.getenv("NOTIFY_URL", "http://172.20.0.8:8200")
    msg = (f"💾 <b>Backup is ready!</b>\n"
           f"Groups: {', '.join(job.get('labels', []))}\n"
           f"Size: {size_pretty}\n"
           f"⏰ Available for {BACKUP_RETENTION_MINUTES} minutes\n"
           f"🔗 Download in Net-SNMPMon → System → Backup")
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(f"{notify_url}/notify", json={
                "device_id": 0,
                "device_name": "Net-SNMPMon system",
                "alert_type": "backup_ready",
                "severity": "info",
                "message": msg,
                "resolved": True
            })
        return {"sent": True}
    except Exception as e:
        return {"sent": False, "error": str(e)}
# ── WIZARD ENDPOINTS ──────────────────────────────────────────────────────────

@app.get("/api/wizard/{device_id}")
async def get_wizard_data(device_id: int, current_user: dict = Depends(get_current_user)):
    """Vrni vse podatke za wizard — sysInfo, OID katalog, vendor profili."""
    async with pool.acquire() as conn:
        device = await conn.fetchrow("""
            SELECT id, name, ip_address::text, snmp_community, snmp_version,
                   snmp_port, device_type, vendor, sys_object_id, discovery_status
            FROM devices WHERE id=$1
        """, device_id)
        if not device:
            raise HTTPException(404, "Device not found")

        # Vendor profili za dropdown
        profiles = await conn.fetch("""
            SELECT id, oid_prefix, vendor, device_type, description
            FROM vendor_profiles ORDER BY vendor, device_type
        """)

        # Discovery rezultati (OID katalog)
        disc_results = await conn.fetch("""
            SELECT oid, raw_value, category
            FROM discovery_results
            WHERE device_id=$1
            ORDER BY category, oid
            LIMIT 200
        """, device_id)

        # Existing active OIDs
        active_oids = await conn.fetch("""
            SELECT COALESCE(t.name, d.custom_name) as name,
                   COALESCE(t.oid, d.custom_oid) as oid,
                   d.tier
            FROM device_oids d
            LEFT JOIN oid_templates t ON t.id=d.oid_template_id
            WHERE d.device_id=$1 AND d.enabled=TRUE
        """, device_id)

        # OID whitelist za predlog
        whitelist = await conn.fetch("SELECT oid_prefix, reason FROM oid_monitoring_whitelist")

        return {
            "device": dict(device),
            "vendor_profiles": [dict(p) for p in profiles],
            "discovery_results": [dict(r) for r in disc_results],
            "active_oids": [dict(o) for o in active_oids],
            "whitelist": [dict(w) for w in whitelist],
        }

@app.post("/api/wizard/{device_id}/apply")
async def apply_wizard(device_id: int, data: dict, current_user: dict = Depends(get_current_user)):
    """Shrani wizard rezultat — vendor info, device type, aktiviraj OID-e."""
    if current_user['role'] != 'admin':
        raise HTTPException(403, "Admin access only")

    async with pool.acquire() as conn:
        # Update device
        await conn.execute("""
            UPDATE devices SET
                vendor=$1, device_type=$2,
                discovery_status='profile_found'
            WHERE id=$3
        """, data.get('vendor'), data.get('device_type'), device_id)

        # Save as vendor profile if flagged
        if data.get('save_as_profile') and data.get('sys_object_id'):
            await conn.execute("""
                INSERT INTO vendor_profiles (oid_prefix, vendor, device_type, description)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (oid_prefix) DO UPDATE
                SET vendor=$2, device_type=$3, description=$4
            """, data['sys_object_id'], data.get('vendor', ''),
                data.get('device_type', ''), data.get('description', ''))

        # Aktiviraj izbrane OID-e (tier 1)
        if data.get('activate_oids'):
            for oid in data['activate_oids']:
                # Find template
                tmpl = await conn.fetchrow(
                    "SELECT id FROM oid_templates WHERE oid=$1 LIMIT 1", oid)
                if tmpl:
                    await conn.execute("""
                        INSERT INTO device_oids (device_id, oid_template_id, tier, enabled)
                        VALUES ($1, $2, 1, TRUE)
                        ON CONFLICT (device_id, oid_template_id) DO UPDATE
                        SET tier=1, enabled=TRUE
                    """, device_id, tmpl['id'])
                else:
                    # Custom OID
                    await conn.execute("""
                        INSERT INTO device_oids (device_id, custom_oid, custom_name, tier, enabled)
                        VALUES ($1, $2, $3, 1, TRUE)
                        ON CONFLICT DO NOTHING
                    """, device_id, oid, oid.split('.')[-1])

        # Deactivate tier2 for this device if flagged
        if data.get('deactivate_tier2'):
            await conn.execute("""
                UPDATE device_oids SET enabled=FALSE
                WHERE device_id=$1 AND tier=2
            """, device_id)

    return {"message": "Wizard completed successfully", "device_id": device_id}

@app.get("/api/system/ai-token")
async def get_ai_token(current_user: dict = Depends(get_current_user)):
    """Return AI token status (without the value)."""
    if current_user['role'] != 'admin':
        raise HTTPException(403, "Admin access only")
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT value FROM system_settings WHERE key='anthropic_api_key'")
        return {"configured": bool(row and row['value'] and row['value'] != '')}

# Models a user may pick for AI analysis in the wizards (see ai-assistant/main.py:ALLOWED_MODELS)
AI_MODELS = [
    {"id": "claude-haiku-4-5-20251001", "label": "Claude Haiku 4.5",
     "tier": "fast", "description": "Fastest and cheapest — good for routine OID triage."},
    {"id": "claude-sonnet-5", "label": "Claude Sonnet 5",
     "tier": "balanced", "description": "Balanced quality and cost — recommended default."},
    {"id": "claude-opus-5", "label": "Claude Opus 5",
     "tier": "best", "description": "Most capable — best for complex or unusual devices."},
]

@app.get("/api/system/ai-status")
async def get_ai_status(current_user: dict = Depends(get_current_user)):
    """Return whether AI is currently available (no admin restriction) — used by the wizards."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT value FROM system_settings WHERE key='anthropic_api_key'")
    return {"configured": bool(row and row['value'] and row['value'] != '')}

@app.get("/api/system/ai-models")
async def get_ai_models(current_user: dict = Depends(get_current_user)):
    """Return the list of AI models a user can pick between in the wizards."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT value FROM system_settings WHERE key='ai_model'")
    default_model = row["value"] if row and row["value"] else AI_MODELS[0]["id"]
    if default_model not in [m["id"] for m in AI_MODELS]:
        default_model = AI_MODELS[0]["id"]
    return {"models": AI_MODELS, "default": default_model}

@app.put("/api/system/ai-model")
async def set_ai_model(data: dict, current_user: dict = Depends(get_current_user)):
    """Set the default AI model used across wizards when not overridden per-request."""
    if current_user['role'] != 'admin':
        raise HTTPException(403, "Admin access only")
    model_id = (data.get('model') or '').strip()
    if model_id not in [m["id"] for m in AI_MODELS]:
        raise HTTPException(400, "Unknown model")
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO system_settings (key, value, updated_at)
            VALUES ('ai_model', $1, NOW())
            ON CONFLICT (key) DO UPDATE SET value=$1, updated_at=NOW()
        """, model_id)
    return {"message": "Default model saved"}

@app.put("/api/system/ai-token")
async def set_ai_token(data: dict, current_user: dict = Depends(get_current_user)):
    """Set the Anthropic API token."""
    if current_user['role'] != 'admin':
        raise HTTPException(403, "Admin access only")
    token = data.get('token', '').strip()
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO system_settings (key, value, updated_at)
            VALUES ('anthropic_api_key', $1, NOW())
            ON CONFLICT (key) DO UPDATE SET value=$1, updated_at=NOW()
        """, token)
    # Posodobi AI assistant env
    return {"message": "Token shranjen"}


# ── MONITORING TEMPLATES ──────────────────────────────────────────────────────
@app.get("/api/templates")
async def get_templates():
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT t.*, 
                   count(to2.id) as oid_count,
                   u.username as author
            FROM monitoring_templates t
            LEFT JOIN template_oids to2 ON to2.template_id = t.id
            LEFT JOIN users u ON u.id = t.created_by
            GROUP BY t.id, u.username
            ORDER BY t.name
        """)
    return [dict(r) for r in rows]

@app.post("/api/templates/from-dashboard/{device_id}")
async def save_dashboard_as_template(device_id: int, data: dict):
    """Shrani trenutni dashboard naprave kot nov template (layout + tier1 OID-i)."""
    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT name, vendor, device_type FROM devices WHERE id=$1", device_id)
        if not device:
            return {"error": "Naprava ne obstaja"}
        dash = await conn.fetchrow(
            "SELECT layout FROM device_dashboard WHERE device_id=$1", device_id)
        if not dash:
            return {"error": "Naprava nima dashboarda"}
        user_id = None
        name = data.get("name") or f"{device['name']} - {device['device_type']} template"
        row = await conn.fetchrow("""
            INSERT INTO monitoring_templates
                (name, description, vendor, device_type, is_public, created_by)
            VALUES ($1,$2,$3,$4,$5,$6)
            RETURNING id
        """, name,
            data.get("description", f"AI generated dashboard template za {device['vendor']} {device['device_type']}"),
            data.get("vendor", device['vendor'] or ""),
            data.get("device_type", device['device_type'] or ""),
            True, user_id)
        template_id = row["id"]
        # Shrani dashboard layout
        await conn.execute("""
            INSERT INTO template_dashboard (template_id, layout)
            VALUES ($1, $2)
            ON CONFLICT (template_id) DO UPDATE SET layout=$2
        """, template_id, dash["layout"])
        # Kopiraj tier=1 OID-e iz device_oids v template_oids
        oids = await conn.fetch("""
            SELECT oid_template_id FROM device_oids
            WHERE device_id=$1 AND tier=1 AND enabled=true
            AND oid_template_id IS NOT NULL
        """, device_id)
        oid_count = 0
        for o in oids:
            try:
                await conn.execute("""
                    INSERT INTO template_oids (template_id, oid_template_id, graph_type, display_order)
                    VALUES ($1, $2, 'line', 0)
                    ON CONFLICT DO NOTHING
                """, template_id, o["oid_template_id"])
                oid_count += 1
            except: pass
    return {"id": template_id, "name": name, "status": "saved", "oids": oid_count}

@app.get("/api/templates/{template_id}/export")
async def export_template(template_id: int):
    """Izvozi template kot JSON za deljenje med uporabniki."""
    async with pool.acquire() as conn:
        tpl = await conn.fetchrow(
            "SELECT * FROM monitoring_templates WHERE id=$1", template_id)
        if not tpl:
            return {"error": "Template ne obstaja"}
        dash = await conn.fetchrow(
            "SELECT layout FROM template_dashboard WHERE template_id=$1", template_id)
        oids = await conn.fetch("""
            SELECT ot.oid, ot.name, ot.unit, ot.vendor,
                   to_.graph_type as tpl_graph_type, to_.display_order
            FROM template_oids to_
            JOIN oid_templates ot ON ot.id = to_.oid_template_id
            WHERE to_.template_id=$1
            ORDER BY to_.display_order
        """, template_id)
        return {
            "export_version": "1.0",
            "template": {
                "name": tpl["name"],
                "description": tpl["description"],
                "vendor": tpl["vendor"],
                "device_type": tpl["device_type"],
            },
            "dashboard_layout": dash["layout"] if dash else [],
            "oids": [dict(o) for o in oids]
        }

@app.post("/api/templates/import")
async def import_template(data: dict):
    """Uvozi template iz JSON."""
    async with pool.acquire() as conn:
        tpl = data.get("template", {})
        row = await conn.fetchrow("""
            INSERT INTO monitoring_templates
                (name, description, vendor, device_type, is_public)
            VALUES ($1,$2,$3,$4,true)
            RETURNING id
        """, tpl.get("name","Imported Template"),
            tpl.get("description",""),
            tpl.get("vendor",""),
            tpl.get("device_type",""))
        template_id = row["id"]
        # Uvozi dashboard layout
        layout = data.get("dashboard_layout", [])
        if layout:
            await conn.execute("""
                INSERT INTO template_dashboard (template_id, layout)
                VALUES ($1, $2)
            """, template_id, json.dumps(layout))
        # Uvozi OID-e
        oid_count = 0
        for o in data.get("oids", []):
            ot = await conn.fetchrow(
                "SELECT id FROM oid_templates WHERE oid=$1", o.get("oid"))
            if ot:
                try:
                    await conn.execute("""
                        INSERT INTO template_oids (template_id, oid_template_id, graph_type, display_order)
                        VALUES ($1,$2,$3,$4) ON CONFLICT DO NOTHING
                    """, template_id, ot["id"],
                        o.get("tpl_graph_type","line"), o.get("display_order",0))
                    oid_count += 1
                except: pass
    return {"id": template_id, "name": tpl.get("name"), "status": "imported", "oids": oid_count}

@app.post("/api/templates/from-dashboard/{device_id}")
async def save_dashboard_as_template(device_id: int, data: dict, user=Depends(get_current_user)):
    """Shrani trenutni dashboard naprave kot nov template."""
    async with pool.acquire() as conn:
        # Pridobi info o napravi
        device = await conn.fetchrow(
            "SELECT name, vendor, device_type FROM devices WHERE id=$1", device_id)
        if not device:
            return {"error": "Naprava ne obstaja"}
        # Pridobi dashboard layout
        dash = await conn.fetchrow(
            "SELECT layout FROM device_dashboard WHERE device_id=$1", device_id)
        if not dash:
            return {"error": "Naprava nima dashboarda"}
        # Ustvari template
        u = await conn.fetchrow("SELECT id FROM users WHERE username=$1", user["username"])
        user_id = u["id"] if u else None
        name = data.get("name") or f"{device['name']} - {device['device_type']} template"
        row = await conn.fetchrow("""
            INSERT INTO monitoring_templates
                (name, description, vendor, device_type, is_public, created_by)
            VALUES ($1,$2,$3,$4,$5,$6)
            RETURNING id
        """, name,
            data.get("description", f"AI generated dashboard template za {device['vendor']} {device['device_type']}"),
            data.get("vendor", device['vendor'] or ""),
            data.get("device_type", device['device_type'] or ""),
            True, user_id)
        template_id = row["id"]
        # Shrani dashboard layout
        await conn.execute("""
            INSERT INTO template_dashboard (template_id, layout)
            VALUES ($1, $2)
            ON CONFLICT (template_id) DO UPDATE SET layout=$2
        """, template_id, dash["layout"])
    return {"id": template_id, "name": name, "status": "saved"}

@app.get("/api/templates/{template_id}")
async def get_template(template_id: int):
    async with pool.acquire() as conn:
        t = await conn.fetchrow(
            "SELECT * FROM monitoring_templates WHERE id=$1", template_id)
        if not t:
            raise HTTPException(404, "Template ne obstaja")
        oids = await conn.fetch("""
            SELECT to2.*, ot.name, ot.oid, ot.unit, ot.description, ot.vendor
            FROM template_oids to2
            JOIN oid_templates ot ON ot.id = to2.oid_template_id
            WHERE to2.template_id=$1
            ORDER BY to2.display_order
        """, template_id)
        dashboard = await conn.fetchrow(
            "SELECT layout FROM template_dashboard WHERE template_id=$1", template_id)
    return {
        **dict(t),
        "oids": [dict(o) for o in oids],
        "dashboard": dashboard["layout"] if dashboard else []
    }

@app.post("/api/templates")
async def create_template(data: dict, user=Depends(get_current_user)):
    async with pool.acquire() as conn:
        # Find user id by username
        user_id = None
        row = await conn.fetchrow("""
            INSERT INTO monitoring_templates 
                (name, description, vendor, device_type, is_public, created_by)
            VALUES ($1,$2,$3,$4,$5,$6)
            RETURNING id
        """, data["name"], data.get("description",""),
            data.get("vendor",""), data.get("device_type",""),
            data.get("is_public", True), user_id)
    return {"id": row["id"]}

@app.put("/api/templates/{template_id}")
async def update_template(template_id: int, data: dict, user=Depends(get_current_user)):
    async with pool.acquire() as conn:
        await conn.execute("""
            UPDATE monitoring_templates 
            SET name=$1, description=$2, vendor=$3, device_type=$4, 
                is_public=$5, updated_at=NOW()
            WHERE id=$6
        """, data["name"], data.get("description",""),
            data.get("vendor",""), data.get("device_type",""),
            data.get("is_public", True), template_id)
    return {"status": "updated"}

@app.delete("/api/templates/{template_id}")
async def delete_template(template_id: int):
    async with pool.acquire() as conn:
        await conn.execute(
            "DELETE FROM monitoring_templates WHERE id=$1", template_id)
    return {"status": "deleted"}

@app.post("/api/templates/{template_id}/apply/{device_id}")
async def apply_template(template_id: int, device_id: int,
                         apply_dashboard: bool = True,
                         apply_oids: bool = True,
                         user=Depends(get_current_user)):
    """Apliciraj template na napravo — prenesi OID-e in/ali dashboard layout."""
    if user['role'] != 'admin':
        raise HTTPException(403, "Admin only")

    async with pool.acquire() as conn:
        # Verify that template and device exist
        tpl = await conn.fetchrow(
            "SELECT id, name FROM monitoring_templates WHERE id=$1", template_id)
        if not tpl:
            raise HTTPException(404, "Template ne obstaja")
        dev = await conn.fetchrow(
            "SELECT id, name FROM devices WHERE id=$1", device_id)
        if not dev:
            raise HTTPException(404, "Device not found")

        # Record relation
        await conn.execute("""
            INSERT INTO device_templates (device_id, template_id)
            VALUES ($1,$2) ON CONFLICT DO NOTHING
        """, device_id, template_id)

        added = 0
        if apply_oids:
            oids = await conn.fetch(
                "SELECT oid_template_id FROM template_oids WHERE template_id=$1",
                template_id)
            for o in oids:
                try:
                    await conn.execute("""
                        INSERT INTO device_oids (device_id, oid_template_id, enabled, tier)
                        VALUES ($1,$2,true,1)
                        ON CONFLICT (device_id, oid_template_id) DO NOTHING
                    """, device_id, o["oid_template_id"])
                    added += 1
                except:
                    pass

        layout_applied = False
        layout_source  = None
        if apply_dashboard:
            dash = await conn.fetchrow(
                "SELECT layout FROM template_dashboard WHERE template_id=$1", template_id)
            if dash and dash["layout"]:
                await conn.execute("""
                    INSERT INTO device_dashboard (device_id, layout)
                    VALUES ($1, $2)
                    ON CONFLICT (device_id) DO UPDATE SET layout=$2
                """, device_id, dash["layout"])
                layout_applied = True
                layout_source  = "template"

        # No layout in template → AI generates dashboard
        if apply_dashboard and not layout_applied:
            try:
                import httpx
                ai_url = f"http://172.20.0.7:8100/api/ai/build-dashboard/{device_id}"
                async with httpx.AsyncClient(timeout=90) as client:
                    ai_resp = await client.post(ai_url)
                    ai_data = ai_resp.json()
                if ai_data.get("layout"):
                    import json as _json
                    layout_json = _json.dumps(ai_data["layout"])
                    await conn.execute("""
                        INSERT INTO device_dashboard (device_id, layout)
                        VALUES ($1, $2::jsonb)
                        ON CONFLICT (device_id) DO UPDATE SET layout=$2::jsonb
                    """, device_id, layout_json)
                    layout_applied = True
                    layout_source  = "ai"
            except Exception as e:
                layout_source = f"ai_error:{str(e)[:60]}"

    return {
        "status":         "applied",
        "template_name":  tpl["name"],
        "device_name":    dev["name"],
        "oids_added":     added,
        "layout_applied": layout_applied,
        "layout_source":  layout_source,
    }

@app.get("/api/templates/suggest/{device_id}")
async def suggest_templates(device_id: int):
    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT vendor, device_type FROM devices WHERE id=$1", device_id)
        if not device:
            raise HTTPException(404)
        rows = await conn.fetch("""
            SELECT t.*, count(to2.id) as oid_count
            FROM monitoring_templates t
            LEFT JOIN template_oids to2 ON to2.template_id = t.id
            WHERE (lower(t.vendor) = lower($1) OR lower(t.device_type) = lower($2)
                   OR t.vendor IS NULL OR t.vendor = '')
            GROUP BY t.id
            ORDER BY 
                CASE WHEN lower(t.vendor) = lower($1) THEN 0 ELSE 1 END,
                t.name
        """, device["vendor"] or "", device["device_type"] or "")
    return [dict(r) for r in rows]

@app.delete("/api/templates/{template_id}/apply/{device_id}")
async def remove_template(template_id: int, device_id: int, user=Depends(get_current_user)):
    async with pool.acquire() as conn:
        await conn.execute(
            "DELETE FROM device_templates WHERE device_id=$1 AND template_id=$2",
            device_id, template_id)
    return {"status": "removed"}


# ── TEMPLATE DISCOVERY WIZARD ─────────────────────────────────────────────────
@app.post("/api/templates/wizard/scan")
async def wizard_scan(body: dict):
    """SNMP Walk na poljubni IP za Template Wizard."""
    import subprocess, re
    ip = body.get("ip", "").strip()
    community = body.get("community", "public").strip()
    version = body.get("version", "2c").strip()
    if not ip:
        raise HTTPException(400, "IP je obvezen")
    
    try:
        r = subprocess.run(
            ["snmpwalk", f"-v{version}", "-c", community, "-t", "5", "-r", "1", ip],
            capture_output=True, text=True, timeout=60
        )
        if r.returncode != 0 and not r.stdout:
            return {"error": f"SNMP ni dosegljiv: {r.stderr[:100]}", "oids": []}
        
        oids = []
        for line in r.stdout.splitlines():
            m = re.match(r'^(.+?)\s*=\s*(.+?):\s*(.*)$', line)
            if not m:
                continue
            oid_name, oid_type, value = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
            # Get numeric OID
            r2 = subprocess.run(
                ["snmptranslate", "-On", oid_name],
                capture_output=True, text=True, timeout=2
            )
            numeric = r2.stdout.strip() if r2.returncode == 0 else oid_name
            # Skip hex/string table OIDs with long values
            if len(value) > 200:
                continue
            oids.append({
                "oid": numeric.lstrip("."),
                "name": oid_name,
                "type": oid_type,
                "value": value[:100]
            })
        return {"oids": oids, "count": len(oids)}
    except subprocess.TimeoutExpired:
        return {"error": "Timeout — device not responding", "oids": []}
    except Exception as e:
        return {"error": str(e), "oids": []}


# ── OID TEMPLATE CREATE (za Wizard) ──────────────────────────────────────────
@app.post("/api/oid/template")
async def create_oid_template(data: dict, user=Depends(get_current_user)):
    async with pool.acquire() as conn:
        # Check if OID already exists
        existing = await conn.fetchrow(
            "SELECT id FROM oid_templates WHERE oid=$1", data["oid"])
        if existing:
            return {"id": existing["id"]}
        row = await conn.fetchrow("""
            INSERT INTO oid_templates (name, oid, unit, vendor, description)
            VALUES ($1,$2,$3,$4,$5) RETURNING id
        """, data["name"], data["oid"],
            data.get("unit",""), data.get("vendor",""),
            data.get("description",""))
    return {"id": row["id"]}

@app.post("/api/templates/{template_id}/oids")
async def add_template_oid(template_id: int, data: dict, user=Depends(get_current_user)):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO template_oids (template_id, oid_template_id, graph_type, display_order)
            VALUES ($1,$2,$3,$4) ON CONFLICT DO NOTHING
        """, template_id, data["oid_template_id"],
            data.get("graph_type","line"), data.get("display_order", 0))
    return {"status": "ok"}

@app.get("/api/devices/{device_id}/ai-ready")
async def check_ai_ready(device_id: int):
    """Preveri ali ima naprava dovolj podatkov za AI dashboard."""
    async with pool.acquire() as conn:
        # Count tier=1 metrics without dot (scalar metrics)
        tier1_metrics = await conn.fetchval("""
            SELECT COUNT(DISTINCT metric_name)
            FROM snmp_metrics
            WHERE device_id=$1
            AND tier=1
            AND time > NOW() - INTERVAL '10 minutes'
            AND (
                metric_name NOT LIKE '%.%'
                OR metric_name LIKE 'if_%_bps'
                OR metric_name LIKE 'if_in_hc.%_bps'
                OR metric_name LIKE 'if_out_hc.%_bps'
                OR metric_name LIKE 'if_status.%'
            )
        """, device_id)

        # Last poll time
        last_poll = await conn.fetchval("""
            SELECT MAX(time) FROM snmp_metrics
            WHERE device_id=$1 AND tier=1
        """, device_id)

    ready = (tier1_metrics or 0) >= 5
    wait_minutes = 0 if ready else 2

    return {
        "ready": ready,
        "tier1_metrics": tier1_metrics or 0,
        "last_poll": last_poll.isoformat() if last_poll else None,
        "wait_minutes": wait_minutes
    }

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
Net-SNMPMon — SNMP Poller v4
- Tier 1: active monitoring (long-term storage)
- Tier 2: OID catalog (last 24h, auto-cleanup)
- Smart whitelist for suggesting active OIDs
"""

import asyncio
import os
import logging
import time as _time
from datetime import datetime, timezone

import asyncpg
from pysnmp.hlapi.v3arch.asyncio import (
    SnmpEngine, CommunityData, UdpTransportTarget,
    ContextData, ObjectType, ObjectIdentity,
    get_cmd, next_cmd
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [POLLER] %(levelname)s %(message)s"
)
log = logging.getLogger(__name__)

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "172.20.0.2"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "user":     os.getenv("DB_USER", "netadmin"),
    "password": os.getenv("DB_PASSWORD", "changeme123"),
    "database": os.getenv("DB_NAME", "netsnmpmon"),
}

POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "60"))
TIER2_RETENTION_HOURS = int(os.getenv("TIER2_RETENTION_HOURS", "24"))

_counter_cache: dict = {}

DEFAULT_OIDS_V2 = [
    {"name": "sys_uptime",  "oid": "1.3.6.1.2.1.1.3.0",           "is_table": False, "multiplier": 1.0},
    {"name": "sys_name",    "oid": "1.3.6.1.2.1.1.5.0",           "is_table": False, "multiplier": 1.0},
    {"name": "sys_descr",   "oid": "1.3.6.1.2.1.1.1.0",           "is_table": False, "multiplier": 1.0},
    {"name": "sys_location","oid": "1.3.6.1.2.1.1.6.0",           "is_table": False, "multiplier": 1.0},
    {"name": "cpu_extreme", "oid": "1.3.6.1.4.1.1916.1.32.1.2.0", "is_table": False, "multiplier": 1.0},
    {"name": "if_in_hc",   "oid": "1.3.6.1.2.1.31.1.1.1.6",      "is_table": True,  "multiplier": 1.0},
    {"name": "if_out_hc",  "oid": "1.3.6.1.2.1.31.1.1.1.10",     "is_table": True,  "multiplier": 1.0},
    {"name": "if_status",  "oid": "1.3.6.1.2.1.2.2.1.8",         "is_table": True,  "multiplier": 1.0},
    {"name": "if_descr",   "oid": "1.3.6.1.2.1.2.2.1.2",         "is_table": True,  "multiplier": 1.0},
]

DEFAULT_OIDS_V1 = [
    {"name": "sys_uptime",    "oid": "1.3.6.1.2.1.1.3.0",       "is_table": False, "multiplier": 1.0},
    {"name": "if_in_octets",  "oid": "1.3.6.1.2.1.2.2.1.10",   "is_table": True,  "multiplier": 1.0},
    {"name": "if_out_octets", "oid": "1.3.6.1.2.1.2.2.1.16",   "is_table": True,  "multiplier": 1.0},
    {"name": "if_status",     "oid": "1.3.6.1.2.1.2.2.1.8",    "is_table": True,  "multiplier": 1.0},
    {"name": "if_descr",      "oid": "1.3.6.1.2.1.2.2.1.2",    "is_table": True,  "multiplier": 1.0},
]

COUNTER_METRICS = {"if_in_hc", "if_out_hc", "if_in_octets", "if_out_octets", "IF In Octets", "IF Out Octets", "rx_bytes", "tx_bytes", "rx_byte", "tx_byte", "bss_tx", "bss_rx"}

# Last tier2 cleanup timestamp
_last_tier2_cleanup = 0


def is_snmp_error(err, err_st) -> bool:
    if err:
        return True
    if err_st and int(err_st) != 0:
        return True
    return False


async def snmp_get_scalar(engine, ip, community, oid, version="2c"):
    try:
        transport = await UdpTransportTarget.create((ip, 161), timeout=3, retries=1)
        err, err_st, _, vbs = await get_cmd(
            engine, CommunityData(community, mpModel=0 if version=="1" else 1),
            transport, ContextData(), ObjectType(ObjectIdentity(oid))
        )
        if is_snmp_error(err, err_st):
            return None, None
        for o, val in vbs:
            v = str(val)
            if "No Such" in v or "noSuchInstance" in v:
                return None, None
            try:
                return float(val), str(o)
            except (TypeError, ValueError):
                return str(val), str(o)
    except Exception as e:
        log.debug(f"GET {ip} {oid}: {e}")
        return None, None


async def snmp_walk_table(engine, ip, community, base_oid, version="2c"):
    results = []
    current_oid = base_oid
    max_rows = 512
    try:
        for _ in range(max_rows):
            transport = await UdpTransportTarget.create((ip, 161), timeout=3, retries=0)
            err, err_st, _, vbs = await next_cmd(
                engine, CommunityData(community, mpModel=0 if version=="1" else 1),
                transport, ContextData(), ObjectType(ObjectIdentity(current_oid))
            )
            if err:
                break
            stop = False
            for o, val in vbs:
                oid_str = str(o)
                if not oid_str.startswith(base_oid):
                    stop = True
                    break
                v = str(val)
                if "No Such" in v or "End of MIB" in v:
                    stop = True
                    break
                suffix = oid_str[len(base_oid)+1:]
                try:
                    if suffix.isdigit() and int(suffix) > 999999:
                        current_oid = oid_str
                        continue
                except Exception:
                    pass
                try:
                    results.append((oid_str, suffix, float(val)))
                except (TypeError, ValueError):
                    results.append((oid_str, suffix, str(val)))
                current_oid = oid_str
            if stop:
                break
    except Exception as e:
        log.debug(f"WALK {ip} {base_oid}: {e}")
    return results


async def get_device_oids(pool: asyncpg.Pool, device_id: int) -> list:
    """Return OIDs separated by tier."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT
                COALESCE(t.name, d.custom_name)    as name,
                COALESCE(t.oid,  d.custom_oid)     as oid,
                COALESCE(t.unit, d.custom_unit)    as unit,
                COALESCE(t.is_table, FALSE)        as is_table,
                COALESCE(t.multiplier, 1.0)        as multiplier,
                COALESCE(d.tier, 1)                as tier
            FROM device_oids d
            LEFT JOIN oid_templates t ON t.id = d.oid_template_id
            WHERE d.device_id = $1 AND d.enabled = TRUE
        """, device_id)
    return [dict(r) for r in rows] if rows else []


async def cleanup_tier2_metrics(pool: asyncpg.Pool):
    """Delete tier2 metrics older than TIER2_RETENTION_HOURS — in batches."""
    global _last_tier2_cleanup
    now = _time.monotonic()
    # Cleanup vsako uro
    if now - _last_tier2_cleanup < 3600:
        return
    _last_tier2_cleanup = now
    try:
        total_deleted = 0
        async with pool.acquire() as conn:
            # Delete in batches of 10000 rows to avoid statement_timeout
            while True:
                deleted = await conn.fetchval(
                    f"""WITH d AS (
                        DELETE FROM snmp_metrics
                        WHERE ctid IN (
                            SELECT ctid FROM snmp_metrics
                            WHERE tier = 2
                            AND time < NOW() - interval '{TIER2_RETENTION_HOURS} hours'
                            LIMIT 10000
                        )
                        RETURNING 1
                    ) SELECT count(*) FROM d"""
                )
                if not deleted or deleted == 0:
                    break
                total_deleted += deleted
                await asyncio.sleep(0.1)  # short pause between batches
        if total_deleted > 0:
            log.info(f"Tier2 cleanup: {total_deleted} old metrics deleted")
    except Exception as e:
        log.warning(f"Tier2 cleanup error: {e}")


def compute_delta(cache_key, now, new_val):
    global _counter_cache
    if cache_key in _counter_cache:
        prev_time, prev_val = _counter_cache[cache_key]
        elapsed = (now - prev_time).total_seconds()
        if elapsed > 0 and new_val >= prev_val:
            delta = (new_val - prev_val) / elapsed
            _counter_cache[cache_key] = (now, new_val)
            return delta * 8
        elif new_val < prev_val:
            _counter_cache[cache_key] = (now, new_val)
            return None
    _counter_cache[cache_key] = (now, new_val)
    return None


# Interface name cache — refresh once every 5 minutes
_ifname_cache = {}  # device_id -> last_update timestamp

async def update_interface_names(pool, engine, ip, community, version, device_id):
    """Fetch ifDescr and save to interface_names table."""
    import time
    last = _ifname_cache.get(device_id, 0)
    if time.monotonic() - last < 300:  # 5 minute cache
        return
    _ifname_cache[device_id] = time.monotonic()
    try:
        IFDESCR_OID = "1.3.6.1.2.1.2.2.1.2"
        rows = await snmp_walk_table(engine, ip, community, IFDESCR_OID, version)
        if not rows:
            return
        async with pool.acquire() as conn:
            for full_oid, suffix, val in rows:
                if not val or not suffix:
                    continue
                try:
                    idx = int(suffix)
                    name = str(val).strip()
                    await conn.execute("""
                        INSERT INTO interface_names (device_id, if_index, if_name)
                        VALUES ($1, $2, $3)
                        ON CONFLICT (device_id, if_index) DO UPDATE SET if_name=$3
                    """, device_id, idx, name)
                except Exception:
                    pass
        log.debug(f"Interface names updated for device {device_id}: {len(rows)} interfaces")
    except Exception as e:
        log.warning(f"update_interface_names error for {ip}: {e}")

async def poll_device(pool: asyncpg.Pool, device: dict, engine: SnmpEngine):
    ip        = str(device["ip_address"]).replace("/32", "")
    community = device["snmp_community"] or "public"
    version   = device["snmp_version"] or "2c"
    device_id = device["id"]
    now       = datetime.now(timezone.utc)

    all_oids = await get_device_oids(pool, device_id)
    default_oids = DEFAULT_OIDS_V1 if version == "1" else DEFAULT_OIDS_V2

    # Tier 1: default + tier1 custom OID-i
    default_oid_strs = {o["oid"] for o in default_oids}
    tier1_custom = [o for o in all_oids if o["tier"] == 1 and o["oid"] not in default_oid_strs]
    tier2_oids   = [o for o in all_oids if o["tier"] == 2]

    # Aktivni OID-i za polling
    active_oids = default_oids + tier1_custom

    tier1_rows = []
    tier2_rows = []
    current_metrics = {}  # Za threshold check

    async def process_oid(oid_def, tier):
        oid_str    = oid_def["oid"]
        metric     = oid_def["name"]
        is_table   = oid_def.get("is_table", False)
        multiplier = float(oid_def.get("multiplier") or 1.0)
        # Guard: skip if name or oid is None
        if not metric or not oid_str:
            log.debug(f"process_oid: skipped OID with None name/oid: {oid_def}")
            return
        is_counter = any(c in metric for c in COUNTER_METRICS)
        rows = tier1_rows if tier == 1 else tier2_rows

        if is_table:
            table_rows = await snmp_walk_table(engine, ip, community, oid_str, version)
            for full_oid, suffix, val in table_rows:
                if val is None:
                    continue
                metric_name = f"{metric}.{suffix}"
                try:
                    numeric_val = float(val) * multiplier
                    if is_counter:
                        cache_key = f"{device_id}:{metric_name}"
                        delta = compute_delta(cache_key, now, numeric_val)
                        if delta is not None:
                            rows.append((now, device_id, f"{metric_name}_bps", delta, None, full_oid, tier))
                            current_metrics[f"{metric_name}_bps"] = delta
                    rows.append((now, device_id, metric_name, numeric_val, None, full_oid, tier))
                    current_metrics[metric_name] = numeric_val
                except (ValueError, TypeError):
                    pass
        else:
            val, full_oid = await snmp_get_scalar(engine, ip, community, oid_str, version)
            if val is None:
                return
            try:
                numeric_val = float(val) * multiplier
                if is_counter:
                    cache_key = f"{device_id}:{metric}"
                    delta = compute_delta(cache_key, now, numeric_val)
                    if delta is not None:
                        rows.append((now, device_id, f"{metric}_bps", delta, None, oid_str, tier))
                        current_metrics[f"{metric}_bps"] = delta
                rows.append((now, device_id, metric, numeric_val, None, oid_str, tier))
                current_metrics[metric] = numeric_val
            except (ValueError, TypeError):
                pass

    # Posodobi interface imena (cache 5min)
    await update_interface_names(pool, engine, ip, community, version, device_id)

    # Poll tier 1 OID-i
    for oid_def in active_oids:
        await process_oid(oid_def, 1)

    # Poll tier 2 OID-i (katalog)
    for oid_def in tier2_oids:
        await process_oid(oid_def, 2)

    # Shrani v DB
    all_rows = tier1_rows + tier2_rows
    if all_rows:
        async with pool.acquire() as conn:
            await conn.executemany(
                """INSERT INTO snmp_metrics
                   (time, device_id, metric_name, metric_value, interface_idx, raw_oid, tier)
                   VALUES ($1,$2,$3,$4,$5,$6,$7)""",
                all_rows
            )
        log.info(f"  {device['name']} ({ip}): {len(tier1_rows)} T1 + {len(tier2_rows)} T2 metrics")
    else:
        log.warning(f"  {device['name']} ({ip}): no values")

    # Threshold check samo za tier1
    if current_metrics:
        await check_thresholds(pool, device_id, device["name"], current_metrics)


# -- PING MONITOR ------------------------------------------------
_ping_fail_count = {}

async def ping_host(ip: str, count: int = 4) -> dict:
    try:
        proc = await asyncio.create_subprocess_exec(
            'ping', '-c', str(count), '-W', '2', '-q', ip,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
        output = stdout.decode()
        import re
        loss_match = re.search(r'(\d+)% packet loss', output)
        loss = int(loss_match.group(1)) if loss_match else 100
        rtt_match = re.search(r'(\d+\.\d+)/(\d+\.\d+)/(\d+\.\d+)/(\d+\.\d+)', output)
        if rtt_match and loss < 100:
            return {
                'reachable': True, 'loss_pct': loss,
                'rtt_min': float(rtt_match.group(1)),
                'rtt_avg': float(rtt_match.group(2)),
                'rtt_max': float(rtt_match.group(3)),
            }
        return {'reachable': False, 'loss_pct': 100, 'rtt_min': 0, 'rtt_avg': 0, 'rtt_max': 0}
    except Exception as e:
        log.warning(f"Ping error {ip}: {e}")
        return {'reachable': False, 'loss_pct': 100, 'rtt_min': 0, 'rtt_avg': 0, 'rtt_max': 0}


async def poll_ping_device(pool, device: dict):
    global _ping_fail_count
    device_id = device['id']
    ip = str(device['ip_address']).replace('/32', '')
    name = device['name']
    now = datetime.now(timezone.utc)

    result = await ping_host(ip, count=4)
    if not result['reachable']:
        for retry in range(2):
            await asyncio.sleep(5)
            result = await ping_host(ip, count=4)
            if result['reachable']:
                break

    if not result['reachable']:
        _ping_fail_count[device_id] = _ping_fail_count.get(device_id, 0) + 1
        log.warning(f"  {name} ({ip}): PING FAIL #{_ping_fail_count[device_id]}")
    else:
        _ping_fail_count[device_id] = 0

    rows = [
        (now, device_id, 'ping_rtt_avg',   result['rtt_avg'],                    None, None, 1),
        (now, device_id, 'ping_rtt_min',   result['rtt_min'],                    None, None, 1),
        (now, device_id, 'ping_rtt_max',   result['rtt_max'],                    None, None, 1),
        (now, device_id, 'ping_loss_pct',  result['loss_pct'],                   None, None, 1),
        (now, device_id, 'ping_reachable', 1.0 if result['reachable'] else 0.0,  None, None, 1),
    ]
    async with pool.acquire() as conn:
        await conn.executemany(
            """INSERT INTO snmp_metrics
               (time, device_id, metric_name, metric_value, interface_idx, raw_oid, tier)
               VALUES ($1,$2,$3,$4,$5,$6,$7)""",
            rows
        )
        await conn.execute("UPDATE devices SET reachable=$1 WHERE id=$2", result['reachable'], device_id)
        if _ping_fail_count.get(device_id, 0) == 3:
            log.error(f"  {name} ({ip}): 3x PING FAIL -> ALARM!")
            await conn.execute("""
                INSERT INTO alerts (device_id, alert_type, severity, message, triggered_at)
                VALUES ($1, 'ping_fail', 'critical', $2, $3)
            """, device_id, f"{name} ({ip}) not responding to ping - 3 consecutive failures", now)
            await send_notification(device_id, name, 'ping_fail', 'critical',
                f"{name} ({ip}) not responding to ping - 3 consecutive failures", False)
        elif result['reachable'] and _ping_fail_count.get(device_id, 0) == 0:
            updated = await conn.execute("""
                UPDATE alerts SET resolved_at=$1
                WHERE device_id=$2 AND alert_type='ping_fail' AND resolved_at IS NULL
            """, now, device_id)
            if updated != "UPDATE 0":
                await send_notification(device_id, name, 'ping_fail', 'critical',
                    f"{name} ({ip}) is reachable again", True)

    log.info(f"  {name} ({ip}): ping {'OK' if result['reachable'] else 'FAIL'} RTT={result['rtt_avg']:.1f}ms")


# -- HTTP MONITOR ------------------------------------------------
_http_fail_count = {}
_http_last_check = {}
_http_semaphore  = None

async def poll_http_device(pool, device: dict):
    import aiohttp, random
    global _http_fail_count, _http_last_check, _http_semaphore

    device_id      = device['id']
    check_interval = device.get('check_interval') or 60
    last = _http_last_check.get(device_id, 0)
    if _time.monotonic() - last < check_interval:
        return
    await asyncio.sleep(random.uniform(0, 3))

    url  = device.get('url') or f"http://{device['ip_address']}"
    name = device['name']
    now  = datetime.now(timezone.utc)
    reachable = False
    status_code = 0
    response_ms = 0.0

    async with _http_semaphore:
        try:
            import time as _t
            t0 = _t.monotonic()
            timeout = aiohttp.ClientTimeout(total=10)
            headers = {'User-Agent': 'Mozilla/5.0 (compatible; NetMon/1.0)'}
            async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
                async with session.get(url, allow_redirects=True, ssl=False) as resp:
                    response_ms = (_t.monotonic() - t0) * 1000
                    status_code = resp.status
                    reachable = (status_code == 200)
        except Exception as e:
            log.warning(f"  {name} ({url}): HTTP error: {e}")

    if not reachable:
        _http_fail_count[device_id] = _http_fail_count.get(device_id, 0) + 1
    else:
        _http_fail_count[device_id] = 0

    rows = [
        (now, device_id, 'http_reachable',   1.0 if reachable else 0.0, None, None, 1),
        (now, device_id, 'http_status_code', float(status_code),         None, None, 1),
        (now, device_id, 'http_response_ms', response_ms,                None, None, 1),
    ]
    async with pool.acquire() as conn:
        await conn.executemany(
            """INSERT INTO snmp_metrics
               (time, device_id, metric_name, metric_value, interface_idx, raw_oid, tier)
               VALUES ($1,$2,$3,$4,$5,$6,$7)""",
            rows
        )
        await conn.execute("UPDATE devices SET reachable=$1 WHERE id=$2", reachable, device_id)
        if _http_fail_count.get(device_id, 0) == 3:
            log.error(f"  {name} ({url}): 3x HTTP FAIL -> ALARM!")
            await conn.execute("""
                INSERT INTO alerts (device_id, alert_type, severity, message, triggered_at)
                VALUES ($1, 'http_fail', 'critical', $2, $3) ON CONFLICT DO NOTHING
            """, device_id, f"{name} ({url}) HTTP not OK", now)
            await send_notification(device_id, name, 'http_fail', 'critical',
                f"{name} ({url}) HTTP not responding - 3 consecutive failures", False)
        elif reachable and _http_fail_count.get(device_id, 0) == 0:
            updated = await conn.execute("""
                UPDATE alerts SET resolved_at=$1
                WHERE device_id=$2 AND alert_type='http_fail' AND resolved_at IS NULL
            """, now, device_id)
            if updated != "UPDATE 0":
                await send_notification(device_id, name, 'http_fail', 'critical',
                    f"{name} ({url}) is reachable again (HTTP 200)", True)

    _http_last_check[device_id] = _time.monotonic()
    log.info(f"  {name} ({url}): HTTP {'OK' if reachable else 'FAIL'} {status_code} {response_ms:.0f}ms")


# -- THRESHOLD CHECKER -----------------------------------------------
_threshold_state = {}
_thresholds_cache = []
_thresholds_last_load = 0

async def load_thresholds(pool):
    global _thresholds_cache, _thresholds_last_load
    if _time.monotonic() - _thresholds_last_load < 300:
        return
    try:
        import aiohttp
        async with aiohttp.ClientSession() as s:
            async with s.get("http://172.20.0.5:8000/api/thresholds/all",
                             timeout=aiohttp.ClientTimeout(total=5)) as r:
                _thresholds_cache = await r.json()
                _thresholds_last_load = _time.monotonic()
                log.info(f"Thresholds loaded: {len(_thresholds_cache)}")
    except Exception as e:
        log.warning(f"Thresholds load error: {e}")


async def check_thresholds(pool, device_id, device_name, metrics):
    device_thresholds = [t for t in _thresholds_cache if t["device_id"] == device_id]
    if not device_thresholds:
        return
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        for t in device_thresholds:
            metric = t["metric_name"]
            val = metrics.get(metric)
            if val is None:
                continue
            key = f"{device_id}:{metric}"
            prev_state = _threshold_state.get(key, "ok")
            new_state = "ok"
            hi = t.get("threshold_hi")
            lo = t.get("threshold_lo")
            severity = t.get("severity", "warning")
            if hi is not None and val > hi:
                new_state = "hi"
            elif lo is not None and val < lo:
                new_state = "lo"
            if new_state != "ok" and prev_state == "ok":
                direction = "too high" if new_state == "hi" else "too low"
                limit = hi if new_state == "hi" else lo
                msg = f"{device_name}: {metric} = {val:.2f} ({direction}, threshold: {limit})"
                log.warning(f"THRESHOLD ALARM: {msg}")
                await conn.execute("""
                    INSERT INTO alerts (device_id, alert_type, severity, message, triggered_at)
                    VALUES ($1, $2, $3, $4, $5)
                """, device_id, f"threshold_{metric}", severity, msg, now)
                await send_notification(device_id, device_name,
                    f"threshold_{metric}", severity, msg, False)
            elif new_state == "ok" and prev_state != "ok":
                msg = f"{device_name}: {metric} = {val:.2f} (value normal)"
                updated = await conn.execute("""
                    UPDATE alerts SET resolved_at=$1
                    WHERE device_id=$2 AND alert_type=$3 AND resolved_at IS NULL
                """, now, device_id, f"threshold_{metric}")
                if updated != "UPDATE 0":
                    await send_notification(device_id, device_name,
                        f"threshold_{metric}", severity, msg, True)
            _threshold_state[key] = new_state


NOTIFY_URL = os.getenv("NOTIFY_URL", "http://172.20.0.8:8200/notify")

async def send_notification(device_id, device_name, alert_type, severity, message, resolved):
    import aiohttp
    try:
        async with aiohttp.ClientSession() as session:
            await session.post(NOTIFY_URL, json={
                "device_id": device_id, "device_name": device_name,
                "alert_type": alert_type, "severity": severity,
                "message": message, "resolved": resolved
            }, timeout=aiohttp.ClientTimeout(total=5))
    except Exception as e:
        log.warning(f"Notification could not be sent: {e}")


async def create_pool_with_retry():
    for attempt in range(10):
        try:
            p = await asyncpg.create_pool(**DB_CONFIG, min_size=2, max_size=10)
            log.info("DB connection successful!")
            return p
        except Exception as e:
            log.warning(f"DB ({attempt+1}/10): {e}")
            await asyncio.sleep(3)
    raise RuntimeError("DB is not reachable!")


async def main():
    global _http_semaphore
    _http_semaphore = asyncio.Semaphore(5)
    log.info(f"SNMP Poller v4 starting... interval={POLL_INTERVAL}s tier2_retention={TIER2_RETENTION_HOURS}h")
    pool   = await create_pool_with_retry()
    engine = SnmpEngine()

    while True:
        try:
            # Tier2 cleanup
            await cleanup_tier2_metrics(pool)

            async with pool.acquire() as conn:
                devices = await conn.fetch(
                    "SELECT id, name, ip_address, snmp_community, snmp_version, "
                    "COALESCE(monitor_type, 'snmp') as monitor_type, url, "
                    "COALESCE(check_interval, 60) as check_interval "
                    "FROM devices WHERE enabled=TRUE"
                )
            log.info(f"Polling {len(devices)} devices...")
            snmp_devs = [d for d in devices if dict(d)['monitor_type'] not in ('ping','http')]
            ping_devs = [d for d in devices if dict(d)['monitor_type'] == 'ping']
            http_devs = [d for d in devices if dict(d)['monitor_type'] == 'http']
            tasks  = [poll_device(pool, dict(d), engine) for d in snmp_devs]
            tasks += [poll_ping_device(pool, dict(d)) for d in ping_devs]
            tasks += [poll_http_device(pool, dict(d)) for d in http_devs]
            await load_thresholds(pool)
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for i, r in enumerate(results):
                if isinstance(r, Exception):
                    log.error(f"Task {i} failed: {type(r).__name__}: {r}")
        except Exception as e:
            log.error(f"Polling error: {e}")
        await asyncio.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    asyncio.run(main())

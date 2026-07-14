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
Net-SNMPMon — Syslog Server
RFC 5424 + RFC 3164 parser
"""

import asyncio
import os
import re
import json
import logging
import time
from datetime import datetime, timezone

import asyncpg

# ── Rule Engine ──────────────────────────────────────────────────────────────
RULE_CACHE = []
RULE_CACHE_TIME = 0
RULE_CACHE_TTL  = 60  # seconds
_rule_cooldowns = {}  # rule_id -> monotonic time

async def load_rules(pool):
    global RULE_CACHE, RULE_CACHE_TIME
    if time.monotonic() - RULE_CACHE_TIME < RULE_CACHE_TTL:
        return RULE_CACHE
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT r.*, d.name as device_name
                FROM syslog_rules r
                LEFT JOIN devices d ON d.id = r.device_id
                WHERE r.enabled = TRUE ORDER BY r.id
            """)
        RULE_CACHE = [dict(r) for r in rows]
        RULE_CACHE_TIME = time.monotonic()
    except Exception as e:
        log.error(f"load_rules error: {e}")
    return RULE_CACHE

def rule_matches(rule, parsed, device_id, source_ip=''):
    # Source IP filter
    if rule.get('source_ip'):
        rule_ip = rule['source_ip'].split('/')[0]
        check_ip = (source_ip or '').split('/')[0]
        if rule_ip != check_ip:
            return False
    # Device filter
    if rule['device_id'] and rule['device_id'] != device_id:
        return False
    if rule['severity_max'] is not None:
        sev = parsed.get('severity')
        # If severity is NULL and pattern is set — don't block
        if sev is None and rule.get('match_pattern'):
            pass  # pattern will decide
        elif sev is not None and sev > rule['severity_max']:
            return False
    if rule['facility'] is not None:
        if parsed.get('facility') != rule['facility']:
            return False
    if rule['app_name']:
        app = parsed.get('app_name') or ''
        if rule['app_name'].lower() not in app.lower():
            return False
    if rule['match_pattern']:
        msg = parsed.get('message') or ''
        mt  = rule['match_type'] or 'contains'
        if mt == 'contains':
            if rule['match_pattern'].lower() not in msg.lower():
                return False
        elif mt == 'regex':
            try:
                if not re.search(rule['match_pattern'], msg, re.IGNORECASE):
                    return False
            except re.error:
                return False
        elif mt == 'exact':
            if rule['match_pattern'].lower() != msg.lower():
                return False
    return True

def cooldown_ok(rule_id, cooldown_sec):
    last = _rule_cooldowns.get(rule_id, 0)
    if time.monotonic() - last < (cooldown_sec or 300):
        return False
    _rule_cooldowns[rule_id] = time.monotonic()
    return True

async def process_rules(pool, parsed, device_id, source_ip):
    rules = await load_rules(pool)
    for rule in rules:
        if not rule_matches(rule, parsed, device_id, source_ip):
            continue
        if not cooldown_ok(rule['id'], rule['cooldown_sec']):
            continue
        log.info(f"Rule '{rule['name']}' triggers alert for {source_ip}")
        dev_name = rule.get('device_name') or source_ip
        msg_short = (parsed.get('message') or '')[:200]
        try:
            async with pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO syslog_rule_hits (rule_id, last_hit, hit_count)
                    VALUES ($1, NOW(), 1)
                    ON CONFLICT (rule_id) DO UPDATE
                    SET last_hit=NOW(), hit_count=syslog_rule_hits.hit_count+1
                """, rule['id'])
                if rule['create_alert']:
                    await conn.execute("""
                        INSERT INTO alerts (device_id, alert_type, severity, message)
                        VALUES ($1, $2, $3, $4)
                    """, device_id,
                        rule['alert_type'] or 'syslog',
                        rule['alert_severity'] or 'warning',
                        f"[{rule['name']}] {msg_short}")
        except Exception as e:
            log.error(f"Rule DB error: {e}")
        if rule['notify']:
            try:
                import httpx
                async with httpx.AsyncClient(timeout=5) as client:
                    await client.post("http://notification-service:8200/notify", json={
                        "device_id":   device_id or 0,
                        "device_name": dev_name,
                        "alert_type":  rule['alert_type'] or 'syslog',
                        "severity":    rule['alert_severity'] or 'warning',
                        "message":     f"[{rule['name']}] {msg_short}",
                        "resolved":    False,
                    })
            except Exception as e:
                log.error(f"Notify error: {e}")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [SYSLOG] %(levelname)s %(message)s"
)
log = logging.getLogger(__name__)

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "172.20.0.2"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "user":     os.getenv("DB_USER", "netadmin"),
    "password": os.getenv("DB_PASSWORD", "changeme123"),
    "database": os.getenv("DB_NAME", "netsnmpmon"),
}

RFC5424 = re.compile(r"<(\d+)>1 (\S+) (\S+) (\S+) (\S+) (\S+) (\[.*?\]|-) ?(.*)", re.DOTALL)
RFC3164 = re.compile(r"<(\d+)>(\w{3}\s+\d+\s+\d+:\d+:\d+) (\S+) (.*)", re.DOTALL)


def parse_syslog(raw: str) -> dict:
    parsed = {
        "facility": None, "severity": None, "hostname": None,
        "app_name": None, "proc_id": None, "msg_id": None,
        "message": raw.strip(), "structured_data": {},
    }
    m = RFC5424.match(raw)
    if m:
        pri = int(m.group(1))
        parsed.update({
            "facility": pri >> 3, "severity": pri & 0x7,
            "hostname": m.group(3) if m.group(3) != "-" else None,
            "app_name": m.group(4) if m.group(4) != "-" else None,
            "proc_id":  m.group(5) if m.group(5) != "-" else None,
            "msg_id":   m.group(6) if m.group(6) != "-" else None,
            "message":  m.group(8).strip(),
        })
        return parsed
    m = RFC3164.match(raw)
    if m:
        pri = int(m.group(1))
        parsed.update({
            "facility": pri >> 3, "severity": pri & 0x7,
            "hostname": m.group(3), "message": m.group(4).strip(),
        })
    return parsed


# Messages to discard (firewall spam)
DISCARD_PATTERNS = [
    '[LAN_LOCAL-default',
    '[WAN_LOCAL-default',
    '[LAN_IN-default',
    '[WAN_IN-default',
    'IN=eth0 OUT= MAC=',
    'IN=eth1 OUT= MAC=',
    'IN=eth2 OUT= MAC=',
]

async def store_event(pool, source_ip: str, raw: str, parsed: dict):
    # Filtriraj firewall spam
    msg = parsed.get('message') or ''
    for pattern in DISCARD_PATTERNS:
        if pattern in msg:
            return  # Discard record
    try:
        async with pool.acquire() as conn:
            device_row = await conn.fetchrow(
                "SELECT id FROM devices WHERE ip_address = $1::inet", source_ip
            )
            device_id = device_row["id"] if device_row else None
            await conn.execute(
                """INSERT INTO syslog_events
                   (source_ip, device_id, facility, severity, hostname,
                    app_name, proc_id, msg_id, message, raw_message, structured_data)
                   VALUES ($1::inet,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11::jsonb)""",
                source_ip, device_id,
                parsed["facility"], parsed["severity"], parsed["hostname"],
                parsed["app_name"], parsed["proc_id"], parsed["msg_id"],
                parsed["message"], raw, json.dumps(parsed["structured_data"])
            )
        # Check syslog rules
        await process_rules(pool, parsed, device_id, source_ip)
    except Exception as e:
        log.error(f"DB store error: {e}")


class SyslogUDPProtocol(asyncio.DatagramProtocol):
    def __init__(self, pool):
        self.pool = pool

    def datagram_received(self, data: bytes, addr: tuple):
        raw = data.decode("utf-8", errors="replace")
        asyncio.create_task(store_event(self.pool, addr[0], raw, parse_syslog(raw)))


async def handle_tcp(reader, writer, pool):
    addr = writer.get_extra_info("peername")
    source_ip = addr[0] if addr else "unknown"
    try:
        while True:
            line = await asyncio.wait_for(reader.readline(), timeout=300)
            if not line:
                break
            raw = line.decode("utf-8", errors="replace").strip()
            if raw:
                await store_event(pool, source_ip, raw, parse_syslog(raw))
    except Exception:
        pass
    finally:
        writer.close()


async def create_pool_with_retry():
    for attempt in range(10):
        try:
            p = await asyncpg.create_pool(**DB_CONFIG, min_size=2, max_size=20)
            log.info("DB connection successful!")
            return p
        except Exception as e:
            log.warning(f"DB connection attempt ({attempt+1}/10): {e}")
            await asyncio.sleep(3)
    raise RuntimeError("Cannot establish DB connection!")


async def main():
    log.info("Syslog Server starting...")
    pool = await create_pool_with_retry()

    loop = asyncio.get_event_loop()
    await loop.create_datagram_endpoint(
        lambda: SyslogUDPProtocol(pool), local_addr=("0.0.0.0", 514)
    )
    log.info("UDP :514 OK")

    tcp_server = await asyncio.start_server(
        lambda r, w: handle_tcp(r, w, pool), "0.0.0.0", 1514
    )
    log.info("TCP :1514 OK")

    async with tcp_server:
        await tcp_server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())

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
Net-SNMPMon Notification Service
"""
import asyncio, os, logging, time
from datetime import datetime
import asyncpg, httpx, aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s [NOTIFY] %(levelname)s %(message)s")
log = logging.getLogger(__name__)

app = FastAPI(title="Net-SNMPMon Notification Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

DB_CONFIG = {
    "host": os.getenv("DB_HOST","172.20.0.2"), "port": int(os.getenv("DB_PORT","5432")),
    "user": os.getenv("DB_USER","netadmin"), "password": os.getenv("DB_PASSWORD","changeme123"),
    "database": os.getenv("DB_NAME","netsnmpmon"),
}
COOLDOWN_SEC = int(os.getenv("NOTIFY_COOLDOWN","1800"))
pool = None
_cooldown: dict = {}

async def get_cfg():
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT key, value FROM notification_config")
        return {r["key"]: r["value"] for r in rows}

def cooldown_ok(device_id, alert_type, channel, resolved=False):
    key = f"{device_id}:{alert_type}:{channel}"
    if resolved:
        # RESOLVED - send only if an alarm was previously fired (key exists)
        # and reset cooldown so the next alarm is sent again
        if key not in _cooldown:
            log.info(f"Skipped RESOLVED (no prior alarm) for {device_id}:{alert_type}")
            return False
        del _cooldown[key]  # Reset cooldown for the next alarm
        return True
    # ALARM - check cooldown
    if time.monotonic() - _cooldown.get(key, 0) < COOLDOWN_SEC:
        log.info(f"Cooldown {channel} for {device_id}:{alert_type}")
        return False
    _cooldown[key] = time.monotonic()
    return True

async def send_email(cfg, subject, body, device_id, alert_type, resolved=False):
    if cfg.get("email_enabled") != "true": return False
    if not cooldown_ok(device_id, alert_type, "email", resolved): return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = cfg.get("email_from","netmon@localhost")
        msg["To"] = cfg.get("email_to","")
        msg.attach(MIMEText(body, "plain"))
        await aiosmtplib.send(msg,
            hostname=cfg.get("email_host","localhost"), port=int(cfg.get("email_port","587")),
            username=cfg.get("email_user",""), password=cfg.get("email_pass",""),
            start_tls=True)
        log.info(f"Email sent: {subject}")
        return True
    except Exception as e:
        log.error(f"Email error: {e}")
        return False

async def send_telegram(cfg, message, device_id, alert_type, resolved=False):
    if cfg.get("telegram_enabled") != "true": return False
    if not cooldown_ok(device_id, alert_type, "telegram", resolved): return False
    try:
        token = cfg.get("telegram_token","")
        chat_id = cfg.get("telegram_chat_id","")
        if not token or not chat_id: return False
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"})
            r.raise_for_status()
        log.info("Telegram sent")
        return True
    except Exception as e:
        log.error(f"Telegram error: {e}")
        return False

async def send_webhook(cfg, payload, device_id, alert_type, resolved=False):
    if cfg.get("webhook_enabled") != "true": return False
    if not cooldown_ok(device_id, alert_type, "webhook", resolved): return False
    try:
        url = cfg.get("webhook_url","")
        if not url: return False
        wtype = cfg.get("webhook_type","generic")
        if wtype == "slack": body = {"text": payload.get("message",""), "username": "NetMon"}
        elif wtype == "discord": body = {"content": payload.get("message",""), "username": "NetMon"}
        elif wtype == "teams": body = {"@type":"MessageCard","text":payload.get("message",""),"themeColor":"FF0000"}
        else: body = payload
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(url, json=body)
            r.raise_for_status()
        log.info(f"Webhook sent ({wtype})")
        return True
    except Exception as e:
        log.error(f"Webhook error: {e}")
        return False

@app.on_event("startup")
async def startup():
    global pool
    for i in range(10):
        try:
            pool = await asyncpg.create_pool(**DB_CONFIG)
            async with pool.acquire() as conn:
                await conn.execute("""CREATE TABLE IF NOT EXISTS notification_config (key VARCHAR(64) PRIMARY KEY, value TEXT)""")
                await conn.execute("""CREATE TABLE IF NOT EXISTS notification_log (id SERIAL PRIMARY KEY, device_id INTEGER, alert_type VARCHAR(64), channel VARCHAR(32), message TEXT, success BOOLEAN, sent_at TIMESTAMPTZ DEFAULT NOW())""")
                defaults = [
                    ("email_enabled","false"),("email_host","smtp.gmail.com"),("email_port","587"),
                    ("email_user",""),("email_pass",""),("email_from","netmon@localhost"),("email_to",""),
                    ("telegram_enabled","false"),("telegram_token",""),("telegram_chat_id",""),
                    ("webhook_enabled","false"),("webhook_url",""),("webhook_type","generic"),
                ]
                for k,v in defaults:
                    await conn.execute("INSERT INTO notification_config (key,value) VALUES ($1,$2) ON CONFLICT DO NOTHING", k, v)
            log.info("Notification service started!")
            return
        except Exception as e:
            log.warning(f"DB attempt {i+1}/10: {e}")
            await asyncio.sleep(3)

@app.post("/notify")
async def notify(payload: dict):
    device_id = payload.get("device_id", 0)
    device_name = payload.get("device_name", "Unknown")
    alert_type = payload.get("alert_type", "unknown")
    severity = payload.get("severity", "warning")
    message = payload.get("message", "")
    resolved = payload.get("resolved", False)
    cfg = await get_cfg()
    emoji = "✅" if resolved else ("🔴" if severity == "critical" else "🟡")
    status = "RESOLVED" if resolved else "ALARM"
    subject = f"{emoji} [{status}] {device_name} — {alert_type.upper()}"
    body = f"Device: {device_name}\nAlert: {alert_type}\nStatus: {status}\nMessage: {message}\nTime: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    tg_msg = f"{emoji} <b>{status}: {device_name}</b>\n<code>{alert_type}</code>\n{message}"
    wh_payload = {**payload, "message": f"{emoji} {status}: {device_name} — {message}", "timestamp": datetime.now().isoformat()}
    results = await asyncio.gather(
        send_email(cfg, subject, body, device_id, alert_type, resolved),
        send_telegram(cfg, tg_msg, device_id, alert_type, resolved),
        send_webhook(cfg, wh_payload, device_id, alert_type, resolved),
        return_exceptions=True)
    async with pool.acquire() as conn:
        for ch, res, enabled_key in zip(
            ["email","telegram","webhook"],
            results,
            ["email_enabled","telegram_enabled","webhook_enabled"]
        ):
            # Log only if channel is enabled
            if cfg.get(enabled_key) == "true":
                await conn.execute(
                    "INSERT INTO notification_log (device_id,alert_type,channel,message,success) VALUES ($1,$2,$3,$4,$5)",
                    device_id, alert_type, ch, message, res is True
                )
    return {"sent": sum(1 for r in results if r is True)}

@app.get("/config")
async def get_config():
    cfg = await get_cfg()
    return {k: ("***" if "pass" in k or "token" in k else v) for k,v in cfg.items()}

@app.put("/config")
async def update_config(updates: dict):
    async with pool.acquire() as conn:
        for k,v in updates.items():
            await conn.execute("INSERT INTO notification_config (key,value) VALUES ($1,$2) ON CONFLICT (key) DO UPDATE SET value=$2", k, str(v))
    return {"status": "updated"}

@app.get("/test/{channel}")
async def test_channel(channel: str):
    cfg = await get_cfg()
    _cooldown.clear()  # Reset cooldown for test
    if channel == "email":
        ok = await send_email(cfg, "🧪 Test NetMon", "Test message from Net-SNMPMon", 0, "test")
    elif channel == "telegram":
        ok = await send_telegram(cfg, "🧪 <b>Test Net-SNMPMon</b>\nNotification service deluje!", 0, "test")
    elif channel == "webhook":
        ok = await send_webhook(cfg, {"message": "🧪 Test Net-SNMPMon"}, 0, "test")
    else:
        raise HTTPException(400, f"Unknown channel: {channel}")
    return {"channel": channel, "success": ok}

@app.get("/log")
async def get_log(limit: int = 50):
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM notification_log ORDER BY sent_at DESC LIMIT $1", limit)
    return [dict(r) for r in rows]

@app.get("/health")
async def health():
    return {"status": "ok", "service": "notification"}

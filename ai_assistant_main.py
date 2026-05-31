"""
Net-SNMPMon — AI Assistant Container
- Anthropic Claude Haiku integracija
- Nikoli ne pošlje IP naslovov
- Analiza naprav, SVG ikone, interface poimenovanje
"""

import os
import re
import json
import asyncio
import logging
from datetime import datetime

import asyncpg
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [AI-ASSISTANT] %(levelname)s %(message)s"
)
log = logging.getLogger(__name__)

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "172.20.0.2"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "user":     os.getenv("DB_USER", "netadmin"),
    "password": os.getenv("DB_PASSWORD", "changeme123"),
    "database": os.getenv("DB_NAME", "netsnmpmon"),
}

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

async def get_api_key() -> str:
    """Beri API ključ iz DB (prioriteta) ali env variable."""
    try:
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT value FROM system_settings WHERE key='anthropic_api_key'")
            if row and row['value'] and row['value'].startswith('sk-'):
                return row['value']
    except:
        pass
    return ANTHROPIC_API_KEY
ANTHROPIC_URL     = "https://api.anthropic.com/v1/messages"
CLAUDE_MODEL      = "claude-haiku-4-5-20251001"

pool = None


async def create_pool():
    global pool
    for attempt in range(10):
        try:
            pool = await asyncpg.create_pool(**DB_CONFIG, min_size=2, max_size=10)
            log.info("DB povezava uspešna!")
            return
        except Exception as e:
            log.warning(f"DB ({attempt+1}/10): {e}")
            await asyncio.sleep(3)


app = FastAPI(title="Net-SNMPMon AI Assistant", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def startup():
    await create_pool()


# ── HELPERS ───────────────────────────────────────────────────────────────────

def strip_ips(text: str) -> str:
    """Odstrani vse IPv4 naslove iz teksta."""
    return re.sub(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', '[IP]', str(text or ''))


async def claude_call(system: str, user: str, max_tokens: int = 1000) -> str:
    """Klic Anthropic API z IP anonymizacijo."""
    api_key = await get_api_key()
    if not api_key:
        raise HTTPException(500, "ANTHROPIC_API_KEY ni nastavljen! Dodajte ga v Sistem → AI Token.")

    # Zagotovi da ni IP-jev
    user   = strip_ips(user)
    system = strip_ips(system)

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            ANTHROPIC_URL,
            headers={
                "x-api-key":         api_key,
                "anthropic-version": "2023-06-01",
                "content-type":      "application/json",
            },
            json={
                "model":      CLAUDE_MODEL,
                "max_tokens": max_tokens,
                "system":     system,
                "messages":   [{"role": "user", "content": user}],
            }
        )
        resp.raise_for_status()
        data = resp.json()
        return data["content"][0]["text"]


async def get_device_context(device_id: int) -> dict:
    """Poberi podatke o napravi iz DB — brez IP naslovov."""
    async with pool.acquire() as conn:
        device = await conn.fetchrow("""
            SELECT name, device_type, vendor, model,
                   snmp_version
            FROM devices WHERE id=$1
        """, device_id)

        if not device:
            raise HTTPException(404, "Naprava ne obstaja")

        # sysDescr iz metrik
        sys_descr = await conn.fetchrow("""
            SELECT metric_value::text FROM snmp_metrics
            WHERE device_id=$1 AND raw_oid='1.3.6.1.2.1.1.1.0'
            ORDER BY time DESC LIMIT 1
        """, device_id)

        sys_name = await conn.fetchrow("""
            SELECT metric_value::text FROM snmp_metrics
            WHERE device_id=$1 AND raw_oid='1.3.6.1.2.1.1.5.0'
            ORDER BY time DESC LIMIT 1
        """, device_id)

        # Interface info — brez IP-jev
        interfaces = await conn.fetch("""
            SELECT if_index, if_descr, if_name
            FROM interface_names
            WHERE device_id=$1
            ORDER BY CAST(if_index AS INTEGER)
            LIMIT 30
        """, device_id)

        # Aktivni OID-i
        active_oids = await conn.fetch("""
            SELECT COALESCE(t.name, d.custom_name) as name,
                   COALESCE(t.oid, d.custom_oid) as oid
            FROM device_oids d
            LEFT JOIN oid_templates t ON t.id=d.oid_template_id
            WHERE d.device_id=$1 AND d.enabled=TRUE
        """, device_id)

        return {
            "name":        device["name"],
            "device_type": device["device_type"],
            "vendor":      device["vendor"] or "unknown",
            "model":       device["model"] or "unknown",
            "snmp_version":device["snmp_version"],
            "sys_descr":   strip_ips(sys_descr["metric_value"] if sys_descr else ""),
            "sys_name":    strip_ips(sys_name["metric_value"] if sys_name else ""),
            "interfaces":  [
                {"idx": r["if_index"], "descr": r["if_descr"], "name": r["if_name"]}
                for r in interfaces
            ],
            "active_oids": [{"name": r["name"], "oid": r["oid"]} for r in active_oids],
        }


# ── ENDPOINTS ─────────────────────────────────────────────────────────────────

@app.get("/api/ai/health")
async def health():
    key = await get_api_key()
    return {
        "status": "ok",
        "api_key_set": bool(key),
        "model": CLAUDE_MODEL
    }


@app.post("/api/ai/analyze/{device_id}")
async def analyze_device(device_id: int):
    """Analiziraj napravo — vrni opis, priporočila, varnostna opozorila."""
    ctx = await get_device_context(device_id)

    system = """Si strokovnjak za omrežno infrastrukturo in monitoring.
Analiziraš omrežne naprave na podlagi SNMP podatkov.
Odgovarjaš v slovenščini. Bodi jedrnat in praktičen.
NIKOLI ne omenjaj IP naslovov."""

    user = f"""Analiziraj to omrežno napravo:

Ime: {ctx['name']}
Tip: {ctx['device_type']}
Vendor: {ctx['vendor']}
Model: {ctx['model']}
SNMP verzija: {ctx['snmp_version']}
System opis: {ctx['sys_descr']}

Vmesniki ({len(ctx['interfaces'])}):
{json.dumps([f"{i['idx']}: {i['descr']} ({i['name']})" for i in ctx['interfaces'][:15]], ensure_ascii=False)}

Aktivni OID-i za monitoring:
{json.dumps([o['name'] for o in ctx['active_oids']], ensure_ascii=False)}

Prosim vrni JSON z naslednjimi polji:
{{
  "summary": "kratki opis naprave (1-2 stavka)",
  "device_role": "vloga naprave v omrežju (access switch, core switch, firewall, AP...)",
  "recommendations": ["priporočilo 1", "priporočilo 2", "priporočilo 3"],
  "missing_oids": ["OID ki bi ga bilo dobro dodati za monitoring 1", "..."],
  "security_notes": ["varnostna opomba 1", "..."],
  "interface_summary": "opis vmesnikov in njihove vloge"
}}

Vrni SAMO JSON brez markdown formatiranja."""

    response = await claude_call(system, user, max_tokens=1500)

    # Parsiraj JSON
    try:
        clean = response.strip().lstrip("```json").rstrip("```").strip()
        result = json.loads(clean)
    except Exception:
        result = {"summary": response, "recommendations": [], "missing_oids": [], "security_notes": []}

    # Shrani v bazo
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO ai_device_analysis (device_id, analysis, created_at)
            VALUES ($1, $2, NOW())
            ON CONFLICT (device_id) DO UPDATE
            SET analysis=$2, created_at=NOW()
        """, device_id, json.dumps(result))

    return result


@app.post("/api/ai/svg/{device_id}")
async def generate_svg(device_id: int):
    """Generiraj SVG ikono naprave."""
    ctx = await get_device_context(device_id)

    system = """Si SVG grafični oblikovalec specializiran za omrežne ikone.
Ustvarjaš čiste, profesionalne SVG ikone za omrežno opremo.
Vrni SAMO SVG kodo brez razlage."""

    user = f"""Ustvari SVG ikono (200x200px) za to omrežno napravo:

Vendor: {ctx['vendor']}
Model: {ctx['model']}
Tip: {ctx['device_type']}
Opis: {ctx['sys_descr'][:100]}

Zahteve:
- viewBox="0 0 200 200"
- Temna tema (ozadje #1a1d27 ali transparentno)
- Barve glede na vendor: Cisco=#1a9fd4, Extreme=#aa55ff, MikroTik=#e05555, Ubiquiti=#ff7722
- Prikaži fizični izgled naprave (switch ima vrstice portov, router ima antene za wireless, AP je okrogel...)
- Dodaj vendor logo tekst ali kratico
- Profesionalen, čist dizajn
- SAMO SVG koda, brez markdown"""

    svg_code = await claude_call(system, user, max_tokens=2000)

    # Očisti odgovor
    svg_clean = svg_code.strip()
    if "```" in svg_clean:
        svg_clean = re.sub(r'```(?:svg|xml)?', '', svg_clean).strip()

    # Validacija — mora vsebovati <svg
    if "<svg" not in svg_clean:
        svg_clean = f"""<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
  <rect width="200" height="200" fill="#1a1d27" rx="16"/>
  <text x="100" y="90" text-anchor="middle" fill="#4fc3f7" font-size="24" font-weight="bold">{ctx['vendor'].upper()[:6]}</text>
  <text x="100" y="120" text-anchor="middle" fill="#888" font-size="14">{ctx['model'][:12]}</text>
  <text x="100" y="150" text-anchor="middle" fill="#555" font-size="11">{ctx['device_type']}</text>
</svg>"""

    # Shrani v bazo
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO ai_device_svg (device_id, svg_data, created_at)
            VALUES ($1, $2, NOW())
            ON CONFLICT (device_id) DO UPDATE
            SET svg_data=$2, created_at=NOW()
        """, device_id, svg_clean)

    return {"svg": svg_clean}


@app.post("/api/ai/interfaces/{device_id}")
async def name_interfaces(device_id: int):
    """Pametno poimenuj vmesnike glede na kontekst."""
    ctx = await get_device_context(device_id)

    if not ctx["interfaces"]:
        return {"renamed": []}

    system = """Si omrežni strokovnjak. Na podlagi imen vmesnikov določiš njihovo vlogo.
Odgovarjaš v slovenščini. Vrni SAMO JSON."""

    user = f"""Napravi je: {ctx['vendor']} {ctx['model']} ({ctx['device_type']})

Vmesniki:
{json.dumps([{"idx": i['idx'], "descr": i['descr'], "name": i['name']} for i in ctx['interfaces']], ensure_ascii=False, indent=2)}

Za vsak vmesnik določi:
- friendly_name: kratko, jasno ime (npr. "Uplink", "WiFi 2.4GHz", "Management", "LAN Port 1")
- role: vloga (uplink/downlink/management/wireless/loopback/vlan/trunk/access)
- should_monitor: true/false (ali je smiselno monitorirati ta vmesnik)

Vrni JSON array:
[{{"idx": "1", "friendly_name": "...", "role": "...", "should_monitor": true}}, ...]

SAMO JSON, brez markdown."""

    response = await claude_call(system, user, max_tokens=2000)

    try:
        clean = response.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        renamed = json.loads(clean)
    except Exception as e:
        log.error(f"JSON parse error: {e}, response: {response[:200]}")
        return {"renamed": [], "error": str(e)}

    # Shrani v bazo
    async with pool.acquire() as conn:
        for iface in renamed:
            await conn.execute("""
                UPDATE interface_names
                SET if_alias=$1
                WHERE device_id=$2 AND if_index=$3
            """, iface.get("friendly_name"), device_id, str(iface.get("idx")))

    return {"renamed": renamed}


@app.get("/api/ai/analysis/{device_id}")
async def get_analysis(device_id: int):
    """Vrni shranjeno analizo za napravo."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT analysis, created_at FROM ai_device_analysis WHERE device_id=$1",
            device_id
        )
    if not row:
        return None
    return {"analysis": json.loads(row["analysis"]), "created_at": row["created_at"].isoformat()}


@app.get("/api/ai/svg/{device_id}")
async def get_svg(device_id: int):
    """Vrni shranjeno SVG ikono."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT svg_data FROM ai_device_svg WHERE device_id=$1",
            device_id
        )
    if not row:
        return {"svg": None}
    return {"svg": row["svg_data"]}


@app.post("/api/ai/translate-oids/{device_id}")
async def translate_oid_names(device_id: int):
    """Pametno poimenuj OID-e glede na vendor in OID vrednosti."""
    async with pool.acquire() as conn:
        device = await conn.fetchrow("""
            SELECT name, device_type, vendor FROM devices WHERE id=$1
        """, device_id)
        if not device:
            raise HTTPException(404, "Naprava ne obstaja")

        # Poberi OID-e z imenom '0', '1', '2' ipd. (neprevedeni)
        oids = await conn.fetch("""
            SELECT d.id, d.custom_name, d.custom_oid,
                   COALESCE(t.oid, d.custom_oid) as oid,
                   COALESCE(t.name, d.custom_name) as name
            FROM device_oids d
            LEFT JOIN oid_templates t ON t.id = d.oid_template_id
            WHERE d.device_id = $1
            AND d.tier = 1
            AND (
                d.custom_name IS NULL
                OR d.custom_name = ''
                OR d.custom_name ~ '^[0-9]+$'
                OR d.custom_name = d.custom_oid
            )
        """, device_id)

    if not oids:
        return {"translated": 0, "message": "Ni OID-ov za prevod"}

    system = """Si strokovnjak za SNMP OID-e in omrežno opremo.
Na podlagi OID številke in vendorja določiš kratko, jasno ime v angleščini.
Vrni SAMO JSON, brez razlage."""

    oid_list = [{"id": o["id"], "oid": o["oid"], "current_name": o["name"]} for o in oids[:50]]

    user = f"""Napravi: {device['vendor']} {device['device_type']} ({device['name']})

Za vsak OID določi kratko, opisno ime (max 30 znakov, brez presledkov, use_underscore):

{json.dumps(oid_list, indent=2)}

Vrni JSON array:
[{{"id": 123, "name": "cpu_usage_pct"}}, ...]

Primeri dobrih imen:
- 1.3.6.1.4.1.6876.1.1.0 → vmware_cpu_usage
- 1.3.6.1.4.1.6876.2.3.1.3.8.2 → vmware_disk_capacity_8
- 1.3.6.1.2.1.25.3.3.1.2.1 → cpu_load_1
- 1.3.6.1.2.1.25.2.3.1.6.1 → mem_used_1

SAMO JSON array, brez markdown."""

    try:
        response = await claude_call(system, user, max_tokens=2000)
        clean = response.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        translations = json.loads(clean)
    except Exception as e:
        log.error(f"OID translate error: {e}")
        return {"translated": 0, "error": str(e)}

    # Shrani prevode v DB
    translated = 0
    async with pool.acquire() as conn:
        for t in translations:
            if t.get("name") and t.get("id"):
                await conn.execute(
                    "UPDATE device_oids SET custom_name=$1 WHERE id=$2",
                    t["name"], t["id"]
                )
                translated += 1

    return {"translated": translated, "names": translations}

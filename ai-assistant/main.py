"""
Net-SNMPMon — AI Assistant Container v3
- Claude Haiku za analizo in interface poimenovanje
- Claude Sonnet + web_search za SVG generiranje
- Nikoli ne pošlje IP naslovov
"""

import os, re, json, asyncio, logging, subprocess
from datetime import datetime

import asyncpg
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [AI] %(levelname)s %(message)s")
log = logging.getLogger(__name__)

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "172.20.0.2"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "user":     os.getenv("DB_USER", "netadmin"),
    "password": os.getenv("DB_PASSWORD", "changeme123"),
    "database": os.getenv("DB_NAME", "netsnmpmon"),
}

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_URL     = "https://api.anthropic.com/v1/messages"
HAIKU_MODEL       = "claude-haiku-4-5-20251001"
SONNET_MODEL      = "claude-sonnet-4-5"

pool = None

app = FastAPI(title="Net-SNMPMon AI Assistant", version="3.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def startup():
    global pool
    for attempt in range(10):
        try:
            pool = await asyncpg.create_pool(**DB_CONFIG, min_size=2, max_size=10)
            log.info("DB OK")
            return
        except Exception as e:
            log.warning(f"DB ({attempt+1}/10): {e}")
            await asyncio.sleep(3)



def _snmp_walk(host: str, community: str, base_oid: str,
               version: str = "2c", max_oids: int = 100) -> list[dict]:
    """SNMP walk — vrne seznam {oid, value} slovarjev."""
    results = []
    try:
        proc = subprocess.run(
            ["snmpwalk", "-v", version, "-c", community,
             "-OenQ", "-t", "5", "-r", "1", host, base_oid],
            capture_output=True, text=True, timeout=60
        )
        for line in proc.stdout.splitlines()[:max_oids]:
            if " = " not in line:
                continue
            parts = line.split(" = ", 1)
            raw_oid = parts[0].strip().lstrip(".")
            raw_val = parts[1].strip()
            val = re.sub(r'^[A-Za-z0-9_-]+:\s*', '', raw_val).strip('"')
            results.append({"oid": raw_oid, "value": val})
    except Exception as e:
        pass
    return results

def strip_ips(text: str) -> str:
    # Zamenjaj samo prave IP naslove (ne OID sufiksov kot 1.20.10)
    # Pravi IP: pred njim je presledek, vejica, newline ali začetek
    return re.sub(r'(?<![\d.])(?<![a-zA-Z_])((25[0-5]|2[0-4]\d|1\d\d|[1-9]\d|\d)\.){3}(25[0-5]|2[0-4]\d|1\d\d|[1-9]\d|\d)(?![\d.])(?![a-zA-Z_])', '[IP]', str(text or ''))


async def claude_call(model: str, system: str, user: str,
                      max_tokens: int = 2000, tools: list = None) -> str:
    if not ANTHROPIC_API_KEY:
        raise HTTPException(500, "ANTHROPIC_API_KEY ni nastavljen!")

    payload = {
        "model":      model,
        "max_tokens": max_tokens,
        "system":     strip_ips(system),
        "messages":   [{"role": "user", "content": strip_ips(user)}],
    }
    if tools:
        payload["tools"] = tools

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            ANTHROPIC_URL,
            headers={
                "x-api-key":         ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type":      "application/json",
            },
            json=payload
        )
        resp.raise_for_status()
        data = resp.json()

    # Združi vse text bloke
    text = ""
    for block in data.get("content", []):
        if block.get("type") == "text":
            text += block.get("text", "")
    return text


async def get_device_context(device_id: int) -> dict:
    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT name, device_type, vendor, model, snmp_version FROM devices WHERE id=$1",
            device_id
        )
        if not device:
            raise HTTPException(404, "Naprava ne obstaja")

        sys_descr = await conn.fetchrow("""
            SELECT metric_value::text FROM snmp_metrics
            WHERE device_id=$1 AND raw_oid='1.3.6.1.2.1.1.1.0'
            ORDER BY time DESC LIMIT 1
        """, device_id)

        interfaces = await conn.fetch("""
            SELECT if_index, if_descr, if_name, if_alias
            FROM interface_names WHERE device_id=$1
            ORDER BY CAST(if_index AS INTEGER) LIMIT 50
        """, device_id)

        active_oids = await conn.fetch("""
            SELECT COALESCE(t.name, d.custom_name) as name,
                   COALESCE(t.oid, d.custom_oid) as oid
            FROM device_oids d
            LEFT JOIN oid_templates t ON t.id=d.oid_template_id
            WHERE d.device_id=$1 AND d.enabled=TRUE
        """, device_id)

        SKIP = [r'^lo$', r'^loop', r'^imq', r'^npi', r'^teql',
                r'\.\d+$', r'^vlan', r'^br\d']
        import re as _re
        phys = [r for r in interfaces
                if not any(_re.search(p, r['if_descr'] or '', _re.I)
                           or _re.search(p, r['if_name'] or '', _re.I)
                           for p in SKIP)]

        return {
            "name":             device["name"],
            "device_type":      device["device_type"] or "unknown",
            "vendor":           device["vendor"] or "unknown",
            "model":            device["model"] or "unknown",
            "snmp_version":     device["snmp_version"],
            "sys_descr":        strip_ips(sys_descr["metric_value"] if sys_descr else ""),
            "interfaces":       [dict(r) for r in interfaces],
            "phys_port_count":  len(phys),
            "active_oids":      [dict(r) for r in active_oids],
        }


# ── HEALTH ────────────────────────────────────────────────────────────────────
@app.get("/api/ai/health")
async def health():
    return {"status": "ok", "haiku": HAIKU_MODEL,
            "sonnet": SONNET_MODEL, "api_key_set": bool(ANTHROPIC_API_KEY)}


# ── ANALIZA (Haiku) ───────────────────────────────────────────────────────────
@app.post("/api/ai/analyze/{device_id}")
async def analyze_device(device_id: int):
    ctx = await get_device_context(device_id)
    response = await claude_call(
        model=HAIKU_MODEL,
        system="""Si strokovnjak za omrežno infrastrukturo.
Analiziraš naprave na podlagi SNMP podatkov.
Odgovarjaš v slovenščini. NIKOLI ne omenjaj IP naslovov.""",
        user=f"""Analiziraj:
Ime: {ctx['name']}, Tip: {ctx['device_type']}
Vendor: {ctx['vendor']}, Model: {ctx['model']}
SNMP: {ctx['snmp_version']}, Opis: {ctx['sys_descr']}
Porti: {ctx['phys_port_count']}
Aktivni OID-i: {[o['name'] for o in ctx['active_oids'][:10]]}

Vrni JSON:
{{"summary":"...","device_role":"...","recommendations":["..."],
  "missing_oids":["..."],"security_notes":["..."],"interface_summary":"..."}}
SAMO JSON.""",
        max_tokens=1500
    )
    try:
        result = json.loads(re.sub(r'```(?:json)?', '', response).strip())
    except Exception:
        result = {"summary": response, "recommendations": [],
                  "missing_oids": [], "security_notes": []}

    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO ai_device_analysis (device_id, analysis, created_at)
            VALUES ($1,$2,NOW())
            ON CONFLICT (device_id) DO UPDATE SET analysis=$2, created_at=NOW()
        """, device_id, json.dumps(result))
    return result


# ── SVG z WEB SEARCH (Sonnet) ─────────────────────────────────────────────────
@app.post("/api/ai/svg/{device_id}")
async def generate_svg(device_id: int):
    """Generiraj SVG — Claude Sonnet poišče slike naprave na spletu."""
    ctx = await get_device_context(device_id)
    vendor = ctx['vendor']
    model  = ctx['model']
    ports  = ctx['phys_port_count']

    log.info(f"SVG web search za {vendor} {model} ({ports} portov)")

    system = """Si expert SVG ilustrator za omrežno opremo.
Postopek:
1. Poišči slike naprave z web search (front panel pogled)
2. Analiziraj fizični izgled
3. Nariši natančen realen SVG

Na koncu vrni SAMO SVG kodo."""

    user = f"""Nariši SVG front panel za: {vendor} {model}

KORAKI:
1. Poišči z web search: "{vendor} {model} front panel"
   Poišči tudi: "{vendor} {model} rack mount"
2. Analiziraj najdene slike:
   - Barva šasije, dimenzije
   - Razporeditev portov (levo→desno)
   - LED pozicije in barve
   - Logo lokacija
3. Nariši SVG:
   - viewBox="0 0 800 100"
   - Transparentno ozadje
   - Rack ears levo/desno
   - Točno {ports} fizičnih RJ45 portov
   - SFP/uplink porti ločeno
   - Vendor logo in model oznaka
   - Status LED-i (PWR zelena, SYS vendor barva)
   - Realistični port detajli (8 zlatih kontaktov, LED indikatorji)
   - Gradient šasije za globino

Vrni SAMO <svg...></svg> kodo."""

    svg_text = await claude_call(
        model=SONNET_MODEL,
        system=system,
        user=user,
        max_tokens=4096,
        tools=[{"type": "web_search_20250305", "name": "web_search"}]
    )

    # Ekstrahiraj SVG
    svg_match = re.search(r'<svg[\s\S]*?</svg>', svg_text, re.IGNORECASE)
    svg_clean = svg_match.group(0) if svg_match else ""

    if not svg_clean:
        svg_clean = re.sub(r'```(?:svg|xml)?', '', svg_text).strip()

    if "<svg" not in svg_clean:
        # Fallback SVG
        col = {"extreme":"#aa55ff","cisco":"#1a9fd4",
               "mikrotik":"#e05555","ubiquiti":"#ff7722"}.get(vendor.lower(),"#4fc3f7")
        svg_clean = _fallback_svg(vendor, model, ports, col)

    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO ai_device_svg (device_id, svg_data, created_at)
            VALUES ($1,$2,NOW())
            ON CONFLICT (device_id) DO UPDATE SET svg_data=$2, created_at=NOW()
        """, device_id, svg_clean)

    return {"svg": svg_clean}


def _fallback_svg(vendor, model, ports, col):
    port_rects = ""
    for i in range(min(ports, 24)):
        row = i // 12; ci = i % 12
        px = 100 + ci * 26; py = 25 + row * 22
        led = col if i % 3 != 2 else "#333"
        port_rects += f'<rect x="{px}" y="{py}" width="20" height="14" rx="2" fill="#0a0d14" stroke="#333" stroke-width="0.5"/><circle cx="{px+10}" cy="{py+13}" r="1.5" fill="{led}"/>'
    return f"""<svg viewBox="0 0 800 100" xmlns="http://www.w3.org/2000/svg" width="100%">
  <rect x="20" y="8" width="760" height="84" rx="4" fill="#1e2235" stroke="{col}" stroke-width="1.5"/>
  <rect x="20" y="8" width="760" height="4" fill="{col}" opacity="0.7"/>
  <rect x="0" y="12" width="22" height="76" rx="2" fill="#1a1d27" stroke="#333"/>
  <rect x="778" y="12" width="22" height="76" rx="2" fill="#1a1d27" stroke="#333"/>
  <text x="40" y="22" font-family="Arial" font-size="9" font-weight="bold" fill="{col}">{vendor.upper()}</text>
  <text x="40" y="92" font-family="Arial" font-size="7" fill="#555">{model}</text>
  <circle cx="42" cy="75" r="4" fill="#4caf50"/><text x="48" y="78" font-size="6" fill="#4caf50">PWR</text>
  <circle cx="68" cy="75" r="4" fill="{col}"/><text x="74" y="78" font-size="6" fill="{col}">SYS</text>
  {port_rects}
</svg>"""


# ── GET shranjeni SVG ─────────────────────────────────────────────────────────
@app.get("/api/ai/svg/{device_id}")
async def get_svg(device_id: int):
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT svg_data FROM ai_device_svg WHERE device_id=$1", device_id)
    return {"svg": row["svg_data"] if row else None}


# ── ANALIZA GET ───────────────────────────────────────────────────────────────
@app.get("/api/ai/analysis/{device_id}")
async def get_analysis(device_id: int):
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT analysis, created_at FROM ai_device_analysis WHERE device_id=$1",
            device_id)
    if not row:
        return None
    return {"analysis": json.loads(row["analysis"]),
            "created_at": row["created_at"].isoformat()}


# ── INTERFACE POIMENOVANJE (Haiku) ────────────────────────────────────────────
@app.post("/api/ai/interfaces/{device_id}")
async def name_interfaces(device_id: int):
    ctx = await get_device_context(device_id)
    if not ctx["interfaces"]:
        return {"renamed": []}

    response = await claude_call(
        model=HAIKU_MODEL,
        system="Si omrežni strokovnjak. Vrni SAMO JSON.",
        user=f"""Naprava: {ctx['vendor']} {ctx['model']} ({ctx['device_type']})
Vmesniki: {json.dumps([{"idx":i['if_index'],"descr":i['if_descr'],"name":i['if_name']} for i in ctx['interfaces']], ensure_ascii=False)}

Za vsak vmesnik: friendly_name, role, should_monitor (true/false)
Vrni JSON array. SAMO JSON.""",
        max_tokens=2000
    )
    try:
        renamed = json.loads(re.sub(r'```(?:json)?', '', response).strip())
    except Exception as e:
        return {"renamed": [], "error": str(e)}

    async with pool.acquire() as conn:
        for iface in renamed:
            await conn.execute(
                "UPDATE interface_names SET if_alias=$1 WHERE device_id=$2 AND if_index=$3",
                iface.get("friendly_name"), device_id, str(iface.get("idx"))
            )
    return {"renamed": renamed}


# ── AI OID PREVOD ─────────────────────────────────────────────────────────────
@app.post("/api/ai/translate-oids")
async def translate_oids(body: dict):
    oids = body.get("oids", [])
    if not oids:
        return {"translations": {}}
    
    # Zamenjamo pike z _DOT_ da API ne filtrira OID-ov
    encoded = {o.replace(".", "_DOT_"): o for o in oids[:50]}
    oid_list = "\n".join([f"- {k}: prevedi OID {v}" for k, v in encoded.items()])
    
    response = await claude_call(
        model=HAIKU_MODEL,
        system="Si SNMP/MIB strokovnjak. Vrni SAMO veljaven JSON objekt.",
        user=f"""Za vsak encoded OID vrni kratek opis (max 40 znakov).
Encoded OID-i (pike so zamenjane z _DOT_):
{oid_list}

Vrni JSON kjer je ključ encoded OID (z _DOT_), vrednost pa opis.
Primer: {{"1_DOT_3_DOT_6_DOT_1_DOT_2_DOT_1_DOT_1_DOT_1_DOT_0": "Opis sistema"}}
SAMO JSON.""",
        max_tokens=1000
    )
    try:
        clean = re.sub(r'```(?:json)?', '', response).strip().rstrip('`')
        raw = json.loads(clean)
        # Dekodiramo nazaj _DOT_ → .
        translations = {k.replace("_DOT_", "."): v for k, v in raw.items()}
        # Fallback: če ključi niso encoded, vrni kar je
        if not translations:
            translations = raw
    except Exception as e:
        return {"translations": {}, "error": str(e), "raw": response[:200]}
    return {"translations": translations}


# ── AI OID PREVOD PO DEVICE ID ────────────────────────────────────────────────
@app.post("/api/ai/translate-oids/{device_id}")
async def translate_oids_for_device(device_id: int):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT
                 doids.id,
                 COALESCE(doids.custom_oid, ot.oid) AS oid,
                 COALESCE(doids.custom_name, ot.name) AS name
               FROM device_oids doids
               LEFT JOIN oid_templates ot ON ot.id = doids.oid_template_id
               WHERE doids.device_id=$1 AND doids.enabled=true
               ORDER BY doids.id""",
            device_id
        )
    if not rows:
        return {"translated": 0}

    # Prevedi OID-e ki nimajo custom_name (ime je še iz template-a - tehnično)
    async with pool.acquire() as conn2:
        raw_rows = await conn2.fetch(
            "SELECT id, custom_name FROM device_oids doids WHERE doids.device_id=$1 AND doids.enabled=true",
            device_id
        )
    no_custom = {r["id"] for r in raw_rows if not r["custom_name"]}
    to_translate = [r for r in rows if r["id"] in no_custom and r["oid"]]
    if not to_translate:
        return {"translated": 0}

    oids = [r["oid"] for r in to_translate]
    encoded = {o.replace(".", "_DOT_"): o for o in oids[:50]}  # max 50 naenkrat
    oid_list = "\n".join([f"- {k}" for k in encoded.keys()])

    response = await claude_call(
        model=HAIKU_MODEL,
        system="Si SNMP/MIB strokovnjak. Vrni SAMO veljaven JSON objekt brez dodatnih pojasnil.",
        user=f"""Za vsak encoded OID vrni kratek opis (max 30 znakov, samo opis brez OID imena).
Encoded OID-i (pike so _DOT_):
{oid_list}

Vrni JSON kjer je ključ encoded OID, vrednost pa kratek opis.
SAMO JSON, brez ```.""",
        max_tokens=2000
    )

    try:
        clean = re.sub(r'```(?:json)?', '', response).strip().rstrip('`')
        raw = json.loads(clean)
        translations = {k.replace("_DOT_", "."): v for k, v in raw.items()}
    except Exception as e:
        return {"translated": 0, "error": str(e), "raw": response[:200]}

    # Shrani v custom_name (ne dotikamo se oid_templates)
    translated = 0
    async with pool.acquire() as conn:
        for row in to_translate:
            name = translations.get(row["oid"])
            if name:
                await conn.execute(
                    "UPDATE device_oids SET custom_name=$1 WHERE id=$2",
                    name, row["id"]
                )
                translated += 1

    return {"translated": translated}


# ── TEMPLATE WIZARD AI ANALIZA ────────────────────────────────────────────────
@app.post("/api/ai/wizard/analyze")
async def wizard_analyze(body: dict):
    """AI analizira Walk rezultate in predlaga template OID-e."""
    oids = body.get("oids", [])
    if not oids:
        return {"error": "Ni OID-ov"}

    # Pripravi kratek povzetek za AI (max 80 OID-ov)
    sample = oids[:80]
    oid_text = "\n".join([
        f"{o['oid']} | {o['name']} | {o['type']} | {o.get('value','')[:60]}"
        for o in sample
    ])

    response = await claude_call(
        model=HAIKU_MODEL,
        system="""Si SNMP/omrežni strokovnjak. Analiziraš SNMP Walk rezultate in izbereš najpomembnejše OID-e za monitoring.
Vrni SAMO veljaven JSON objekt.""",
        user=f"""Analiziraj te SNMP OID-e in vrni monitoring template.

OID-i (format: oid | ime | tip | vrednost):
{oid_text}

Vrni JSON:
{{
  "device_name": "kratek opis naprave (npr. Ubiquiti UAP-AC-Pro)",
  "vendor": "vendor (npr. ubiquiti)",  
  "device_type": "tip (npr. ap, switch, router, server, ups)",
  "description": "1-2 stavka opis",
  "recommended_oids": [
    {{
      "oid": "numerični OID",
      "name": "slovensko/angleško ime (max 40 znakov)",
      "unit": "enota ali prazno",
      "graph_type": "gauge ali line ali info",
      "reason": "zakaj monitorirati (max 60 znakov)"
    }}
  ]
}}

Izberi 10-20 najbolj relevantnih OID-ov za monitoring (CPU, RAM, promet, stanje, signal...).
SAMO JSON.""",
        max_tokens=2000
    )

    try:
        clean = re.sub(r'```(?:json)?', '', response).strip().rstrip('`')
        result = json.loads(clean)
    except Exception as e:
        return {"error": str(e), "raw": response[:300]}
    return result


# ── AI AUTO DASHBOARD BUILD ───────────────────────────────────────────────────
@app.post("/api/ai/build-dashboard/{device_id}")
async def build_dashboard(device_id: int):
    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT name, vendor, device_type FROM devices WHERE id=$1", device_id)
        if not device:
            return {"error": "Naprava ne obstaja"}
        # Tier=1 + tier=2 metrike z lepimi imeni (ne raw OID-i)
        oids = await conn.fetch("""
            SELECT DISTINCT ON (sm.metric_name)
                sm.metric_name AS name,
                sm.metric_name,
                sm.raw_oid AS oid,
                COALESCE(t.unit, '') AS unit,
                sm.metric_value,
                sm.tier,
                COALESCE(iface.if_name, '') AS if_label
            FROM snmp_metrics sm
            LEFT JOIN oid_templates t ON t.oid = sm.raw_oid
            LEFT JOIN interface_names iface ON iface.device_id = sm.device_id
                AND sm.metric_name ~ ('^if_[a-z_]+\.' || iface.if_index::text || '(_bps)?$')
            WHERE sm.device_id=$1
            AND sm.time > NOW() - INTERVAL '10 minutes'
            AND (
                sm.metric_name NOT LIKE '%.%'
                OR sm.metric_name LIKE 'if_%_bps'
                OR sm.metric_name LIKE 'if_in_hc.%_bps'
                OR sm.metric_name LIKE 'if_out_hc.%_bps'
                OR sm.metric_name LIKE 'if_status.%'
                OR sm.metric_name LIKE 'bss_%'
            )
            AND sm.metric_name NOT LIKE 'OID %'
            AND sm.metric_name NOT SIMILAR TO '[0-9]%'
            AND sm.metric_name NOT IN (
                'ip_in_receives', 'ip_out_requests', 'ip_forwarding',
                'ipDefaultTTL', 'sysServices', 'ifOperStatus',
                'interface_count', 'ifInOctets', 'ifOutOctets',
                'ubnt_wlstat_txbytes_2g', 'ubnt_wlstat_txbytes_5g',
                'ubnt_wlstat_channel_idx_2g', 'ubnt_wlstat_channel_idx_5g'
            )
            AND sm.metric_name NOT LIKE 'snmp_%'
            AND sm.metric_name NOT LIKE 'Cached RAM%'
            AND sm.metric_name NOT LIKE 'ubnt_wlstat%'
            AND sm.metric_name NOT LIKE 'udp_%'
            AND sm.metric_name NOT LIKE 'tcp_%'
            AND sm.metric_name != 'Load Average 1min'
            AND sm.metric_name NOT IN ('ifSpeed', 'ifOperStatus', 'ifAdminStatus')
            AND sm.metric_name NOT IN (
                'radio_2g_rx_bytes', 'radio_5g_rx_bytes',
                'radio_2g_tx_bytes', 'radio_5g_tx_bytes'
            )
            -- Filtriraj interfacee brez prometa (bps=0 v zadnjih 10min)
            AND NOT (
                (sm.metric_name LIKE 'if_in_hc.%_bps' OR sm.metric_name LIKE 'if_out_hc.%_bps')
                AND sm.metric_value = 0
            )
            -- Filtriraj virtualne Docker interfacee po imenu
            AND NOT (
                COALESCE(iface.if_name, '') SIMILAR TO '%(veth|docker|br-|virbr|dummy|lo)%'
            )
            ORDER BY sm.metric_name, sm.tier ASC, sm.time DESC
            LIMIT 80
        """, device_id)

    if not oids:
        return {"error": "Ni aktivnih OID-ov"}

    active = [r for r in oids if r['metric_name']]
    if not active:
        return {"error": "Ni metrik z vrednostmi — počakaj da poller zbere podatke"}
    oid_list = "\n".join([
        f'metric_name="{r["metric_name"]}" | opis="{r["name"]}" | enota="{r["unit"]}" | vrednost={r["metric_value"]}'
        for r in active
    ])

    # Pametni gauge settings glede na metric_name in vrednost
    def gauge_hint(metric_name, value):
        n = str(metric_name).lower()
        if any(x in n for x in ['cpu', 'util', 'percent', 'load', 'idle']):
            return {"min": 0, "max": 100, "warn": 70, "crit": 90}
        if 'temp' in n:
            return {"min": 0, "max": 100, "warn": 60, "crit": 80}
        if any(x in n for x in ['mem', 'ram', 'memory']):
            try:
                v = float(value)
                if v > 1_000_000:
                    max_mb = round(v / 1_000_000 / 512 + 0.5) * 512
                    return {"min": 0, "max": int(max_mb), "warn": int(max_mb*0.8), "crit": int(max_mb*0.95), "unit": "MB", "divisor": 1000000}
                elif v > 1000:
                    max_mb = round(v / 1000 / 512 + 0.5) * 512
                    return {"min": 0, "max": int(max_mb), "warn": int(max_mb*0.8), "crit": int(max_mb*0.95), "unit": "MB", "divisor": 1000}
            except: pass
            return {"min": 0, "max": 4096, "warn": 3276, "crit": 3890}
        if any(x in n for x in ['signal', 'rssi', 'snr']):
            return {"min": -100, "max": 0, "warn": -70, "crit": -85}
        if 'txpower' in n or 'tx_power' in n:
            return {"min": 0, "max": 30, "warn": 25, "crit": 29}
        if 'noise' in n:
            return {"min": -100, "max": 0, "warn": -70, "crit": -60}
        if any(x in n for x in ['channel', 'chan']):
            return {"min": 0, "max": 14, "warn": 12, "crit": 14}
        if 'client' in n:
            return {"min": 0, "max": 200, "warn": 150, "crit": 190}
        if 'volt' in n:
            return {"min": 0, "max": 15, "warn": 13, "crit": 14}
        try:
            v = float(value)
            if v <= 100: return {"min": 0, "max": 100, "warn": 70, "crit": 90}
            mag = 10 ** (len(str(int(abs(v)))) - 1)
            max_v = (int(v / mag) + 1) * mag
            return {"min": 0, "max": max_v, "warn": int(max_v*0.7), "crit": int(max_v*0.9)}
        except:
            return {"min": 0, "max": 100, "warn": 70, "crit": 90}

    gauge_hints = {r["metric_name"]: gauge_hint(r["metric_name"], r["metric_value"]) for r in active}
    gauge_hint_str = "\n".join([
        f'  {k}: min={v["min"]}, max={v["max"]}, warn={v.get("warn","?")}, crit={v.get("crit","?")}'
        for k, v in gauge_hints.items()
    ])

    response = await claude_call(
        model=SONNET_MODEL,
        system="""Si expert za network monitoring dashboards in SNMP metrike.
Tvoja naloga je zgraditi intuitiven, berljiv monitoring dashboard z DO 10 VRSTIC. Uporabi VSE razpoložljive metrike - več vrstic je bolje!

STRUKTURA (v tem vrstnem redu če metrike obstajajo):
1. INFO: sys_uptime + CPU + RAM + temperatura
2. VENTILATORJI: fan widget za fan* metrike (preskoči če ni)
3. GLAVNI INTERFACE PROMET: WAN/uplink RX+TX line grafi
4. VLAN/SUBINTERFACE: top 3-5 aktivnih interfacev
5. WiFi RADIO (AP): clients, channel, txpower
6. WiFi PROMET (AP): radio_Xg_rx/tx_bytes_bps
7. SISTEM STATUS: napajanje, šasija, optika
8-10. AI PRESOJA: vse ostale vredne metrike


Primer dobrega dashboarda za WiFi AP:
[
  {"id": "row1", "height": 180, "cols": 4, "widths": [25,25,25,25], "cells": [
    {"widget_type": "gauge", "title": "2.4GHz Klienti", "metric_name": "radio_2g_clients", "settings": {"min": 0, "max": 200, "warn": 150, "crit": 190}},
    {"widget_type": "gauge", "title": "5GHz Klienti", "metric_name": "radio_5g_clients", "settings": {"min": 0, "max": 200, "warn": 150, "crit": 190}},
    {"widget_type": "gauge", "title": "2.4GHz Kanal", "metric_name": "radio_2g_channel", "settings": {"min": 1, "max": 14, "warn": 12, "crit": 14}},
    {"widget_type": "gauge", "title": "5GHz Kanal", "metric_name": "radio_5g_channel", "settings": {"min": 36, "max": 165, "warn": 140, "crit": 160}}
  ]},
  {"id": "row2", "height": 220, "cols": 2, "widths": [50,50], "cells": [
    {"widget_type": "line", "title": "2.4GHz Promet", "metric_name": "radio_2g_rx_bytes_bps", "settings": {}},
    {"widget_type": "line", "title": "5GHz Promet", "metric_name": "radio_5g_rx_bytes_bps", "settings": {}}
  ]},
  {"id": "row3", "height": 160, "cols": 3, "widths": [33,33,34], "cells": [
    {"widget_type": "value", "title": "Uptime", "metric_name": "sys_uptime", "settings": {}},
    {"widget_type": "gauge", "title": "2.4GHz TX Power", "metric_name": "radio_2g_txpower", "settings": {"min": 0, "max": 30, "warn": 25, "crit": 29}},
    {"widget_type": "gauge", "title": "Signal Šum 2.4G", "metric_name": "radio_2g_noise", "settings": {"min": -100, "max": 0, "warn": -70, "crit": -60}}
  ]}
]

Primer dobrega dashboarda za router/switch:
[
  {"id": "row1", "height": 180, "cols": 4, "widths": [25,25,25,25], "cells": [
    {"widget_type": "gauge", "title": "CPU", "metric_name": "cpu_load", "settings": {"min": 0, "max": 100, "warn": 70, "crit": 90}},
    {"widget_type": "gauge", "title": "RAM Zasedenost", "metric_name": "ram_free", "settings": {"min": 0, "max": 100, "warn": 80, "crit": 95}},
    {"widget_type": "gauge", "title": "Temperatura", "metric_name": "temperature", "settings": {"min": 0, "max": 100, "warn": 60, "crit": 80}},
    {"widget_type": "value", "title": "Uptime", "metric_name": "sys_uptime", "settings": {}}
  ]},
  {"id": "row2", "height": 220, "cols": 2, "widths": [50,50], "cells": [
    {"widget_type": "line", "title": "WAN Promet IN", "metric_name": "if_in_hc.1_bps", "settings": {}},
    {"widget_type": "line", "title": "WAN Promet OUT", "metric_name": "if_out_hc.1_bps", "settings": {}}
  ]}
]

Vrni SAMO veljaven JSON array, brez razlage.""",
        user=f"""Zgradi intuitivni monitoring dashboard za napravo.
Naprava: {device['name']} ({device['vendor']} {device['device_type']})

Razpoložljive metrike (metric_name | ime | enota | zadnja vrednost):
{oid_list}

OBVEZNE gauge nastavitve - UPORABI TOČNO TE VREDNOSTI:
{gauge_hint_str}

Vrni JSON array vrstic dashboarda. Vsaka vrstica ima celice z widgeti.
Format:
[
  {{
    "id": "row1",
    "height": 160,
    "cols": 3,
    "widths": [33, 33, 34],
    "cells": [
      {{
        "widget_type": "gauge",
        "title": "CPU",
        "metric_name": "cpu_extreme",
        "settings": {{"min": 0, "max": 100, "warn": 70, "crit": 90}}
      }}
    ]
  }}
]

Primeri pravilnih gauge settings:
- CPU %: {{"min": 0, "max": 100, "warn": 70, "crit": 90}}
- Temp: {{"min": 0, "max": 100, "warn": 60, "crit": 80}}
- RAM v bytes (npr 268302376): {{"min": 0, "max": 512, "warn": 410, "crit": 486, "unit": "MB", "divisor": 1000000}}
- Signal dBm: {{"min": -100, "max": 0, "warn": -70, "crit": -85}}

Widget tipi:
- "gauge": za CPU%, kliente, kanal, signal — VEDNO nastavi pravilne min/max iz zgornjega seznama
- "line": za promet v bytes/bps, counters ki se spreminjajo
- "value": SAMO za uptime, ime naprave
- "status": za stanje vmesnika (up/down)

PRAVILA ZA BERLJIVE PODATKE:
- radio_Xg_clients: gauge, max=200 (ne 100!)
- radio_Xg_channel: gauge, max=14
- radio_Xg_txpower: gauge, max=30, unit=dBm
- radio_Xg_noise: gauge, min=-100, max=0, unit=dBm
- radio_Xg_rx_bytes_bps / tx_bytes_bps: line widget - PREFERIRAJ _bps verzije!
- radio_Xg_rx_bytes / tx_bytes (brez _bps): line widget za trend
- sys_uptime: value widget (ne gauge!)
- ifInOctets / ifOutOctets: PRESKOČI - preveč vmesnikov
- snmp_* metrike: PRESKOČI - niso pomembne za uporabnika
- ip_forwarding, ipDefaultTTL, sysServices, ip_in_receives, ip_out_requests: PRESKOČI
- Total RAM, ifOperStatus, interface_count (za AP!): PRESKOČI
- radio_Xg_rx_bytes / radio_Xg_tx_bytes (brez _bps): PRESKOČI - uporabi SAMO _bps verzije!
- udp_*, tcp_*: PRESKOČI
- interface_count: gauge, max=50 (samo za router/switch, NE za AP!)
- VSAKA celica MORA imeti "metric_name" polje
- Vsaka vrstica mora imeti vsaj 2 celici

Pravila:
- Naredi DO 10 VRSTIC - uporabi VSE razpoložljive metrike!
- Min 5 vrstic, max 10 vrstic
- Max 4 celice na vrstico
- OBVEZNA STRUKTURA (če metrike obstajajo):
  * Vrstica 1: sys_uptime + CPU + RAM + temperatura (info bar)
  * Vrstica 2: ventilatorji (fan widget) - samo če fan* metrike obstajajo
  * Vrstica 3-4: glavni interface promet RX/TX (if_in_hc / if_out_hc _bps)
  * Vrstica 5-6: WiFi radio metrike (clients, channel, txpower) - samo za AP
  * Vrstica 7-8: WiFi promet (radio_Xg_rx/tx_bytes_bps) - samo za AP
  * Vrstica 9-10: ostale metrike po AI presoji (šasija, napajanje, BSS, itd.)
- PRESKOČI vrstice za katere NI metrik v seznamu
- Preskoči: snmp_*, ip_forwarding, ipDefaultTTL, sysServices, Cached RAM, Free RAM, Total RAM, ifOperStatus, radio_2g_rx_bytes, radio_5g_rx_bytes, radio_2g_tx_bytes, radio_5g_tx_bytes (brez _bps!)
- VSAKA celica MORA imeti "metric_name" iz seznama
- Uporabi SAMO metric_name-e iz zgornjega seznama
- SAMO JSON brez razlage.""",
        max_tokens=4000
    )

    try:
        clean = re.sub(r'```(?:json)?', '', response).strip().rstrip('`')
        layout = json.loads(clean)
        # Dodaj cell.id če ga AI ni generiral
        for ri, row in enumerate(layout):
            if not row.get("id"):
                row["id"] = f"row{ri+1}"
            for ci, cell in enumerate(row.get("cells", [])):
                if not cell.get("id"):
                    cell["id"] = f"{row['id']}_c{ci}"

        # Nastavi izbrane metrike na tier=1
        selected_metrics = set()
        for row in layout:
            for cell in row.get("cells", []):
                mn = cell.get("metric_name", "")
                if mn:
                    # Odstrani _bps sufiks za iskanje raw OID-a
                    base = mn.replace("_bps", "")
                    selected_metrics.add(mn)
                    selected_metrics.add(base)

        if selected_metrics:
            async with pool.acquire() as conn:
                for metric in selected_metrics:
                    await conn.execute("""
                        UPDATE device_oids SET tier=1
                        WHERE device_id=$1
                        AND oid_template_id IN (
                            SELECT id FROM oid_templates WHERE name=$2
                        )
                        AND tier=2
                    """, device_id, metric)
            log.info(f"  Tier upgrade: {len(selected_metrics)} metrik → tier=1")

        return {"layout": layout, "device": dict(device)}
    except Exception as e:
        return {"error": str(e), "raw": response[:300]}


# ── AI VENDOR PROFILE GENERATOR ──────────────────────────────────────────────
@app.post("/api/ai/generate-vendor-profile/{device_id}")
async def generate_vendor_profile(device_id: int):
    """
    AI samodejno odkrije OID-e naprave in ustvari vendor profil.
    1. Prebere napravo iz DB
    2. SNMP walk na ključnih OID deblih
    3. AI analizira walk in predlaga profil
    4. Shrani JSON profil + vnese v oid_templates + device_oids
    """
    async with pool.acquire() as conn:
        device = await conn.fetchrow("""
            SELECT id, name, ip_address, snmp_community, snmp_version,
                   vendor, device_type, sys_object_id
            FROM devices WHERE id=$1
        """, device_id)
        if not device:
            raise HTTPException(404, "Naprava ne obstaja")

    device = dict(device)
    ip        = str(device["ip_address"]).replace("/32", "")
    community = device["snmp_community"] or "public"
    version   = device["snmp_version"] or "2c"
    vendor    = device["vendor"] or "unknown"
    dtype     = device["device_type"] or "unknown"
    sysoid    = device["sys_object_id"] or ""

    log.info(f"Generiram vendor profil za {device['name']} ({ip})")

    # ── Korak 1: Beri iz tier=2 kataloga ali naredi svež walk ───────────────
    # Določi vendor enterprise OID prefix iz sysObjectID
    vendor_enterprise_oid = None
    if sysoid:
        clean_soid = sysoid.replace("iso.", "1.").lstrip(".")
        parts = clean_soid.split(".")
        if len(parts) >= 7 and parts[4] == "1":
            vendor_enterprise_oid = ".".join(parts[:7])
            log.info(f"  Vendor enterprise OID: {vendor_enterprise_oid}")

    # Najprej poskusi brati iz tier=2 kataloga
    async with pool.acquire() as conn:
        tier2_rows = await conn.fetch("""
            SELECT DISTINCT ON (raw_oid)
                metric_name, raw_oid, metric_value
            FROM snmp_metrics
            WHERE device_id = $1
            AND tier = 2
            AND time > NOW() - INTERVAL '25 hours'
            ORDER BY raw_oid, time DESC
        """, device_id)

    log.info(f"  Tier2 katalog: {len(tier2_rows)} OID-ov")

    if tier2_rows:
        # Sestavi walk_text iz tier2 kataloga
        vendor_lines = []
        generic_lines = []
        vendor_prefix = vendor_enterprise_oid.lstrip(".") if vendor_enterprise_oid else ""
        for r in tier2_rows:
            oid = r["raw_oid"] or ""
            val = str(r["metric_value"])[:80]
            line = f"{oid} = {val}"
            if vendor_prefix and oid.startswith(vendor_prefix):
                vendor_lines.append(line)
            else:
                generic_lines.append(line)
        walk_text = "\n".join(vendor_lines[:200] + generic_lines[:100])
        data_source = f"tier2 katalog ({len(tier2_rows)} OID-ov, {len(vendor_lines)} vendor)"
    else:
        # Tier2 prazen — naredi svež SNMP walk
        log.info("  Tier2 prazen — delam svež SNMP walk...")
        WALK_BASES = [
            ("1.3.6.1.2.1.1",   50),
            ("1.3.6.1.2.1.2.2", 100),
            ("1.3.6.1.2.1.25",  50),
        ]
        if vendor_enterprise_oid:
            WALK_BASES.append((vendor_enterprise_oid, 300))
        else:
            WALK_BASES.append(("1.3.6.1.4.1", 100))

        walk_lines = []
        loop = asyncio.get_event_loop()
        for base, max_oids in WALK_BASES:
            try:
                results = await loop.run_in_executor(
                    None, lambda b=base, m=max_oids: _snmp_walk(ip, community, b, version, m)
                )
                vendor_prefix = vendor_enterprise_oid.lstrip(".") if vendor_enterprise_oid else ""
                vendor_w = [f'{r["oid"]} = {str(r["value"])[:80]}' for r in results
                            if r.get("oid") != "__truncated__" and vendor_prefix and r["oid"].startswith(vendor_prefix)]
                generic_w = [f'{r["oid"]} = {str(r["value"])[:80]}' for r in results
                             if r.get("oid") != "__truncated__" and not (vendor_prefix and r["oid"].startswith(vendor_prefix))]
                walk_lines = vendor_w + generic_w + walk_lines
            except Exception as e:
                log.warning(f"  Walk {base}: {e}")

        if not walk_lines:
            return {"error": "Ni tier2 podatkov in SNMP walk ni uspel"}
        walk_text = "\n".join(walk_lines[:300])
        data_source = f"svež SNMP walk ({len(walk_lines)} OID-ov)"

    log.info(f"  Podatki: {data_source}")

    # ── Korak 3: AI analiza ───────────────────────────────────────────────────
    system = """Si expert za SNMP monitoring in network management.
Na podlagi SNMP walk rezultatov identificiraš pomembne OID-e in ustvariš monitoring profil.
Vrni SAMO veljaven JSON, brez razlage ali markdown."""

    user = f"""Analiziraj SNMP walk rezultate in ustvari monitoring profil.

Naprava: {device['name']}
Vendor: {vendor}
Tip: {dtype}
sysObjectID: {sysoid}

SNMP Walk rezultati:
{walk_text}

Ustvari JSON vendor profil v točno tem formatu:
{{
  "name": "Vendor Model",
  "vendor": "vendor_lowercase",
  "sysoid_prefix": "1.3.6.1.4.1.XXXXX",
  "oids": [
    {{
      "name": "kratko_ime_brez_presledkov",
      "oid": "1.3.6.1.x.x.x.x",
      "is_table": false,
      "unit": "%",
      "description": "Opis metrike"
    }}
  ]
}}

Pravila:
- Vključi SAMO OID-e ki so prisotni v walk rezultatih
- name mora biti kratko, opisno, brez presledkov (use_underscore)
- unit: "%", "°C", "bytes", "bps", "dBm", "W", "V", "" (prazno če ni enote)
- is_table: true če OID konča s tabelo (več instanc z .1, .2, .3...)
- Prioritiziraj: CPU, RAM, temperatura, promet, status
- Max 30 OID-ov
- SAMO JSON, brez razlage"""

    response = await claude_call(
        model=HAIKU_MODEL,
        system=system,
        user=user,
        max_tokens=3000
    )

    try:
        clean = re.sub(r'```(?:json)?', '', response).strip().rstrip('`')
        profile = json.loads(clean)
    except Exception as e:
        log.error(f"JSON parse error: {e}, response: {response[:300]}")
        return {"error": f"AI odgovor ni veljaven JSON: {e}", "raw": response[:300]}

    if "oids" not in profile or not profile["oids"]:
        return {"error": "AI ni našel nobenih OID-ov", "raw": response[:300]}

    # ── Korak 4: Shrani vendor profil JSON ───────────────────────────────────
    profiles_dir = "/app/vendor_profiles"
    os.makedirs(profiles_dir, exist_ok=True)
    safe_name = re.sub(r'[^a-z0-9_]', '_', profile.get("vendor", vendor).lower())
    profile_path = f"{profiles_dir}/{safe_name}_ai.json"
    with open(profile_path, "w") as f:
        json.dump(profile, f, indent=2, ensure_ascii=False)
    log.info(f"Profil shranjen: {profile_path}")

    # ── Korak 5: Vnesi v oid_templates in device_oids ─────────────────────────
    inserted_templates = 0
    inserted_device = 0

    async with pool.acquire() as conn:
        for oid_def in profile["oids"]:
            oid_name = oid_def.get("name", "")
            oid_val  = oid_def.get("oid", "")
            unit     = oid_def.get("unit", "")
            is_table = oid_def.get("is_table", False)
            desc     = oid_def.get("description", "")

            if not oid_name or not oid_val:
                continue

            # Vnesi v oid_templates (če ne obstaja)
            tmpl_id = await conn.fetchval("""
                INSERT INTO oid_templates (name, oid, vendor, unit, description, is_table, multiplier)
                VALUES ($1, $2, $3, $4, $5, $6, 1.0)
                ON CONFLICT (oid) DO UPDATE SET
                    name=EXCLUDED.name,
                    unit=EXCLUDED.unit,
                    description=EXCLUDED.description
                RETURNING id
            """, oid_name, oid_val, profile.get("vendor", vendor),
                unit, desc, is_table)

            if tmpl_id:
                inserted_templates += 1

                # Vnesi v device_oids (tier=1, enabled=true)
                await conn.execute("""
                    INSERT INTO device_oids (device_id, oid_template_id, enabled, tier)
                    VALUES ($1, $2, true, 1)
                    ON CONFLICT (device_id, oid_template_id) DO NOTHING
                """, device_id, tmpl_id)
                inserted_device += 1

        # Posodobi vendor profil na napravi
        await conn.execute("""
            UPDATE devices SET
                vendor_profile = $1,
                vendor = $2,
                discovery_status = 'profile_found'
            WHERE id = $3
        """, safe_name, profile.get("vendor", vendor), device_id)

    log.info(f"Profil generiran: {inserted_templates} templates, {inserted_device} device OID-ov")

    return {
        "success": True,
        "profile_name": profile.get("name"),
        "vendor": profile.get("vendor"),
        "oids_found": len(profile["oids"]),
        "templates_inserted": inserted_templates,
        "device_oids_inserted": inserted_device,
        "profile_path": profile_path,
        "profile": profile
    }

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
Net-SNMPMon — Device Discovery & Vendor Profile System
Observium-style auto-detection na osnovi sysObjectID

Filozofija:
1. snmpget sysObjectID → poišči vendor v vendor_profiles tabeli
2. Če najden → avtomatsko dodaj OID template-e za ta vendor
3. Če NI najden → snmpwalk + wizard (uporabnik izbere OID-je)
4. Rezultat vedno shrani v device_oids tabelo (poller jo že bere!)
"""

import asyncio
import logging
import os
from typing import Optional

import asyncpg
from pysnmp.hlapi.v3arch.asyncio import (
    SnmpEngine, CommunityData, UdpTransportTarget,
    ContextData, ObjectType, ObjectIdentity,
    get_cmd, next_cmd
)

log = logging.getLogger(__name__)

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "172.20.0.2"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "user":     os.getenv("DB_USER", "netadmin"),
    "password": os.getenv("DB_PASSWORD", "changeme123"),
    "database": os.getenv("DB_NAME", "netsnmpmon"),
}

# Standardni base OID-ji ki jih preverimo pri vsakem discovery
SYS_OIDS = {
    "sysDescr":     "1.3.6.1.2.1.1.1.0",
    "sysObjectID":  "1.3.6.1.2.1.1.2.0",
    "sysName":      "1.3.6.1.2.1.1.5.0",
    "sysLocation":  "1.3.6.1.2.1.1.6.0",
    "sysContact":   "1.3.6.1.2.1.1.4.0",
    "sysUpTime":    "1.3.6.1.2.1.1.3.0",
}

# OID-ji za walk med wizard-om — kategorije za prikaz
WIZARD_WALK_OIDS = [
    # System
    ("1.3.6.1.2.1.1",      "System Info"),
    # Interfaces
    ("1.3.6.1.2.1.2.2.1",  "Interfaces"),
    # Host Resources (CPU, Memory, Storage)
    ("1.3.6.1.2.1.25.2",   "Storage/Memory"),
    ("1.3.6.1.2.1.25.3",   "Hardware"),
    # UPS (RFC 1628)
    ("1.3.6.1.2.1.33",     "UPS"),
    # Entity MIB (hardware inventory)
    ("1.3.6.1.2.1.47.1.1", "Hardware Inventory"),
    # Vendor enterprise (prvih 20 OID-jev)
    ("1.3.6.1.4.1",        "Vendor Specific"),
]


# ─────────────────────────────────────────────
# SNMP helpers
# ─────────────────────────────────────────────

async def snmp_get(engine: SnmpEngine, ip: str, community: str,
                   oid: str, version: str = "2c") -> Optional[str]:
    """Enostaven SNMP GET — vrne string vrednost ali None."""
    try:
        transport = await UdpTransportTarget.create(
            (ip, 161), timeout=3, retries=1
        )
        err, err_st, _, vbs = await get_cmd(
            engine,
            CommunityData(community, mpModel=0 if version == "1" else 1),
            transport, ContextData(),
            ObjectType(ObjectIdentity(oid))
        )
        if err or (err_st and int(err_st) != 0):
            return None
        for _, val in vbs:
            v = str(val)
            if "No Such" in v or "noSuch" in v:
                return None
            return v
    except Exception as e:
        log.debug(f"SNMP GET {ip} {oid}: {e}")
    return None


async def snmp_walk_limited(engine: SnmpEngine, ip: str, community: str,
                             base_oid: str, version: str = "2c",
                             max_rows: int = 50) -> list[dict]:
    """
    SNMP WALK z omejitvijo vrstic — za wizard discovery.
    Vrne seznam {oid, value, value_type}
    """
    results = []
    current_oid = base_oid

    try:
        for _ in range(max_rows):
            transport = await UdpTransportTarget.create(
                (ip, 161), timeout=3, retries=0
            )
            err, _, _, vbs = await next_cmd(
                engine,
                CommunityData(community, mpModel=0 if version == "1" else 1),
                transport, ContextData(),
                ObjectType(ObjectIdentity(current_oid))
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

                # Določi tip vrednosti
                value_type = "string"
                try:
                    float_val = float(v)
                    value_type = "counter" if float_val > 1000000 else "numeric"
                except (ValueError, TypeError):
                    pass

                results.append({
                    "oid": oid_str,
                    "value": v,
                    "value_type": value_type,
                })
                current_oid = oid_str
            if stop:
                break
    except Exception as e:
        log.debug(f"WALK {ip} {base_oid}: {e}")

    return results


# ─────────────────────────────────────────────
# VENDOR DETECTION
# ─────────────────────────────────────────────

def extract_enterprise_oid(sys_object_id: str) -> str:
    """
    Iz sysObjectID izvleče enterprise OID prefix.
    Primer: .1.3.6.1.4.1.232.9.4.10  → 1.3.6.1.4.1.232.9.4
            .1.3.6.1.4.1.9.1.1045    → 1.3.6.1.4.1.9.1
    """
    # Odstrani leading dot
    oid = sys_object_id.lstrip(".")

    # Vzemi enterprise del (za 1.3.6.1.4.1.)
    enterprise_prefix = "1.3.6.1.4.1."
    if not oid.startswith(enterprise_prefix):
        return oid

    rest = oid[len(enterprise_prefix):]
    parts = rest.split(".")

    # Vrni do 3 nivojev globine za natančnejši match
    # npr. 232.9.4 za iLO, 9.1 za Cisco router
    for depth in [3, 2, 1]:
        if len(parts) >= depth:
            prefix = enterprise_prefix + ".".join(parts[:depth])
            return prefix

    return oid


async def find_vendor_profile(pool: asyncpg.Pool,
                               sys_object_id: str) -> Optional[dict]:
    """
    Poišči vendor profil v DB na osnovi sysObjectID.
    Poskusi z daljšim prefixom najprej, nato krajšim (most-specific first).
    """
    oid = sys_object_id.lstrip(".")
    enterprise_prefix = "1.3.6.1.4.1."

    if not oid.startswith(enterprise_prefix):
        return None

    rest = oid[len(enterprise_prefix):]
    parts = rest.split(".")

    async with pool.acquire() as conn:
        # Poskusi z 3, 2, 1 nivojem globine
        for depth in [3, 2, 1]:
            if len(parts) >= depth:
                prefix = enterprise_prefix + ".".join(parts[:depth])
                row = await conn.fetchrow(
                    "SELECT * FROM vendor_profiles WHERE oid_prefix = $1",
                    prefix
                )
                if row:
                    return dict(row)
    return None


# ─────────────────────────────────────────────
# GLAVNA DISCOVERY FUNKCIJA
# ─────────────────────────────────────────────

async def discover_device(pool: asyncpg.Pool, device_id: int,
                           engine: SnmpEngine) -> dict:
    """
    Glavna discovery funkcija — kliče jo API ob dodajanju naprave.

    Vrne:
    {
        "status": "known" | "unknown" | "unreachable",
        "sys_info": { sysDescr, sysObjectID, sysName, ... },
        "vendor_profile": { vendor, os_name, device_type, ... } | None,
        "auto_applied": int,   # število avtomatsko dodanih OID-jev
        "wizard_needed": bool,
        "discovered_oids": [...]  # za wizard prikaz
    }
    """
    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT id, name, ip_address, snmp_community, snmp_version "
            "FROM devices WHERE id = $1", device_id
        )

    if not device:
        return {"status": "error", "message": "Naprava ne obstaja"}

    ip        = str(device["ip_address"]).replace("/32", "")
    community = device["snmp_community"] or "public"
    version   = device["snmp_version"] or "2c"

    log.info(f"Discovery: {device['name']} ({ip})")

    # ── Korak 1: Pridobi osnovne sys informacije ──
    sys_info = {}
    for key, oid in SYS_OIDS.items():
        val = await snmp_get(engine, ip, community, oid, version)
        if val:
            sys_info[key] = val

    if not sys_info:
        log.warning(f"Discovery: {ip} ni dosegljiv")
        return {
            "status": "unreachable",
            "sys_info": {},
            "vendor_profile": None,
            "wizard_needed": False,
            "auto_applied": 0,
            "discovered_oids": []
        }

    # ── Korak 2: Posodobi devices tabelo z odkritimi podatki ──
    sys_name     = sys_info.get("sysName", "")
    sys_descr    = sys_info.get("sysDescr", "")
    sys_location = sys_info.get("sysLocation", "")

    async with pool.acquire() as conn:
        await conn.execute("""
            UPDATE devices SET
                model    = COALESCE(NULLIF(model, ''), $2),
                location = COALESCE(NULLIF(location, ''), $3),
                updated_at = now()
            WHERE id = $1
        """, device_id, sys_descr[:128] if sys_descr else None,
            sys_location[:256] if sys_location else None)

    # ── Korak 3: Poišči vendor profil ──
    sys_object_id  = sys_info.get("sysObjectID", "")
    vendor_profile = await find_vendor_profile(pool, sys_object_id)

    if vendor_profile:
        log.info(f"Discovery: {ip} → {vendor_profile['vendor']} "
                 f"({vendor_profile['os_name']})")

        # Posodobi vendor/device_type v devices tabeli
        async with pool.acquire() as conn:
            await conn.execute("""
                UPDATE devices SET
                    vendor      = $2,
                    device_type = COALESCE(NULLIF(device_type,''), $3),
                    updated_at  = now()
                WHERE id = $1
            """, device_id, vendor_profile["vendor"],
                vendor_profile["device_type"])

        # ── Korak 4: Avtomatsko dodaj OID template-e za ta vendor ──
        auto_applied = await apply_vendor_templates(
            pool, device_id, vendor_profile["os_name"]
        )

        return {
            "status": "known",
            "sys_info": sys_info,
            "vendor_profile": dict(vendor_profile),
            "auto_applied": auto_applied,
            "wizard_needed": False,
            "discovered_oids": []
        }

    else:
        log.info(f"Discovery: {ip} → neznan vendor, zaganjam wizard walk")

        # ── Korak 5: Wizard — walk po standardnih OID skupinah ──
        discovered = await wizard_walk(
            pool, device_id, engine, ip, community, version
        )

        return {
            "status": "unknown",
            "sys_info": sys_info,
            "vendor_profile": None,
            "auto_applied": 0,
            "wizard_needed": True,
            "discovered_oids": discovered
        }


# ─────────────────────────────────────────────
# VENDOR TEMPLATE APLIKACIJA
# ─────────────────────────────────────────────

async def apply_vendor_templates(pool: asyncpg.Pool,
                                  device_id: int,
                                  os_name: str) -> int:
    """
    Dodaj vse OID template-e za ta vendor v device_oids tabelo.
    Preskoci tiste ki so že dodani (ON CONFLICT DO NOTHING).
    Vrne število dodanih OID-jev.
    """
    async with pool.acquire() as conn:
        templates = await conn.fetch("""
            SELECT id FROM oid_templates
            WHERE vendor = $1
        """, os_name)

        if not templates:
            # Fallback: poskusi z generic
            templates = await conn.fetch("""
                SELECT id FROM oid_templates
                WHERE vendor = 'generic'
            """)

        count = 0
        for t in templates:
            result = await conn.execute("""
                INSERT INTO device_oids (device_id, oid_template_id, enabled)
                VALUES ($1, $2, TRUE)
                ON CONFLICT (device_id, oid_template_id) DO NOTHING
            """, device_id, t["id"])
            if result == "INSERT 0 1":
                count += 1

        log.info(f"apply_vendor_templates: {os_name} → {count} OID-jev dodanih")
        return count


# ─────────────────────────────────────────────
# WIZARD WALK
# ─────────────────────────────────────────────

async def wizard_walk(pool: asyncpg.Pool, device_id: int,
                       engine: SnmpEngine, ip: str,
                       community: str, version: str) -> list[dict]:
    """
    Za neznane naprave: walk po standardnih OID skupinah.
    Rezultate shrani v discovered_oids tabelo.
    Vrne seznam za prikaz v Vue wizard komponenti.
    """
    all_discovered = []

    for base_oid, category in WIZARD_WALK_OIDS:
        rows = await snmp_walk_limited(
            engine, ip, community, base_oid, version,
            max_rows=30 if "Vendor" in category else 20
        )

        for row in rows:
            row["category"] = category
            all_discovered.append(row)

    # Shrani v discovered_oids tabelo
    if all_discovered:
        async with pool.acquire() as conn:
            # Počisti stare rezultate za to napravo
            await conn.execute(
                "DELETE FROM discovered_oids WHERE device_id = $1",
                device_id
            )
            # Vstavi nove
            await conn.executemany("""
                INSERT INTO discovered_oids
                    (device_id, oid, sample_value, value_type)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (device_id, oid) DO UPDATE
                    SET sample_value = EXCLUDED.sample_value,
                        value_type   = EXCLUDED.value_type
            """, [
                (device_id, r["oid"], str(r["value"])[:256], r["value_type"])
                for r in all_discovered
            ])

    log.info(f"Wizard walk {ip}: {len(all_discovered)} OID-jev najdenih")
    return all_discovered


# ─────────────────────────────────────────────
# WIZARD POTRDITEV — uporabnik izbere OID-je
# ─────────────────────────────────────────────

async def wizard_confirm(pool: asyncpg.Pool, device_id: int,
                          selections: list[dict]) -> int:
    """
    Ko uporabnik v Vue wizard-u potrdi izbiro OID-jev,
    jih dodamo v device_oids in oid_templates tabele.

    selections = [
        {
            "oid": "1.3.6.1.4.1.xxxx",
            "metric_name": "cpu_temp",
            "unit": "°C",
            "category_id": 2,
            "is_table": false
        },
        ...
    ]
    """
    added = 0
    async with pool.acquire() as conn:
        for sel in selections:
            # Ustvari nov oid_template za ta OID
            template_id = await conn.fetchval("""
                INSERT INTO oid_templates
                    (name, oid, unit, vendor, is_table, multiplier)
                VALUES ($1, $2, $3, 'custom', $4, 1.0)
                ON CONFLICT DO NOTHING
                RETURNING id
            """,
                sel.get("metric_name", sel["oid"]),
                sel["oid"],
                sel.get("unit", ""),
                sel.get("is_table", False)
            )

            if not template_id:
                # Template že obstaja — pridobi id
                template_id = await conn.fetchval(
                    "SELECT id FROM oid_templates WHERE oid = $1",
                    sel["oid"]
                )

            if template_id:
                await conn.execute("""
                    INSERT INTO device_oids
                        (device_id, oid_template_id, enabled)
                    VALUES ($1, $2, TRUE)
                    ON CONFLICT (device_id, oid_template_id) DO NOTHING
                """, device_id, template_id)
                added += 1

        # Označi izbrane OID-je v discovered_oids
        oids = [s["oid"] for s in selections]
        await conn.execute("""
            UPDATE discovered_oids
            SET selected = TRUE,
                metric_name = subq.metric_name
            FROM (
                SELECT unnest($1::text[]) as oid,
                       unnest($2::text[]) as metric_name
            ) subq
            WHERE discovered_oids.device_id = $3
              AND discovered_oids.oid = subq.oid
        """, oids,
             [s.get("metric_name", s["oid"]) for s in selections],
             device_id)

    log.info(f"Wizard confirm device {device_id}: {added} OID-jev dodanih")
    return added


# ─────────────────────────────────────────────
# TEST (standalone zagon)
# ─────────────────────────────────────────────

async def test_discovery(ip: str, community: str = "public"):
    """Testni zagon brez DB — samo izpiše sys info in vendor."""
    engine = SnmpEngine()
    log.info(f"Test discovery: {ip}")

    sys_info = {}
    for key, oid in SYS_OIDS.items():
        val = await snmp_get(engine, ip, community, oid)
        if val:
            sys_info[key] = val
            log.info(f"  {key}: {val}")

    sys_object_id = sys_info.get("sysObjectID", "")
    if sys_object_id:
        prefix = extract_enterprise_oid(sys_object_id)
        log.info(f"  Enterprise prefix: {prefix}")

    return sys_info


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [DISCOVERY] %(message)s")
    ip = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    comm = sys.argv[2] if len(sys.argv) > 2 else "public"
    asyncio.run(test_discovery(ip, comm))

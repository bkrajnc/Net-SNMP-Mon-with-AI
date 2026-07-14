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
Net-SNMPMon — discovery.py
Auto-detection of devices via SNMP + wizard logic for unknown devices
"""

import asyncio
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import asyncpg

# ── Paths ───────────────────────────────────────────────────────────────────
PROFILES_DIR = Path("/app/vendor_profiles")
CUSTOM_DIR = PROFILES_DIR / "custom"
CUSTOM_DIR.mkdir(parents=True, exist_ok=True)

# ── Standard MIB OIDs for basic discovery ────────────────────────────────────
BASE_OIDS = {
    "sysDescr":      "1.3.6.1.2.1.1.1.0",
    "sysObjectID":   "1.3.6.1.2.1.1.2.0",
    "sysName":       "1.3.6.1.2.1.1.5.0",
    "sysContact":    "1.3.6.1.2.1.1.4.0",
    "sysLocation":   "1.3.6.1.2.1.1.6.0",
    "sysUpTime":     "1.3.6.1.2.1.1.3.0",
}

# ── Vendor OID prefixes for auto-detection ───────────────────────────────────
VENDOR_OID_MAP = {
    "1.3.6.1.4.1.232":   "hp_ilo4",      # HPE / Compaq
    "1.3.6.1.4.1.11":    "hp_generic",   # HP Enterprise
    "1.3.6.1.4.1.9":     "cisco_ios",    # Cisco
    "1.3.6.1.4.1.14988": "mikrotik",     # MikroTik
    "1.3.6.1.4.1.318":   "apc_ups",      # APC by Schneider
    "1.3.6.1.4.1.6876":  "vmware",       # VMware
    "1.3.6.1.4.1.2636":  "juniper",      # Juniper
    "1.3.6.1.4.1.3375":  "f5",           # F5
    "1.3.6.1.4.1.25461": "paloalto",     # Palo Alto
    "1.3.6.1.4.1.8072":  "net_snmp",     # Net-SNMP (Linux)
    "1.3.6.1.4.1.1916":  "extreme_xos",  # Extreme Networks
    "1.3.6.1.4.1.41112": "ubiquiti_uap", # Ubiquiti UAP
    "1.3.6.1.4.1.10002": "ubiquiti_uap", # Ubiquiti alt OID
}

# ── Categories for wizard display ────────────────────────────────────────────
CATEGORY_KEYWORDS = {
    "temperature": ["temp", "thermal", "celsius", "heat"],
    "fans":        ["fan", "cooling", "rpm", "airflow"],
    "power":       ["psu", "power", "voltage", "watt", "ampere", "ups"],
    "cpu":         ["cpu", "processor", "utilization", "load"],
    "memory":      ["mem", "ram", "memory", "buffer"],
    "disk":        ["disk", "storage", "hdd", "ssd", "filesystem"],
    "network":     ["interface", "traffic", "bytes", "packets", "octets", "port"],
    "health":      ["health", "status", "state", "alarm", "fault"],
    "uptime":      ["uptime", "sysup"],
}


# ════════════════════════════════════════════════════════════════════════════════
# SNMP helpers
# ════════════════════════════════════════════════════════════════════════════════

def _snmp_get(host: str, community: str, oid: str, version: str = "2c") -> str | None:
    """Synchronous snmpget — returns value as string or None."""
    try:
        result = subprocess.run(
            ["snmpget", "-v", version, "-c", community,
             "-OvQ", "-t", "3", "-r", "1", host, oid],
            capture_output=True, text=True, timeout=5
        )
        val = result.stdout.strip()
        return val if val and "No Such" not in val and "Timeout" not in val else None
    except Exception:
        return None


def _snmp_walk(host: str, community: str, base_oid: str,
               version: str = "2c", max_oids: int = 500) -> list[dict]:
    """
    Executes snmpwalk and returns a list of {oid, name, value} dicts.
    Limited to max_oids results to prevent timeout on large devices.
    """
    results: list[dict] = []
    try:
        proc = subprocess.run(
            ["snmpwalk", "-v", version, "-c", community,
             "-OenQ", "-t", "5", "-r", "1", host, base_oid],
            capture_output=True, text=True, timeout=60
        )
        for line in proc.stdout.splitlines()[:max_oids]:
            # Format: OID = value  or  OID = "value"
            if " = " not in line:
                continue
            parts = line.split(" = ", 1)
            raw_oid = parts[0].strip().lstrip(".")
            raw_val = parts[1].strip()
            # Clean value (strip type prefix: STRING:, INTEGER:, ...)
            val = re.sub(r'^[A-Z0-9-]+:\s*', '', raw_val).strip('"')
            results.append({"oid": raw_oid, "value": val})

        if len(results) == max_oids:
            results.append({
                "oid": "__truncated__",
                "value": f"Results limited to {max_oids} — use custom OID range"
            })
    except subprocess.TimeoutExpired:
        pass
    return results


def _guess_category(oid: str, value: str) -> str:
    """Try to determine the OID category from the OID string and value."""
    combined = (oid + " " + value).lower()
    for cat, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in combined for kw in keywords):
            return cat
    return "other"


def _load_profile(profile_name: str) -> dict | None:
    """Load vendor profile from JSON file."""
    for search_dir in [PROFILES_DIR, CUSTOM_DIR]:
        p = search_dir / f"{profile_name}.json"
        if p.exists():
            try:
                return json.loads(p.read_text())
            except json.JSONDecodeError:
                return None
    return None


# ════════════════════════════════════════════════════════════════════════════════
# Main discovery logic
# ════════════════════════════════════════════════════════════════════════════════



async def _insert_tier2_oids_from_walk(
    pool: asyncpg.Pool,
    device_id: int,
    host: str,
    community: str,
    version: str,
    sysoid: str = "",
) -> int:
    """
    Full SNMP walk of device and insert ALL OIDs into device_oids as tier=2.
    These OIDs are collected for 24h and serve as a catalog for AI analysis.
    """
    import logging
    log = logging.getLogger(__name__)

    # Walk subtrees
    WALK_BASES = [
        ("1.3.6.1.2.1", 500),      # MIB-2 (interfaces, system, ip, tcp...)
        ("1.3.6.1.4.1", 300),      # Enterprise OID-i
    ]

    # If we know the vendor enterprise OID, walk directly to it
    if sysoid:
        clean = sysoid.replace("iso.", "1.").lstrip(".")
        parts = clean.split(".")
        if len(parts) >= 7 and parts[4] == "1":
            vendor_base = ".".join(parts[:7])
            WALK_BASES.append((vendor_base, 500))
            log.info(f"  Tier2 walk: adding vendor OID {vendor_base}")

    all_oids = {}  # oid -> value (deduplicated)
    loop = asyncio.get_event_loop()

    for base, max_oids in WALK_BASES:
        try:
            results = await loop.run_in_executor(
                None,
                lambda b=base, m=max_oids: _snmp_walk(host, community, b, version, m)
            )
            for r in results:
                if r.get("oid") == "__truncated__":
                    continue
                oid = r["oid"]
                if oid not in all_oids:
                    all_oids[oid] = str(r["value"])[:200]
        except Exception as e:
            log.warning(f"  Tier2 walk {base} error: {e}")

    log.info(f"  Tier2 walk: total {len(all_oids)} unique OIDs")

    if not all_oids:
        return 0

    inserted = 0
    async with pool.acquire() as conn:
        for oid, value in all_oids.items():
            try:
                # Create or find oid_template
                tmpl_id = await conn.fetchval("""
                    INSERT INTO oid_templates (name, oid, vendor, unit, description, is_table, multiplier)
                    VALUES ($1, $2, 'generic', '', $3, false, 1.0)
                    ON CONFLICT (oid) DO UPDATE SET oid=EXCLUDED.oid
                    RETURNING id
                """, oid, oid, f"Auto-discovered: {value[:50]}")

                if tmpl_id:
                    await conn.execute("""
                        INSERT INTO device_oids (device_id, oid_template_id, enabled, tier)
                        VALUES ($1, $2, true, 2)
                        ON CONFLICT (device_id, oid_template_id) DO UPDATE
                            SET tier = LEAST(device_oids.tier, EXCLUDED.tier)
                    """, device_id, tmpl_id)
                    inserted += 1
            except Exception as e:
                log.debug(f"  Tier2 insert {oid}: {e}")
                continue

    log.info(f"  Tier2: {inserted} OIDs inserted into device_oids")
    return inserted

async def discover_device(
    pool: asyncpg.Pool,
    device_id: int,
) -> dict[str, Any]:
    """
    Glavna funkcija za discovery naprave.
    
    Vrne:
        {
            "status": "profile_found" | "wizard_needed" | "unreachable",
            "device_id": int,
            "vendor_info": {...},          # iz SNMP base OID-jev
            "profile": {...} | None,        # iz vendor_profiles/*.json
            "discovery_oids": [...],        # for wizard (only if wizard_needed)
            "oids_inserted": int,           # koliko OID-jev dodano v device_oids
        }
    """
    # Fetch device data from DB
    async with pool.acquire() as conn:
        device = await conn.fetchrow(
            "SELECT id, name, ip_address, snmp_community, snmp_version, "
            "       vendor_profile, vendor, device_type "
            "FROM devices WHERE id = $1",
            device_id
        )

    if not device:
        return {"status": "not_found", "device_id": device_id}

    host = device["ip_address"] or device["name"]
    community = device["snmp_community"] or "public"
    version = device["snmp_version"] or "2c"

    # ── Step 1: Fetch base OIDs ───────────────────────────────────────────────
    vendor_info: dict[str, str] = {}
    host = str(host).replace('/32', '')
    import sys; print(f"DEBUG discover: host={host!r} community={community!r} version={version!r}", file=sys.stderr, flush=True)
    for key, oid in BASE_OIDS.items():
        val = await asyncio.get_event_loop().run_in_executor(
            None, _snmp_get, host, community, oid, version
        )
        if val:
            vendor_info[key] = val

    if not vendor_info:
        # Device unreachable
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE devices SET discovery_status = 'unreachable' WHERE id = $1",
                device_id
            )
        return {"status": "unreachable", "device_id": device_id, "vendor_info": {}}

    # ── Step 2: Determine vendor profile ─────────────────────────────────────
    sys_object_id = vendor_info.get("sysObjectID", "")
    detected_profile_name: str | None = None

    # Check existing profile in DB
    if device["vendor_profile"]:
        detected_profile_name = device["vendor_profile"]
    else:
        # Auto-detect from sysObjectID
        # Normalization: iso.3.6.1... -> 1.3.6.1...
        normalized_oid = sys_object_id.replace("iso.", "1.")
        for prefix, profile_name in VENDOR_OID_MAP.items():
            if normalized_oid.startswith(prefix) or normalized_oid.startswith("." + prefix):
                detected_profile_name = profile_name
                break

    # ── Step 3: Load profile ─────────────────────────────────────────────────
    profile: dict | None = None
    if detected_profile_name:
        profile = _load_profile(detected_profile_name)

    # ── Step 4: Insert OIDs from profile into device_oids ────────────────────
    oids_inserted = 0
    if profile:
        oids_inserted = await _insert_profile_oids(pool, device_id, profile)
        status = "profile_found"
        discovery_oids = []
    else:
        # Wizard needed — do targeted walk
        status = "wizard_needed"
        raw_walks = await asyncio.get_event_loop().run_in_executor(
            None, _snmp_walk, host, community, "1.3.6.1.4.1", version, 300
        )
        discovery_oids = [
            {
                "oid": item["oid"],
                "value": item["value"],
                "category": _guess_category(item["oid"], item["value"]),
                "selected": False,
            }
            for item in raw_walks
            if item["oid"] != "__truncated__"
        ]
        # Save to discovery_results table
        await _save_discovery_results(pool, device_id, discovery_oids)

    # ── Step 5: Update status in DB ──────────────────────────────────────────
    async with pool.acquire() as conn:
        await conn.execute(
            """UPDATE devices 
               SET discovery_status    = $1,
                   vendor_profile      = $2,
                   last_discovered     = NOW(),
                   vendor              = COALESCE(vendor, $3),
                   device_type         = COALESCE(device_type, $4)
               WHERE id = $5""",
            status,
            detected_profile_name or device["vendor_profile"],
            profile.get("vendor") if profile else None,
            profile.get("device_type") if profile else None,
            device_id,
        )

    # ── Step 6: Full walk → tier=2 catalog ───────────────────────────────────
    sysoid_val = vendor_info.get("sysObjectID", "")
    tier2_inserted = await _insert_tier2_oids_from_walk(
        pool, device_id, host, community, version, sysoid_val
    )

    return {
        "status": status,
        "device_id": device_id,
        "vendor_info": vendor_info,
        "profile": profile,
        "profile_name": detected_profile_name,
        "discovery_oids": discovery_oids,
        "oids_inserted": oids_inserted,
        "tier2_inserted": tier2_inserted,
    }


async def _insert_profile_oids(
    pool: asyncpg.Pool,
    device_id: int,
    profile: dict,
) -> int:
    """
    Inserts OIDs from vendor profile into device_oids table.
    Skips OIDs already present (ON CONFLICT DO NOTHING).
    Returns the number of inserted OIDs.
    """
    polls: list[dict] = profile.get("oids", profile.get("polls", []))
    if not polls:
        return 0

    inserted = 0
    async with pool.acquire() as conn:
        for poll in polls:
            try:
                oid_val  = poll.get("oid", "")
                oid_name = poll.get("name", poll.get("label", oid_val))
                unit     = poll.get("unit", "")
                is_table = poll.get("is_table", False)
                desc     = poll.get("description", "")
                vendor   = profile.get("vendor", "generic")
                if not oid_val:
                    continue
                tmpl_id = await conn.fetchval("""
                    INSERT INTO oid_templates (name, oid, vendor, unit, description, is_table, multiplier)
                    VALUES ($1, $2, $3, $4, $5, $6, 1.0)
                    ON CONFLICT (oid) DO UPDATE SET
                        name=EXCLUDED.name, unit=EXCLUDED.unit,
                        description=EXCLUDED.description
                    RETURNING id
                """, oid_name, oid_val, vendor, unit, desc, is_table)
                if tmpl_id:
                    await conn.execute("""
                        INSERT INTO device_oids (device_id, oid_template_id, enabled, tier)
                        VALUES ($1, $2, true, 1)
                        ON CONFLICT (device_id, oid_template_id) DO NOTHING
                    """, device_id, tmpl_id)
                    inserted += 1
            except Exception:
                continue
    return inserted


async def _save_discovery_results(
    pool: asyncpg.Pool,
    device_id: int,
    oids: list[dict],
) -> None:
    """Save raw discovery results to discovery_results table."""
    async with pool.acquire() as conn:
        # Clear old results for this device
        await conn.execute(
            "DELETE FROM discovery_results WHERE device_id = $1", device_id
        )
        # Insert new ones
        await conn.executemany(
            """INSERT INTO discovery_results 
                   (device_id, oid, raw_value, category, selected)
               VALUES ($1, $2, $3, $4, FALSE)""",
            [
                (device_id, item["oid"], item["value"], item["category"])
                for item in oids
            ],
        )


async def apply_wizard_selection(
    pool: asyncpg.Pool,
    device_id: int,
    selected_oids: list[dict],
    save_as_profile: str | None = None,
) -> dict[str, Any]:
    """
    Apply wizard selection — insert selected OIDs into device_oids.
    Optionally save as a new vendor profile in custom/.

    selected_oids format:
        [{"oid": "...", "label": "...", "unit": "...", "category": "..."}, ...]
    """
    inserted = 0
    async with pool.acquire() as conn:
        for item in selected_oids:
            try:
                await conn.execute(
                    """INSERT INTO device_oids 
                           (device_id, oid, label, unit, category, enabled)
                       VALUES ($1, $2, $3, $4, $5, TRUE)
                       ON CONFLICT (device_id, oid) DO UPDATE
                           SET label    = EXCLUDED.label,
                               unit     = EXCLUDED.unit,
                               category = EXCLUDED.category,
                               enabled  = TRUE""",
                    device_id,
                    item["oid"],
                    item.get("label", item["oid"]),
                    item.get("unit", ""),
                    item.get("category", "other"),
                )
                inserted += 1
            except Exception:
                continue

        # Update discovery_results.selected
        await conn.execute(
            "UPDATE discovery_results SET selected = FALSE WHERE device_id = $1",
            device_id
        )
        selected_oid_list = [item["oid"] for item in selected_oids]
        if selected_oid_list:
            await conn.execute(
                "UPDATE discovery_results SET selected = TRUE "
                "WHERE device_id = $1 AND oid = ANY($2::text[])",
                device_id, selected_oid_list
            )

        # Update discovery status
        await conn.execute(
            "UPDATE devices SET discovery_status = 'completed' WHERE id = $1",
            device_id
        )

    # Opcijsko shrani kot custom profil
    if save_as_profile:
        profile_data = {
            "vendor": "Custom",
            "model": save_as_profile,
            "device_type": "unknown",
            "polls": [
                {
                    "name": item.get("label", item["oid"]).lower().replace(" ", "_"),
                    "label": item.get("label", item["oid"]),
                    "oid": item["oid"],
                    "unit": item.get("unit", ""),
                    "category": item.get("category", "other"),
                }
                for item in selected_oids
            ]
        }
        profile_path = CUSTOM_DIR / f"{save_as_profile.lower().replace(' ', '_')}.json"
        profile_path.write_text(json.dumps(profile_data, indent=2, ensure_ascii=False))

    return {
        "status": "completed",
        "device_id": device_id,
        "oids_inserted": inserted,
        "profile_saved": save_as_profile,
    }


async def get_discovery_results(
    pool: asyncpg.Pool,
    device_id: int,
) -> list[dict]:
    """Return saved discovery results for wizard display."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT oid, oid_name, raw_value, category, selected, discovered_at
               FROM discovery_results 
               WHERE device_id = $1
               ORDER BY category, oid""",
            device_id
        )
    return [dict(r) for r in rows]


# ════════════════════════════════════════════════════════════════════════════════
# Compatibility stubs — required by main.py imports
# ════════════════════════════════════════════════════════════════════════════════

SYS_OIDS = BASE_OIDS


def snmp_get(host: str, community: str, oid: str, version: str = "2c") -> str | None:
    """Sync snmp_get — wrapper around existing _snmp_get function."""
    return _snmp_get(host, community, oid, version)


async def find_vendor_profile(pool, sys_object_id: str) -> dict | None:
    """Find vendor profile based on sysObjectID."""
    detected = None
    for prefix, profile_name in VENDOR_OID_MAP.items():
        if sys_object_id.startswith(prefix) or sys_object_id.startswith("." + prefix):
            detected = profile_name
            break
    if not detected:
        try:
            async with pool.acquire() as conn:
                row = await conn.fetchrow(
                    """SELECT vendor, os_name, device_type, icon_name
                       FROM vendor_profiles
                       WHERE $1 LIKE oid_prefix || '%'
                       ORDER BY length(oid_prefix) DESC LIMIT 1""",
                    sys_object_id
                )
                if row:
                    return dict(row)
        except Exception:
            pass
        return None
    return _load_profile(detected)


async def apply_vendor_templates(pool, device_id: int, profile: dict) -> int:
    """Alias for _insert_profile_oids."""
    return await _insert_profile_oids(pool, device_id, profile)


async def wizard_confirm(pool, device_id: int, selections: list[dict]) -> int:
    """Confirm OID selection from wizard."""
    if not selections:
        return 0
    normalized = [
        {
            "oid":      item.get("oid", ""),
            "label":    item.get("metric_name") or item.get("label") or item.get("oid", ""),
            "unit":     item.get("unit", ""),
            "category": item.get("category", "other"),
        }
        for item in selections if item.get("oid")
    ]
    result = await apply_wizard_selection(pool, device_id, normalized)
    return result.get("oids_inserted", 0)

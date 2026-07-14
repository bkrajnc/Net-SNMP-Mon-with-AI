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
Net-SNMPMon — AI SVG Generator
Kliče Claude API z detajlnim promptom za realistično sliko naprave.
Claude pozna fizični izgled naprav iz dokumentacije.
"""

DEVICE_KNOWLEDGE = {
    "ubiquiti": {
        "usg": {
            "chassis_color": "#d4d4d4",  # srebrna/bela
            "width": 800, "height": 100,
            "description": """Ubiquiti UniFi Security Gateway (USG):
- 1U rack mount, srebrna/bela šasija
- LEVO: modra LED, USB port, SFP WAN port (manjši)  
- CENTER: 4x RJ45 porti (WAN1, WAN2, LAN1, LAN2) s posameznimi LED-i
- DESNO: 2x SFP uplink porta, reset gumb, power LED
- Ubiquiti logo in "UniFi" napis"""
        },
        "default": {
            "chassis_color": "#e8e8e8",
            "description": "Ubiquiti naprava, srebrna šasija, oranžni akcenti"
        }
    },
    "extreme": {
        "x440": {
            "chassis_color": "#1a1a1a",
            "description": """Extreme Networks X440-24t:
- 1U rack mount, ČRNA šasija
- 24x RJ45 gigabit porti v DVEH VRSTAH po 12
- Vsak port ima 2 LED (link + activity)
- DESNO: 4x SFP uplink porti
- LED panel levo: PWR (zelena), SYS (zelena), MGMT
- Vijolični Extreme Networks logo"""
        }
    },
    "cisco": {
        "default": {
            "chassis_color": "#2a2a2a",
            "description": "Cisco naprava, temna šasija, modri Cisco logo"
        }
    },
    "mikrotik": {
        "default": {
            "chassis_color": "#f0f0f0",
            "description": "MikroTik naprava, bela/siva šasija, rdeči akcenti"
        }
    }
}


def get_device_knowledge(vendor: str, model: str) -> dict:
    vendor_lower = vendor.lower()
    model_lower  = model.lower()
    
    vendor_data = DEVICE_KNOWLEDGE.get(vendor_lower, {})
    
    # Poiščemo model match
    for key, data in vendor_data.items():
        if key != "default" and key in model_lower:
            return data
    
    return vendor_data.get("default", {
        "chassis_color": "#1a1a1a",
        "description": f"{vendor} {model} network device"
    })


def build_svg_prompt(vendor: str, model: str, device_type: str,
                     phys_port_count: int, sys_descr: str) -> str:
    
    knowledge = get_device_knowledge(vendor, model)
    chassis_color = knowledge.get("chassis_color", "#1a1a1a")
    device_desc   = knowledge.get("description", "")
    
    return f"""Nariši FOTOREALISTIČNI SVG prikaz omrežne naprave — pogled od spredaj (front panel):

NAPRAVA: {vendor} {model}
TIP: {device_type}
FIZIČNI PORTI: {phys_port_count}
OPIS: {sys_descr[:120]}

ZNANJE O NAPRAVI:
{device_desc}

TEHNIČNE ZAHTEVE SVG:
- viewBox="0 0 800 100" — OBVEZNO
- Ozadje: TRANSPARENTNO
- Šasija: barva {chassis_color}
- Stil: realen front-panel pogled, kot fotografija naprave

ELEMENTI (nariši VSE):
1. Rack mount ears levo in desno — srebrni pravokotniki z luknjami za vijake
2. Šasija — glavni pravokotnik z ustrezno barvo in gradientom za globino
3. Vendor logo — prepoznavno, na pravem mestu
4. Status LED-i — PWR zelena, SYS barva vendorja
5. Fizični porti — natančno število ({phys_port_count}), realistični RJ45 konektorji
   - Zunanji okvir, plastičen vtičnik, 8 zlatih kontaktov, LED status
6. SFP/uplink porti — večji, drugačen izgled
7. Console/management port
8. Napajalni konektor desno

SVG DETAJLI ZA PROFESSIONAL IZGLED:
- Uporabi linearGradient za šasijo (zgoraj svetlejša, spodaj temnejša)  
- Drop shadow filter za globino
- Metaličen efekt za rack ears
- LED-i morajo "žareti" (feGaussianBlur filter)
- Porti morajo biti enakomerno razporejeni

VRNI SAMO SVG KODO — začni z <svg in končaj z </svg>
Brez razlage, brez markdown."""

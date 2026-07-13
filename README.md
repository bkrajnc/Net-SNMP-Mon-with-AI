<img width="1368" height="887" alt="Net-SNMP-Mon_dashboard" src="https://github.com/user-attachments/assets/69d3222f-e2ae-4d7a-9494-5ec652991238" />

# Net-SNMPMon
Network monitoring system — SNMP polling, Syslog server, REST API, AI-assisted analysis and Vue 3 dashboard.

---

## 📋 Table of Contents
- [Support this Project](#support-this-project)
- [Requirements](#requirements)
- [Install Docker](#install-docker)
- [Network Configuration](#network-configuration)
- [Installation](#installation)
- [First Login](#first-login)
- [Firewall](#firewall)
- [Stack](#stack)
- [Upgrade](#upgrade)
- [API Endpoints](#api-endpoints)
- [Troubleshooting](#troubleshooting)

---

## Support this Project

Net-SNMPMon is free and open-source software, released under the **GPL-3.0** license. It's developed and maintained independently — if it's useful to you, consider supporting its continued development.

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-yellow?logo=buy-me-a-coffee&logoColor=white)](https://buymeacoffee.com/bkrajnc)
[![GitHub Sponsors](https://img.shields.io/badge/GitHub%20Sponsors-sponsor-ea4aaa?logo=github-sponsors&logoColor=white)](https://github.com/sponsors/bkrajnc)

### Professional Support

Need something beyond the community edition? Custom SNMP OID profiles for your specific hardware, deployment assistance, or general setup help are available on request.

Contact: **boris.krajnc@gmail.com**

---

## Requirements

### Hardware (minimum / recommended)
| Resource | Minimum | Recommended |
|---|---|---|
| CPU | 4 cores | 8+ cores |
| RAM | 8 GB | 32 GB |
| Disk | 50 GB | 500 GB |
| Network | 100 Mbit | 1 Gbit |

> 💡 Disk size depends on how many devices you monitor and retention settings.
> Monitoring 10 devices with default settings uses ~5 GB/month.

### Software
- **Ubuntu 24.04 LTS** (recommended)
- **Docker** 24.0+ and **Docker Compose** v2
- Open ports: **3000/TCP** (Web UI), **514/UDP** (Syslog), **1514/TCP** (Syslog TCP)

---
## Install Docker

Fresh Ubuntu 24.04 — copy and paste the entire block:

```bash
# Remove old versions if any
sudo apt remove -y docker docker-engine docker.io containerd runc 2>/dev/null

# Install dependencies
sudo apt update
sudo apt install -y ca-certificates curl gnupg lsb-release

# Add Docker GPG key
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
  sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# Add Docker repository
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Install Docker
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Allow current user to run Docker without sudo
sudo usermod -aG docker $USER
newgrp docker

# Verify
docker --version
docker compose version
```

---

## Network Configuration

Net-SNMPMon works best with a **static IP address** so that monitored devices always know where to send syslog messages.

### Option A — Static IP (recommended for servers)

Edit the netplan configuration:
```bash
sudo nano /etc/netplan/00-installer-config.yaml
```

Replace with (adjust interface name and IPs to your network):
```yaml
network:
  version: 2
  ethernets:
    ens18:                        # your interface name (check with: ip link show)
      dhcp4: false
      addresses:
        - 192.168.1.100/24        # your desired static IP / subnet
      routes:
        - to: default
          via: 192.168.1.1        # your gateway
      nameservers:
        addresses: [8.8.8.8, 1.1.1.1]
```

Apply:
```bash
sudo netplan apply
ip addr show   # verify new IP
```

### Option B — DHCP with reserved address (simpler)

If your router supports DHCP reservations (most do):
1. Find the MAC address of your server: `ip link show | grep ether`
2. In your router admin panel → DHCP → Add reservation → enter MAC + desired IP
3. Reboot server: `sudo reboot`

> ⚠️ With DHCP, if the IP changes, syslog from devices will stop working until you reconfigure them.

---
## Installation

### 1. Clone the repository
```bash
cd ~
git clone https://github.com/bkrajnc/Net-SNMP-Mon-with-AI.git net-snmpmon
cd net-snmpmon
```

### 2. Configure environment
```bash
cp .env.example .env
nano .env
```

Edit these values in `.env`:
```bash
DB_PASSWORD=YourStrongPassword123!     # PostgreSQL password — change this!
SECRET_KEY=your-random-secret-key      # JWT secret — use a long random string
ADMIN_PASSWORD=YourAdminPassword123!   # Web UI admin password
```

> 💡 To generate a strong random secret key:
> ```bash
> openssl rand -hex 32
> ```

### 3. Start
```bash
docker compose up -d
```

First start takes 3-5 minutes — Docker downloads and builds all images.

### 4. Verify all containers are running
```bash
docker compose ps
```

Expected output — all containers should show **Up** or **healthy**:
NAME                      STATUS
net-snmpmon-db            Up (healthy)
net-snmpmon-poller        Up
net-snmpmon-syslog        Up
net-snmpmon-api           Up
net-snmpmon-frontend      Up

If any container shows **Exit** or **Restarting**:
```bash
docker compose logs <container-name>
# example:
docker compose logs net-snmpmon-api
```

---

## First Login

Open your browser and go to:
http://<your-server-ip>:3000

Default credentials:
- **Username:** `admin`
- **Password:** `Admin@2026!`

> ⚠️ Change the admin password immediately after first login: top right → Users → Edit

The **First Time Setup Wizard** will guide you through adding your first device.

---

## Firewall (optional but recommended)

If UFW is enabled on your server:
```bash
sudo ufw allow 3000/tcp    # Web UI
sudo ufw allow 514/udp     # Syslog UDP
sudo ufw allow 1514/tcp    # Syslog TCP
sudo ufw allow 22/tcp      # SSH — do not forget this!
sudo ufw enable
sudo ufw status
```

---
## Stack

| Container | Technology | Port |
|---|---|---|
| timescaledb | PostgreSQL 16 + TimescaleDB | 5432 (internal) |
| snmp-poller | Python 3.12 + pysnmp | internal |
| syslog-server | Python 3.12 asyncio | 514/UDP, 1514/TCP |
| api-backend | FastAPI + uvicorn | 8000 (internal) |
| frontend | Vue 3 + nginx | 3000 → 80 |
| ai-assistant | FastAPI + Anthropic SDK | 8100 (internal) |
| notification-service | FastAPI | 8200 (internal) |

---

## Upgrade

To update to the latest version:
```bash
cd ~/net-snmpmon
git pull origin main
docker compose build frontend
docker compose up -d frontend
```

> ✅ Your data (database, configuration) is never affected by upgrades.
> Only code files are updated.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/devices | Device list |
| GET | /api/metrics/{id} | SNMP metrics |
| GET | /api/syslog | Syslog events |
| GET | /api/alerts | Active alerts |
| GET | /api/topology | LLDP topology |
| WS | /ws/syslog | Live syslog stream |

---

## Troubleshooting

### Web UI not accessible
```bash
docker compose ps                         # check if frontend is running
docker compose logs net-snmpmon-frontend  # check for errors
sudo ufw status                           # check firewall
```

### No metrics collected
```bash
docker compose logs net-snmpmon-poller    # check poller logs
# Verify SNMP is reachable from server:
snmpwalk -v2c -c public <device-ip> 1.3.6.1.2.1.1.1.0
```

### No syslog messages received
```bash
docker compose logs net-snmpmon-syslog    # check syslog server
# Test from another Linux machine:
logger -n <server-ip> -P 514 --udp "Test message"
```

### Database disk full
```bash
df -h                                     # check disk usage
docker compose logs net-snmpmon-db        # check DB logs
# Reduce retention in Web UI: Settings → Retention
```

### Restart all services
```bash
docker compose restart
```

### Full reset (WARNING: deletes all data)
```bash
docker compose down -v    # removes all containers AND volumes
docker compose up -d      # fresh start
```

---

## Support

- GitHub Issues: https://github.com/bkrajnc/Net-SNMP-Mon-with-AI/issues

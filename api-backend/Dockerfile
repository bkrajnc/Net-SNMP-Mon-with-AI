FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    iputils-ping \
    snmp \
    libsnmp-base \
    curl \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /usr/share/snmp/mibs && \
    BASE="https://raw.githubusercontent.com/net-snmp/net-snmp/master/mibs" && \
    for mib in SNMPv2-SMI SNMPv2-TC SNMPv2-MIB IF-MIB IP-MIB TCP-MIB UDP-MIB HOST-RESOURCES-MIB HOST-RESOURCES-TYPES IANAifType-MIB INET-ADDRESS-MIB HCNUM-TC SNMP-FRAMEWORK-MIB SNMP-TARGET-MIB SNMP-NOTIFICATION-MIB SNMP-VIEW-BASED-ACM-MIB SNMP-COMMUNITY-MIB SNMP-USER-BASED-SM-MIB NOTIFICATION-LOG-MIB DISMAN-EVENT-MIB IP-FORWARD-MIB; do \
        curl -sf "$BASE/$mib.txt" -o "/usr/share/snmp/mibs/$mib.txt" 2>/dev/null || true; \
    done && \
    echo "mibs +ALL" > /etc/snmp/snmp.conf

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

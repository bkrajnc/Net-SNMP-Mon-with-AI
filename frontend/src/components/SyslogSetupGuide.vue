<template>
  <div class="ssg-wrap">

    <!-- Header -->
    <div class="ssg-header" @click="expanded = !expanded">
      <div class="ssg-header-left">
        <span class="ssg-icon">📋</span>
        <div>
          <h3 class="ssg-title">Syslog Setup Guide</h3>
          <p class="ssg-sub">How to configure devices to send logs to this server</p>
        </div>
      </div>
      <div class="ssg-header-right">
        <span class="ssg-server">📡 Syslog server: <code>{{ syslogServer }}</code> — UDP/514, TCP/1514</span>
        <span class="ssg-toggle">{{ expanded ? '▲' : '▼' }}</span>
      </div>
    </div>

    <div v-if="expanded" class="ssg-body">

      <!-- Intro -->
      <div class="ssg-intro">
        <div class="intro-tip">
          <span>💡</span>
          <div>
            <strong>Recommendation:</strong> Only enable syslog for events that matter.
            Sending all debug-level logs will flood the database and make it harder to find real issues.
            <strong>Severity 0–5 (Emergency to Notice)</strong> is a good starting point.
          </div>
        </div>
      </div>

      <!-- Vendor tabs -->
      <div class="vendor-tabs">
        <button v-for="v in vendors" :key="v.id"
                class="vtab" :class="{ active: activeVendor === v.id }"
                @click="activeVendor = v.id">
          {{ v.icon }} {{ v.name }}
        </button>
      </div>

      <!-- ══ CISCO ══ -->
      <div v-if="activeVendor === 'cisco'" class="vendor-content">
        <div class="vc-section">
          <div class="vc-title">1. Enable syslog and set server</div>
          <div class="vc-desc">Tell the router/switch where to send logs and at what severity level.</div>
          <div class="code-block">
            <div class="code-header">
              <span>Cisco IOS / IOS-XE — Global config</span>
              <button class="btn-copy" @click="copy(ciscoBasic)">📋 Copy</button>
            </div>
            <pre>{{ ciscoBasic }}</pre>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">2. Why these settings?</div>
          <div class="explain-grid">
            <div class="explain-row"><code>logging on</code><span>Enables syslog globally (may already be on)</span></div>
            <div class="explain-row"><code>logging host &lt;IP&gt;</code><span>Destination syslog server IP</span></div>
            <div class="explain-row"><code>logging trap notifications</code><span>Severity 5 and below — interface up/down, config changes, auth failures</span></div>
            <div class="explain-row"><code>logging facility local6</code><span>Facility tag — helps filter Cisco logs from others</span></div>
            <div class="explain-row"><code>logging source-interface</code><span>Ensures logs come from a stable IP (loopback), not a random interface</span></div>
            <div class="explain-row"><code>service timestamps</code><span>Adds precise timestamps to all log messages</span></div>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">3. What NOT to send</div>
          <div class="warn-list">
            <div class="warn-item">⚠️ Avoid <code>logging trap debugging</code> (severity 7) — generates thousands of entries per minute</div>
            <div class="warn-item">⚠️ Avoid <code>logging trap informational</code> (severity 6) on busy routers — OSPF/BGP hello messages flood the log</div>
            <div class="warn-item">✅ Stick to <code>notifications</code> (5) or <code>warnings</code> (4) for production devices</div>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">4. Verify</div>
          <div class="code-block">
            <div class="code-header"><span>Verify syslog config</span><button class="btn-copy" @click="copy(ciscoVerify)">📋 Copy</button></div>
            <pre>{{ ciscoVerify }}</pre>
          </div>
        </div>
      </div>

      <!-- ══ MIKROTIK ══ -->
      <div v-if="activeVendor === 'mikrotik'" class="vendor-content">
        <div class="vc-section">
          <div class="vc-title">1. Add remote syslog action</div>
          <div class="vc-desc">MikroTik uses "actions" and "rules" to control what gets logged and where.</div>
          <div class="code-block">
            <div class="code-header"><span>MikroTik RouterOS — Terminal</span><button class="btn-copy" @click="copy(mikrotikBasic)">📋 Copy</button></div>
            <pre>{{ mikrotikBasic }}</pre>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">2. Why these settings?</div>
          <div class="explain-grid">
            <div class="explain-row"><code>action add remote</code><span>Creates a syslog action that sends to external server</span></div>
            <div class="explain-row"><code>remote=&lt;IP&gt; remote-port=514</code><span>Your Net-SNMPMon server IP and standard syslog port</span></div>
            <div class="explain-row"><code>topics=warning,error,critical</code><span>Only send important events — avoids flooding with info/debug</span></div>
            <div class="explain-row"><code>topics=!firewall</code><span>Exclude firewall accept logs — these can be thousands per second on busy routers</span></div>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">3. What NOT to send</div>
          <div class="warn-list">
            <div class="warn-item">⚠️ Avoid topic <code>firewall</code> unless you specifically need it — each packet hit generates a log entry</div>
            <div class="warn-item">⚠️ Avoid topic <code>packet</code> and <code>raw</code> — extremely verbose</div>
            <div class="warn-item">✅ Topics <code>warning,error,critical,info</code> (without firewall/packet) is a good balance</div>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">4. Verify — Winbox or Terminal</div>
          <div class="code-block">
            <div class="code-header"><span>Check logging rules</span><button class="btn-copy" @click="copy(mikrotikVerify)">📋 Copy</button></div>
            <pre>{{ mikrotikVerify }}</pre>
          </div>
        </div>
      </div>

      <!-- ══ LINUX ══ -->
      <div v-if="activeVendor === 'linux'" class="vendor-content">
        <div class="vc-section">
          <div class="vc-title">1. Configure rsyslog (most common)</div>
          <div class="vc-desc">Edit <code>/etc/rsyslog.conf</code> or create <code>/etc/rsyslog.d/99-remote.conf</code></div>
          <div class="code-block">
            <div class="code-header"><span>/etc/rsyslog.d/99-netsnmpmon.conf</span><button class="btn-copy" @click="copy(linuxRsyslog)">📋 Copy</button></div>
            <pre>{{ linuxRsyslog }}</pre>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">2. Why these settings?</div>
          <div class="explain-grid">
            <div class="explain-row"><code>*.warning</code><span>Send all facilities at warning level and above</span></div>
            <div class="explain-row"><code>@&lt;IP&gt;:514</code><span>Single @ = UDP, double @@ = TCP (use TCP/1514 for reliability)</span></div>
            <div class="explain-row"><code>;RSYSLOG_SyslogProtocol23Format</code><span>RFC5424 format — includes structured data and proper timestamps</span></div>
            <div class="explain-row"><code>kern.none</code><span>Exclude kernel messages — very verbose on busy systems</span></div>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">3. syslog-ng alternative</div>
          <div class="code-block">
            <div class="code-header"><span>syslog-ng.conf snippet</span><button class="btn-copy" @click="copy(linuxSyslogng)">📋 Copy</button></div>
            <pre>{{ linuxSyslogng }}</pre>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">4. Apply and verify</div>
          <div class="code-block">
            <div class="code-header"><span>Restart and test</span><button class="btn-copy" @click="copy(linuxVerify)">📋 Copy</button></div>
            <pre>{{ linuxVerify }}</pre>
          </div>
        </div>
      </div>

      <!-- ══ WINDOWS ══ -->
      <div v-if="activeVendor === 'windows'" class="vendor-content">
        <div class="vc-section">
          <div class="vc-title">1. Windows has no built-in syslog — use NXLog CE (free)</div>
          <div class="vc-desc">Download: <a href="https://nxlog.co/products/nxlog-community-edition/download" target="_blank" class="ext-link">nxlog.co → Community Edition</a></div>
          <div class="code-block">
            <div class="code-header"><span>C:\Program Files\nxlog\conf\nxlog.conf</span><button class="btn-copy" @click="copy(windowsNxlog)">📋 Copy</button></div>
            <pre>{{ windowsNxlog }}</pre>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">2. Why these settings?</div>
          <div class="explain-grid">
            <div class="explain-row"><code>im_msvistalog</code><span>Reads Windows Event Log (Vista and newer)</span></div>
            <div class="explain-row"><code>Query EventID != 4688</code><span>Excludes process creation events — extremely noisy on Windows</span></div>
            <div class="explain-row"><code>om_udpsyslog</code><span>Sends in standard syslog format over UDP</span></div>
            <div class="explain-row"><code>Channel Security</code><span>Security log contains logins, policy changes, privilege use</span></div>
            <div class="explain-row"><code>Channel System</code><span>System log contains service start/stop, driver errors, hardware issues</span></div>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">3. What NOT to forward</div>
          <div class="warn-list">
            <div class="warn-item">⚠️ EventID 4688 (Process Creation) — logs every process launch, generates thousands/hour</div>
            <div class="warn-item">⚠️ EventID 4663 (File access) — logs every file open if auditing is enabled</div>
            <div class="warn-item">⚠️ EventID 5156 (Network connection) — Windows Filtering Platform, extremely verbose</div>
            <div class="warn-item">✅ Focus on: 4624/4625 (login success/fail), 7045 (new service), 1102 (log cleared), 4720 (user created)</div>
          </div>
        </div>

        <div class="vc-section">
          <div class="vc-title">4. Start NXLog service</div>
          <div class="code-block">
            <div class="code-header"><span>PowerShell (as Administrator)</span><button class="btn-copy" @click="copy(windowsVerify)">📋 Copy</button></div>
            <pre>{{ windowsVerify }}</pre>
          </div>
        </div>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'

const expanded = ref(false)
const syslogServer = ref(window.location.hostname)
const activeVendor = ref('cisco')

const vendors = [
  { id: 'cisco',   icon: '🔵', name: 'Cisco' },
  { id: 'mikrotik',icon: '🔴', name: 'MikroTik' },
  { id: 'linux',   icon: '🐧', name: 'Linux' },
  { id: 'windows', icon: '🪟', name: 'Windows' },
]

const ciscoBasic = `! Enter global configuration mode
configure terminal

! Enable syslog
logging on
logging host ${window.location.hostname}
logging trap notifications
logging facility local6
logging source-interface Loopback0

! Add timestamps to log messages
service timestamps log datetime msec localtime show-timezone

end
write memory`

const ciscoVerify = `show logging
show logging | include Syslog`

const mikrotikBasic = `/system logging action
add name=remote-syslog target=remote remote=${window.location.hostname} \\
    remote-port=514 bsd-syslog=yes syslog-facility=local6

/system logging
add action=remote-syslog topics=warning
add action=remote-syslog topics=error
add action=remote-syslog topics=critical
add action=remote-syslog topics=system
add action=remote-syslog topics=interface`

const mikrotikVerify = `/system logging print
/system logging action print`

const linuxRsyslog = `# Send warning and above to Net-SNMPMon (UDP)
*.warning;kern.none    @${window.location.hostname}:514;RSYSLOG_SyslogProtocol23Format

# Or use TCP for reliability (port 1514)
# *.warning;kern.none    @@${window.location.hostname}:1514;RSYSLOG_SyslogProtocol23Format`

const linuxSyslogng = `destination d_netsnmpmon {
    syslog("${window.location.hostname}" port(514) transport("udp"));
};

filter f_important {
    level(warning..emerg);
};

log {
    source(s_src);
    filter(f_important);
    destination(d_netsnmpmon);
};`

const linuxVerify = `# Restart rsyslog
sudo systemctl restart rsyslog

# Test - send a test message
logger -p local6.warning "Test syslog from $(hostname)"

# Verify it's being sent
sudo tcpdump -i any -n udp port 514 -c 5`

const windowsNxlog = `<Input eventlog>
    Module  im_msvistalog
    Query   <QueryList>\
              <Query Id="0">\
                <Select Path="Security">*[System[(EventID != 4688)]]</Select>\
                <Select Path="System">*</Select>\
                <Select Path="Application">*[System[Level &lt;= 3]]</Select>\
              </Query>\
            </QueryList>
</Input>

<Output syslog_out>
    Module  om_udpsyslog
    Host    ${window.location.hostname}
    Port    514
    SyslogFormat  BSD
</Output>

<Route eventlog_to_syslog>
    Path    eventlog => syslog_out
</Route>`

const windowsVerify = `# Start NXLog service
Start-Service nxlog

# Check service status
Get-Service nxlog

# View NXLog internal log
Get-Content "C:\\Program Files\\nxlog\\data\\nxlog.log" -Tail 20`

function copy(text) {
  navigator.clipboard.writeText(text).then(() => {
    alert('Copied to clipboard!')
  }).catch(() => {
    // fallback
    const el = document.createElement('textarea')
    el.value = text
    document.body.appendChild(el)
    el.select()
    document.execCommand('copy')
    document.body.removeChild(el)
  })
}
</script>

<style scoped>
.ssg-wrap {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 10px;
  margin-bottom: 1.5rem;
  overflow: hidden;
}
.ssg-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 1rem 1.25rem;
  cursor: pointer;
  background: var(--bg-nav);
  transition: background 0.15s;
}
.ssg-header:hover { background: var(--bg-input); }
.ssg-header-left { display: flex; align-items: center; gap: 0.75rem; }
.ssg-icon { font-size: 1.5rem; }
.ssg-title { font-size: 0.95rem; font-weight: 700; color: var(--text-main); margin: 0; }
.ssg-sub { font-size: 0.75rem; color: var(--text-dim); margin: 0; }
.ssg-header-right { display: flex; align-items: center; gap: 1rem; }
.ssg-server { font-size: 0.78rem; color: var(--text-dim); }
.ssg-server code { color: var(--accent); background: var(--bg-input); padding: 1px 6px; border-radius: 4px; }
.ssg-toggle { color: var(--text-dim); font-size: 0.8rem; }

.ssg-body { padding: 1.25rem; display: flex; flex-direction: column; gap: 1rem; }

.ssg-intro { }
.intro-tip {
  display: flex; gap: 0.75rem; align-items: flex-start;
  background: rgba(79,195,247,0.08); border: 1px solid rgba(79,195,247,0.2);
  border-radius: 8px; padding: 0.75rem 1rem;
  font-size: 0.85rem; color: var(--text-sub);
}
.intro-tip span { font-size: 1.2rem; flex-shrink: 0; }

.vendor-tabs { display: flex; gap: 0.5rem; flex-wrap: wrap; }
.vtab {
  background: var(--bg-input); border: 1px solid var(--border);
  color: var(--text-dim); border-radius: 7px;
  padding: 6px 14px; cursor: pointer; font-size: 0.82rem;
  transition: all 0.15s;
}
.vtab:hover { border-color: var(--accent); color: var(--text-main); }
.vtab.active { background: var(--accent-bg); border-color: var(--accent); color: var(--accent); font-weight: 700; }

.vendor-content { display: flex; flex-direction: column; gap: 1rem; }
.vc-section { display: flex; flex-direction: column; gap: 0.5rem; }
.vc-title { font-size: 0.88rem; font-weight: 700; color: var(--text-main); }
.vc-desc { font-size: 0.82rem; color: var(--text-dim); }

.code-block {
  background: #0d1117; border: 1px solid var(--border);
  border-radius: 8px; overflow: hidden;
}
.code-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 0.4rem 0.75rem;
  background: rgba(255,255,255,0.05);
  border-bottom: 1px solid var(--border);
  font-size: 0.72rem; color: var(--text-dim);
}
.btn-copy {
  background: var(--bg-input); border: 1px solid var(--border);
  color: var(--text-dim); border-radius: 4px;
  padding: 2px 8px; cursor: pointer; font-size: 11px;
}
.btn-copy:hover { border-color: var(--accent); color: var(--accent); }
.code-block pre {
  margin: 0; padding: 0.75rem;
  font-family: 'Courier New', monospace; font-size: 0.78rem;
  color: #e6edf3; line-height: 1.6; overflow-x: auto;
  white-space: pre;
}

.explain-grid { display: flex; flex-direction: column; gap: 0.4rem; }
.explain-row {
  display: flex; align-items: flex-start; gap: 1rem;
  padding: 0.4rem 0.6rem; background: var(--bg-input);
  border-radius: 5px; font-size: 0.82rem;
}
.explain-row code {
  font-family: monospace; font-size: 0.78rem; color: var(--accent);
  background: var(--bg-card); padding: 1px 6px; border-radius: 3px;
  min-width: 180px; flex-shrink: 0;
}
.explain-row span { color: var(--text-dim); }

.warn-list { display: flex; flex-direction: column; gap: 0.4rem; }
.warn-item {
  padding: 0.5rem 0.75rem; border-radius: 6px;
  font-size: 0.82rem; color: var(--text-sub);
  background: var(--bg-input);
}
.warn-item code { color: var(--orange); background: var(--bg-card); padding: 1px 5px; border-radius: 3px; }

.ext-link { color: var(--accent); text-decoration: none; }
.ext-link:hover { text-decoration: underline; }
</style>

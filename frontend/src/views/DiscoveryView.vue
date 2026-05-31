<template>
  <div class="discovery">
    <!-- SCAN FORM -->
    <!-- TABS -->
    <div class="disc-tabs">
      <button :class="['disc-tab', activeTab==='snmp'?'disc-tab-active':'']" @click="activeTab='snmp'">📡 SNMP Discovery</button>
      <button :class="['disc-tab', activeTab==='icmp'?'disc-tab-active':'']" @click="activeTab='icmp'">🏓 Add ICMP</button>
      <button :class="['disc-tab', activeTab==='web'?'disc-tab-active':'']" @click="activeTab='web'">🌐 Add WEB</button>
    </div>

    <div class="card" v-if="activeTab==='snmp'">
      <h2>🔍 Device Discovery</h2>
      <div class="form-grid">
        <div class="field-group">
          <label>Scan mode</label>
          <div class="radio-group">
            <label v-for="t in scanTypes" :key="t.value" class="radio-label">
              <input type="radio" v-model="form.scan_type" :value="t.value" />
              {{ t.label }}
            </label>
          </div>
        </div>
        <div class="field-group">
          <label>{{ ipLabel }}</label>
          <input v-model="form.ip" :placeholder="ipPlaceholder" class="ip-input" />
        </div>
        <div class="field-group">
          <label>Credentials</label>
          <select v-model="form.credential_id">
            <option value="">-- None / default --</option>
            <option v-for="c in credentials" :key="c.id" :value="c.id">
              {{ c.name }} ({{ c.snmp_version }})
            </option>
          </select>
        </div>
        <div class="field-group">
          <label>SNMP Version (override)</label>
          <select v-model="form.snmp_version">
            <option value="">-- From credential --</option>
            <option value="1">SNMPv1</option>
            <option value="2c">SNMPv2c</option>
            <option value="3">SNMPv3</option>
          </select>
        </div>
        <div class="scan-btn-row">
          <button class="btn-scan" @click="startScan" :disabled="scanning">
            <span v-if="scanning" class="spinner"></span>
            {{ scanning ? 'Scanning...' : '▶ Start scan' }}
          </button>
          <div v-if="scanning" class="progress-bar-wrap">
            <div class="progress-bar" :style="{width: progressPct+'%'}"></div>
            <span class="progress-txt">{{ completed }}/{{ total }} — found: {{ found }}</span>
          </div>
          <div v-if="scanDone && !scanning" class="scan-summary">
            <span class="s-total">{{ total }} scanned</span>
            <span class="s-found">{{ found }} found</span>
            <span class="s-mon">{{ monitored }} in monitoring</span>
          </div>
        </div>
      </div>
    </div>

    <!-- ICMP FORM -->
    <div class="card" v-if="activeTab==='icmp'">
      <h2>🏓 Add ICMP Ping napravo</h2>
      <div class="simple-form">
        <div class="sf-row">
          <label>Device name</label>
          <input v-model="icmpForm.name" placeholder="npr. Router-LAN" class="sf-inp"/>
        </div>
        <div class="sf-row">
          <label>IP address</label>
          <input v-model="icmpForm.ip" placeholder="192.168.1.1" class="sf-inp" style="font-family:monospace"/>
        </div>
        <div class="sf-row">
          <label>Device type</label>
          <input v-model="icmpForm.device_type" placeholder="router/switch/printer/camera..." class="sf-inp"/>
        </div>
        <div class="sf-row">
          <label>Check interval</label>
          <select v-model.number="icmpForm.check_interval" class="sf-inp">
            <option :value="60">60s (1 min)</option>
            <option :value="120">120s (2 min)</option>
            <option :value="300">300s (5 min)</option>
            <option :value="600">600s (10 min)</option>
          </select>
        </div>
        <div class="sf-actions">
          <button class="btn-add-monitor" @click="addIcmp" :disabled="!icmpForm.ip||!icmpForm.name||icmpAdding">
            <span v-if="icmpAdding" class="spinner"></span>
            {{ icmpAdding ? 'Adding...' : '➕ Add ICMP device' }}
          </button>
          <span v-if="icmpDone" class="add-success">✅ Device added!</span>
          <span v-if="icmpError" class="add-error">❌ {{ icmpError }}</span>
        </div>
      </div>
    </div>

    <!-- WEB FORM -->
    <div class="card" v-if="activeTab==='web'">
      <h2>🌐 Add WEB monitor napravo</h2>
      <div class="simple-form">
        <div class="sf-row">
          <label>Name</label>
          <input v-model="webForm.name" placeholder="e.g. Company website" class="sf-inp"/>
        </div>
        <div class="sf-row">
          <label>URL</label>
          <input v-model="webForm.url" placeholder="https://www.example.com" class="sf-inp"/>
        </div>

        <div class="sf-row">
          <label>Check interval</label>
          <select v-model.number="webForm.check_interval" class="sf-inp">
            <option :value="60">60s (1 min)</option>
            <option :value="120">120s (2 min)</option>
            <option :value="300">300s (5 min)</option>
            <option :value="600">600s (10 min)</option>
            <option :value="1800">1800s (30 min)</option>
            <option :value="3600">3600s (1 hour)</option>
          </select>
        </div>
        <div class="sf-actions">
          <button class="btn-add-monitor" @click="addWeb" :disabled="!webForm.url||!webForm.name||webAdding">
            <span v-if="webAdding" class="spinner"></span>
            {{ webAdding ? 'Adding...' : '➕ Add WEB monitor' }}
          </button>
          <span v-if="webDone" class="add-success">✅ Device added!</span>
          <span v-if="webError" class="add-error">❌ {{ webError }}</span>
        </div>
      </div>
    </div>

    <!-- LIVE RESULTS -->
    <div class="card" v-if="results.length > 0">
      <div class="results-header">
        <h2>Results <span class="badge-info">{{ results.length }}</span></h2>
        <div class="bulk-actions" v-if="selectedCount > 0">
          <span class="sel-count">{{ selectedCount }} selected</span>
          <button class="btn-add-all" @click="addSelected">➕ Add selected</button>
        </div>
        <div class="select-controls">
          <button class="btn-ghost" @click="selectAllNew">All new</button>
          <button class="btn-ghost" @click="selectAllSnmp">SNMP only</button>
          <button class="btn-ghost" @click="clearSelection">Clear</button>
        </div>
      </div>
      <table>
        <thead>
          <tr>
            <th class="th-check"><input type="checkbox" @change="toggleAll" :checked="allNewSelected" /></th>
            <th>IP address</th><th>ICMP</th><th>SNMP</th>
            <th>Hostname</th><th>Vendor</th><th>Description</th><th>Status</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in results" :key="r.ip"
              :class="{'row-monitored':r.monitored,'row-snmp':r.snmp&&!r.monitored,'row-selected':r.selected}">
            <td class="td-check">
              <input type="checkbox" v-model="r.selected" :disabled="r.monitored||r.added" />
            </td>
            <td><code>{{ r.ip }}</code></td>
            <td class="td-icon">
              <span :class="r.icmp?'icon-ok':'icon-no'">●</span>
            </td>
            <td class="td-icon">
              <span v-if="r.snmp" class="badge-snmp">SNMP ✓</span>
              <span v-else class="badge-nosnmp">—</span>
            </td>
            <td class="td-host">{{ r.sysname || '—' }}</td>
            <td>
              <span v-if="r.vendor" :class="'vendor vendor-'+r.vendor">{{ r.vendor }}</span>
              <span v-else class="dim">—</span>
            </td>
            <td class="td-descr">{{ r.sysdescr || '—' }}</td>
            <td class="td-status">
              <span v-if="r.monitored" class="status-monitored">✓ Monitored</span>
              <span v-else-if="r.added"    class="status-added">✓ Added</span>
              <button v-else class="btn-add-single" @click="addSingle(r)">+ Add</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Empty state -->
    <div class="card empty-state" v-if="scanDone && !scanning && results.length===0">
      <div class="empty-icon">🔭</div>
      <div class="empty-text">No devices found</div>
      <div class="empty-sub">Check IP range and credentials</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const scanTypes = [
  { value:'single', label:'Single IP' },
  { value:'cidr',   label:'IP network (CIDR)' },
  { value:'range',  label:'IP range' },
  { value:'list',   label:'Seznam IP-jev' },
]

const form        = ref({ scan_type:'single', ip:'', credential_id:'', snmp_version:'' })
const credentials = ref([])
const results     = ref([])
const scanning    = ref(false)
const scanDone    = ref(false)
const completed   = ref(0)
const total       = ref(0)
const found       = ref(0)
const monitored   = ref(0)

const progressPct    = computed(() => total.value ? Math.round(completed.value/total.value*100) : 0)
const selectedCount  = computed(() => results.value.filter(r=>r.selected).length)
const allNewSelected = computed(() =>
  results.value.filter(r=>!r.monitored&&!r.added).every(r=>r.selected)
)

const ipLabel = computed(() => ({
  single:'IP address', cidr:'Network (CIDR)',
  range:'IP range (start - end)', list:'IP list (comma separated)'
}[form.value.scan_type]))

const ipPlaceholder = computed(() => ({
  single:'192.168.1.1', cidr:'192.168.100.0/24',
  range:'192.168.1.1 - 192.168.1.50', list:'10.0.0.1, 10.0.0.2'
}[form.value.scan_type]))

const loadCredentials = async () => {
  try { const r = await axios.get('/api/credentials'); credentials.value = r.data } catch {}
}

const startScan = async () => {
  if (!form.value.ip) return
  scanning.value = true
  scanDone.value = false
  results.value  = []
  completed.value = 0
  found.value     = 0
  monitored.value = 0
  total.value     = 0

  try {
    const response = await fetch('/api/discovery/scan_stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form.value)
    })

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop()

      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        try {
          const data = JSON.parse(line.slice(5).trim())
          if (data.type === 'start') {
            total.value = data.total
          } else if (data.type === 'found') {
            completed.value = data.completed
            found.value     = data.found
            results.value.push({ ...data.result, selected: false, added: false })
          } else if (data.type === 'progress') {
            completed.value = data.completed
            found.value     = data.found
          } else if (data.type === 'done') {
            monitored.value = results.value.filter(r=>r.monitored).length
          }
        } catch {}
      }
    }
  } catch (e) {
    alert('Error: ' + e.message)
  } finally {
    scanning.value = false
    scanDone.value = true
  }
}

const guessType = (r) => {
  const d = (r.sysdescr||'').toLowerCase()
  if (d.includes('switch')||d.includes('catalyst')||d.includes('x440')) return 'switch'
  if (d.includes('router')||d.includes('routeros')) return 'router'
  if (d.includes('access point')||d.includes('airmax')) return 'ap'
  if (d.includes('firewall')||d.includes('asa')) return 'firewall'
  return 'unknown'
}

const addSingle = async (r) => {
  try {
    await axios.post('/api/discovery/add', {
      ip: r.ip, name: r.sysname||r.ip, vendor: r.vendor,
      device_type: guessType(r), credential_id: form.value.credential_id||null, snmp_version: form.value.snmp_version||null
    })
    r.added = true; r.selected = false
  } catch (e) { alert('Error: ' + e.message) }
}

const addSelected = async () => {
  for (const r of results.value.filter(r=>r.selected&&!r.monitored&&!r.added)) {
    await addSingle(r)
  }
}

const toggleAll    = () => { const s=!allNewSelected.value; results.value.forEach(r=>{ if(!r.monitored&&!r.added) r.selected=s }) }
const selectAllNew  = () => results.value.forEach(r=>{ if(!r.monitored&&!r.added) r.selected=true })
const selectAllSnmp = () => results.value.forEach(r=>{ if(r.snmp&&!r.monitored&&!r.added) r.selected=true })
const clearSelection= () => results.value.forEach(r=>r.selected=false)

onMounted(loadCredentials)

// Tab sistem
const activeTab = ref('snmp')

// ICMP form
const icmpForm    = ref({ name:'', ip:'', device_type:'', check_interval:60 })
const icmpAdding  = ref(false)
const icmpDone    = ref(false)
const icmpError   = ref('')

const addIcmp = async () => {
  icmpAdding.value = true
  icmpDone.value   = false
  icmpError.value  = ''
  try {
    await axios.post('/api/devices', {
      name: icmpForm.value.name,
      ip_address: icmpForm.value.ip,
      device_type: icmpForm.value.device_type || 'unknown',
      monitor_type: 'ping',
      check_interval: icmpForm.value.check_interval,
      enabled: true
    })
    icmpDone.value = true
    icmpForm.value = { name:'', ip:'', device_type:'', check_interval:60 }
    setTimeout(() => icmpDone.value = false, 3000)
  } catch(e) {
    icmpError.value = e.response?.data?.detail || e.message
    icmpDone.value = false
  } finally {
    icmpAdding.value = false
  }
}

// WEB form
const webForm    = ref({ name:'', url:'', check_interval:60 })
const webAdding  = ref(false)
const webDone    = ref(false)
const webError   = ref('')

const addWeb = async () => {
  webAdding.value = true
  webDone.value   = false
  webError.value  = ''
  try {
    await axios.post('/api/devices', {
      name: webForm.value.name,
      ip_address: '0.0.0.1',
      device_type: 'web',
      monitor_type: 'http',
      url: webForm.value.url,
      check_interval: webForm.value.check_interval,
      enabled: true
    })
    webDone.value = true
    webForm.value = { name:'', url:'', ip:'', check_interval:60 }
    setTimeout(() => webDone.value = false, 3000)
  } catch(e) {
    webError.value = e.response?.data?.detail || e.message
    webDone.value = false
  } finally {
    webAdding.value = false
  }
}
</script>

<style scoped>
.discovery { max-width:1400px; }
h2 { font-size:13px; color:#777; text-transform:uppercase; letter-spacing:1px; margin-bottom:20px; }
.form-grid { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
.field-group { display:flex; flex-direction:column; gap:8px; }
.field-group label { font-size:11px; color:#555; text-transform:uppercase; letter-spacing:0.5px; }
input, select { background:#0a0d14; border:1px solid #252838; color:#ddd; padding:9px 12px; border-radius:6px; font-size:13px; }
input:focus, select:focus { outline:none; border-color:#4fc3f7; }
.ip-input { font-family:monospace; }
.radio-group { display:flex; flex-direction:column; gap:10px; }
.radio-label { display:flex; align-items:center; gap:10px; font-size:13px; color:#bbb; cursor:pointer; }
.radio-label input[type=radio] { width:16px; height:16px; accent-color:#4fc3f7; }
.scan-btn-row { grid-column:1/-1; display:flex; align-items:center; gap:20px; margin-top:8px; flex-wrap:wrap; }
.btn-scan { background:linear-gradient(135deg,#0a5f47,#1a7a6e); border:1px solid #0d9e7e;
  color:#e0fff8; padding:11px 32px; border-radius:8px; font-size:14px; font-weight:600;
  cursor:pointer; display:flex; align-items:center; gap:10px; }
.btn-scan:disabled { opacity:0.5; cursor:not-allowed; }

/* Progress */
.progress-bar-wrap { flex:1; min-width:200px; max-width:400px; position:relative; }
.progress-bar { height:6px; background:linear-gradient(90deg,#0d9e7e,#4fc3f7);
                border-radius:3px; transition:width 0.3s; }
.progress-txt { font-size:12px; color:#4fc3f7; margin-top:4px; display:block; }

.scan-summary { display:flex; gap:16px; font-size:12px; }
.s-total { color:#666; }
.s-found { color:#4fc3f7; font-weight:600; }
.s-mon   { color:#f0a500; }

/* Results */
.results-header { display:flex; align-items:center; gap:16px; flex-wrap:wrap; margin-bottom:16px; }
.results-header h2 { margin-bottom:0; }
.badge-info { background:#1a2a3a; color:#4fc3f7; padding:2px 10px; border-radius:12px;
              font-size:12px; text-transform:none; letter-spacing:0; }
.sel-count  { background:#1a2a3a; color:#4fc3f7; padding:3px 10px; border-radius:12px; font-size:12px; }
.select-controls { display:flex; gap:8px; margin-left:auto; }
.bulk-actions { display:flex; align-items:center; gap:10px; }
.btn-ghost { background:none; border:1px solid #252838; color:#666; padding:5px 12px; border-radius:4px; font-size:12px; cursor:pointer; }
.btn-ghost:hover { border-color:#4fc3f7; color:#4fc3f7; }
.btn-add-all { background:#0a2a3a; border:1px solid #4fc3f7; color:#4fc3f7; padding:7px 18px; border-radius:6px; font-size:13px; cursor:pointer; font-weight:600; }
.btn-add-single { background:#0a1a2a; border:1px solid #2a5a7a; color:#7ab8d4; padding:3px 10px; border-radius:4px; font-size:11px; cursor:pointer; }
.btn-add-single:hover { background:#4fc3f7; color:#000; border-color:#4fc3f7; }
.spinner { width:14px; height:14px; border:2px solid rgba(255,255,255,0.2);
  border-top-color:#4fc3f7; border-radius:50%; animation:spin 0.7s linear infinite; display:inline-block; }
@keyframes spin { to { transform:rotate(360deg); } }

table { width:100%; border-collapse:collapse; font-size:13px; }
th { text-align:left; padding:8px 12px; color:#444; font-size:11px; text-transform:uppercase; letter-spacing:0.5px; border-bottom:1px solid #1a1d2a; }
td { padding:8px 12px; border-bottom:1px solid #12151f; vertical-align:middle; }
.th-check, .td-check { width:36px; text-align:center; }
.td-icon { text-align:center; width:70px; }
.td-host { font-family:monospace; font-size:12px; color:#aaa; }
.td-descr { max-width:250px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; color:#666; font-size:12px; }
.td-status { white-space:nowrap; }

tr:hover td { background:rgba(255,255,255,0.02); }
.row-monitored td { background:rgba(240,165,0,0.05); }
.row-snmp td { background:rgba(79,195,247,0.03); }
.row-selected td { background:rgba(79,195,247,0.08) !important; }

.icon-ok { color:#4caf50; font-size:14px; }
.icon-no { color:#2a2d3a; font-size:14px; }
.badge-snmp   { background:#0a2a1a; color:#4caf50; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600; }
.badge-nosnmp { color:#2a2d3a; font-size:12px; }
.status-monitored { color:#f0a500; font-size:12px; font-weight:600; }
.status-added     { color:#4caf50; font-size:12px; }
.dim { color:#444; }
code { color:#4fc3f7; font-family:monospace; font-size:12px; }

.vendor { padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:0.5px; }
.vendor-cisco    { background:#0a1f2e; color:#1a9fd4; }
.vendor-mikrotik { background:#2e0a0a; color:#e05555; }
.vendor-ubiquiti { background:#2e1a0a; color:#ff7722; }
.vendor-juniper  { background:#0a2e0a; color:#55cc55; }
.vendor-extreme  { background:#1a0a2e; color:#aa55ff; }
.vendor-hp       { background:#0a1a2e; color:#55aaff; }
.vendor-linux    { background:#2e2a0a; color:#ddbb00; }
.vendor-windows  { background:#0a1a2e; color:#55aaff; }

input[type=checkbox] { accent-color:#4fc3f7; width:15px; height:15px; cursor:pointer; }
input[type=checkbox]:disabled { opacity:0.3; cursor:not-allowed; }

.empty-state { text-align:center; padding:60px; }
.empty-icon  { font-size:48px; margin-bottom:16px; }
.empty-text  { color:#666; font-size:16px; margin-bottom:8px; }
.empty-sub   { color:#444; font-size:13px; }

/* Tabs */
.disc-tabs { display:flex; gap:8px; margin-bottom:16px; }
.disc-tab  { background:#1a1d27; border:1px solid #2a2d3a; color:#666;
             padding:8px 20px; border-radius:8px; cursor:pointer; font-size:13px; }
.disc-tab:hover { border-color:#4fc3f7; color:#4fc3f7; }
.disc-tab-active { background:#0a2a3a; border-color:#4fc3f7; color:#4fc3f7; font-weight:600; }

/* Simple form */
.simple-form { max-width:500px; display:flex; flex-direction:column; gap:14px; }
.sf-row  { display:flex; align-items:center; gap:12px; }
.sf-row label { min-width:140px; font-size:11px; color:#555; text-transform:uppercase; letter-spacing:0.5px; }
.sf-inp  { flex:1; background:#0a0d14; border:1px solid #252838; color:#ddd;
           padding:9px 12px; border-radius:6px; font-size:13px; }
.sf-actions { display:flex; align-items:center; gap:16px; margin-top:8px; }
.btn-add-monitor { background:linear-gradient(135deg,#0a3a5f,#1a5a8e);
                   border:1px solid #4fc3f7; color:#e0f7ff; padding:10px 24px;
                   border-radius:8px; font-size:13px; font-weight:600; cursor:pointer; }
.btn-add-monitor:disabled { opacity:0.4; cursor:not-allowed; }
.btn-add-monitor:hover:not(:disabled) { background:linear-gradient(135deg,#1a5a8e,#2a7abf); }
.add-success { color:#4caf50; font-size:13px; font-weight:600; }
.add-error   { color:#f44336; font-size:13px; }
</style>

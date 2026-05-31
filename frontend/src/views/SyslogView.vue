<template>
  <div>
    <div class="card">
      <div class="syslog-topbar">
        <h2>Syslog — Filter</h2>
        <button v-if="isAdmin" class="btn-rules" @click="showRules=true">🔔 Rules</button>
      </div>
      <div class="filter-grid">
        <!-- Vrstica 1 -->
        <div class="filter-group">
          <label>Severity</label>
          <select v-model="sevFilter">
            <option value="">All severities</option>
            <option value="0">0 Emergency</option>
            <option value="1">1 Alert</option>
            <option value="2">2 Critical</option>
            <option value="3">3 Error</option>
            <option value="4">4 Warning</option>
            <option value="5">5 Notice</option>
            <option value="6">6 Info</option>
            <option value="7">7 Debug</option>
          </select>
        </div>
        <div class="filter-group">
          <label>IP Address</label>
          <select v-model="ipFilter">
            <option value="">All devices</option>
            <option v-for="ip in sourceIps" :key="ip" :value="ip">{{ ip }}</option>
          </select>
        </div>
        <div class="filter-group">
          <label>Search in messages</label>
          <input v-model="search" placeholder="Search..." @keyup.enter="load"/>
        </div>
        <div class="filter-group">
          <label>Results</label>
          <select v-model="limitFilter">
            <option value="50">50</option>
            <option value="100">100</option>
            <option value="250">250</option>
            <option value="0">All</option>
          </select>
        </div>

        <!-- Vrstica 2 - časovni filter -->
        <div class="filter-group">
          <label>Time mode</label>
          <select v-model="timeMode">
            <option value="hours">Last period</option>
            <option value="range">From — To</option>
          </select>
        </div>
        <div class="filter-group" v-if="timeMode === 'hours'">
          <label>Period</label>
          <select v-model="hoursFilter">
            <option value="1">Last hour</option>
            <option value="6">6 hours</option>
            <option value="24">24 hours</option>
            <option value="72">3 days</option>
            <option value="168">7 days</option>
          </select>
        </div>
        <div class="filter-group" v-if="timeMode === 'range'">
          <label>From</label>
          <input type="datetime-local" v-model="dateFrom" />
        </div>
        <div class="filter-group" v-if="timeMode === 'range'">
          <label>To</label>
          <input type="datetime-local" v-model="dateTo" />
        </div>

        <!-- Gumbi -->
        <div class="filter-actions">
          <button class="btn-search" @click="load">🔍 Search</button>
          <button class="btn-reset" @click="resetFilters">↺ Reset</button>
          <span class="live-dot" :class="{ active: liveActive }"></span>
          <span class="live-label">LIVE</span>
        </div>
      </div>
    </div>

    <SyslogSetupGuide />
  <div class="card">
      <div class="results-header">
        <h2>Events</h2>
        <span class="results-count">{{ events.length }} results</span>
      </div>
      <table>
        <thead>
          <tr><th>Time</th><th>IP</th><th>Severity</th><th>App</th><th>Message</th></tr>
        </thead>
        <tbody>
          <tr v-for="e in events" :key="e.id" :class="rowClass(e.severity)"
              @click="openRuleFromEvent(e)" style="cursor:pointer" title="Click to create rule">
            <td class="mono">{{ fmtTime(e.received_at) }}</td>
            <td class="mono">{{ e.source_ip }}</td>
            <td><span :class="'badge sev-' + e.severity">{{ sevName(e.severity) }}</span></td>
            <td>{{ e.app_name || '—' }}</td>
            <td class="msg">{{ e.message }}</td>
          </tr>
          <tr v-if="!events.length">
            <td colspan="5" class="empty">No events for selected filters</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
  <!-- PRAVILA MODAL (embed SyslogRulesView) -->
  <div v-if="showRules" class="modal-overlay" @click.self="showRules=false">
    <div class="modal-rules">
      <div class="modal-rules-header">
        <h2>🔔 Syslog Rules</h2>
        <button class="btn-close" @click="showRules=false">✖</button>
      </div>
      <div class="rules-list">
        <div v-for="r in rules" :key="r.id" class="rule-card" :class="{disabled: !r.enabled}">
          <div class="rule-header">
            <div class="rule-title">
              <span class="rule-toggle" @click.stop="toggleRule(r)" 
                :title="r.enabled ? 'Alerting ACTIVE — click to disable' : 'Alerting DISABLED — click to enable'">
                {{ r.enabled ? '🟢' : '⚫' }}
              </span>
              <span class="rule-name">{{ r.name }}</span>
              <span v-if="!r.enabled" class="badge-paused">⏸ paused</span>
              <span class="badge-sev" :class="'sev-'+r.alert_severity">{{ r.alert_severity }}</span>
            </div>
            <div class="rule-actions">
              <button class="btn-sm" @click.stop="openTestRule(r)">🧪</button>
              <button class="btn-sm" @click.stop="openEditRule(r)">✏️</button>
              <button class="btn-sm btn-danger" @click.stop="deleteRule(r)">🗑️</button>
            </div>
          </div>
          <div class="rule-conditions">
            <span v-if="r.source_ip" class="cond-chip">🌐 {{ r.source_ip }}</span>
            <span v-else-if="r.device_name" class="cond-chip">📡 {{ r.device_name }}</span>
            <span v-if="r.severity_max !== null && r.severity_max !== undefined" class="cond-chip">
              {{ r.match_pattern ? '⚠ sev ≤ ' + SEV_NAMES[r.severity_max] + ' (ali NULL)' : '⚠ sev ≤ ' + SEV_NAMES[r.severity_max] }}
            </span>
            <span v-if="r.app_name" class="cond-chip">🔧 {{ r.app_name }}</span>
            <span v-if="r.match_pattern" class="cond-chip">🔍 {{ r.match_type }}: <code>{{ r.match_pattern }}</code></span>
          </div>
          <div class="rule-meta">
            <span>⏱ {{ r.cooldown_sec }}s</span>
            <span v-if="r.hit_count" class="hit-count">{{ r.hit_count }}x</span>
            <span v-if="r.last_hit" class="last-hit">{{ fmtTime(r.last_hit) }}</span>
          </div>
        </div>
        <div v-if="!rules.length" class="empty">No rules.</div>
      </div>
      <div class="modal-rules-footer">
        <button class="btn-primary" @click="openCreateRule()">+ New rule</button>
      </div>
    </div>
  </div>

  <!-- CREATE/EDIT PRAVILO MODAL -->
  <div v-if="showRuleForm" class="modal-overlay" @click.self="showRuleForm=false">
    <div class="modal-form">
      <h2>{{ ruleEditId ? 'Edit rule' : 'New rule' }}</h2>

      <!-- BASIC/ADVANCED TABS -->
      <div class="mode-tabs">
        <button :class="['tab', {active: !ruleForm.is_advanced}]" @click="ruleForm.is_advanced=false">⚡ Simple</button>
        <button :class="['tab', {active: ruleForm.is_advanced}]"  @click="ruleForm.is_advanced=true">🔧 Advanced</button>
      </div>

      <!-- PASTE RAW SYSLOG -->
      <div class="form-group" v-if="!ruleEditId">
        <label>📋 Paste syslog entry (optional — system parses automatically)</label>
        <textarea v-model="rawPaste" rows="2" placeholder="<4>Jan 1 00:00:00 hostname kernel: WAN down..."
          @input="parsePaste" style="font-family:monospace;font-size:11px"></textarea>
      </div>

      <div class="form-group">
        <label>Rule name *</label>
        <input v-model="ruleForm.name" placeholder="npr. WAN down alarm" />
      </div>

      <!-- BASIC MODE -->
      <div v-if="!ruleForm.is_advanced">
        <div class="form-row">
          <div class="form-group">
            <label>IP address (optional)</label>
            <input v-model="ruleForm.source_ip" placeholder="npr. 192.168.100.1" />
          </div>
          <div class="form-group">
            <label>Severity max</label>
            <select v-model="ruleForm.severity_max">
              <option :value="null">— all —</option>
              <option v-for="(n,i) in SEV_NAMES" :key="i" :value="i">{{ i }} – {{ n }}</option>
            </select>
          </div>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Match type</label>
            <select v-model="ruleForm.match_type">
              <option value="contains">contains</option>
              <option value="regex">regex</option>
              <option value="exact">exact</option>
            </select>
          </div>
          <div class="form-group">
            <label>Pattern</label>
            <input v-model="ruleForm.match_pattern" placeholder="npr. WAN down" />
          </div>
        </div>
      </div>

      <!-- ADVANCED MODE -->
      <div v-if="ruleForm.is_advanced">
        <div class="form-row">
          <div class="form-group">
            <label>IP Address</label>
            <input v-model="ruleForm.source_ip" placeholder="192.168.100.1" />
          </div>
          <div class="form-group">
            <label>SNMP Naprava (opcijsko)</label>
            <select v-model="ruleForm.device_id">
              <option :value="null">— not linked to device —</option>
              <option v-for="d in devices" :key="d.id" :value="d.id">{{ d.name }}</option>
            </select>
          </div>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Severity max</label>
            <select v-model="ruleForm.severity_max">
              <option :value="null">— all —</option>
              <option v-for="(n,i) in SEV_NAMES" :key="i" :value="i">{{ i }} – {{ n }}</option>
            </select>
          </div>
          <div class="form-group">
            <label>App name</label>
            <input v-model="ruleForm.app_name" placeholder="kernel, sshd..." />
          </div>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Match type</label>
            <select v-model="ruleForm.match_type">
              <option value="contains">contains</option>
              <option value="regex">regex</option>
              <option value="exact">exact</option>
            </select>
          </div>
          <div class="form-group">
            <label>Pattern</label>
            <input v-model="ruleForm.match_pattern" placeholder="npr. WAN|link down" />
          </div>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Cooldown (sec)</label>
            <input v-model.number="ruleForm.cooldown_sec" type="number" min="0" />
          </div>
          <div class="form-group">
            <label>Alert type</label>
            <input v-model="ruleForm.alert_type" placeholder="syslog" />
          </div>
        </div>
        <div class="checks-row">
          <label><input type="checkbox" v-model="ruleForm.notify" /> 📨 Notify</label>
          <label><input type="checkbox" v-model="ruleForm.create_alert" /> 🚨 Alert</label>
          <label><input type="checkbox" v-model="ruleForm.enabled" /> 🟢 Active</label>
        </div>
      </div>

      <div class="form-row" style="margin-top:10px">
        <div class="form-group">
          <label>Alert severity</label>
          <select v-model="ruleForm.alert_severity">
            <option value="info">ℹ info</option>
            <option value="warning">⚠ warning</option>
            <option value="critical">🔴 critical</option>
          </select>
        </div>
        <div class="form-group" v-if="!ruleForm.is_advanced">
          <label>Cooldown (sec)</label>
          <input v-model.number="ruleForm.cooldown_sec" type="number" min="0" />
        </div>
      </div>

      <div v-if="ruleSaveError" class="error-box">❌ {{ ruleSaveError }}</div>
      <div class="modal-footer">
        <button class="btn-secondary" @click="showRuleForm=false">Cancel</button>
        <button class="btn-primary" @click="saveRule" :disabled="!ruleForm.name || ruleSaving">
          {{ ruleSaving ? '⏳...' : '💾 Save' }}
        </button>
      </div>
    </div>
  </div>

  <!-- TEST PRAVILA MODAL -->
  <div v-if="showTestRule" class="modal-overlay" @click.self="showTestRule=false">
    <div class="modal-form">
      <h2>🧪 Test: {{ testRuleObj?.name }}</h2>
      <div class="form-group">
        <label>📋 Paste full syslog entry OR type a message</label>
        <textarea v-model="testRawPaste" rows="2" @input="parseTestPaste"
          placeholder="<4>Jan 1 00:00:00 hostname kernel: WAN down..."
          style="font-family:monospace;font-size:11px"></textarea>
      </div>
      <div class="form-row">
        <div class="form-group">
          <label>Message</label>
          <input v-model="testMsg" placeholder="npr. WAN interface down" />
        </div>
        <div class="form-group">
          <label>Severity</label>
          <select v-model.number="testSev">
            <option v-for="(n,i) in SEV_NAMES" :key="i" :value="i">{{ i }} – {{ n }}</option>
          </select>
        </div>
      </div>
      <div class="form-row">
        <div class="form-group">
          <label>App name</label>
          <input v-model="testApp" placeholder="kernel" />
        </div>
        <div class="form-group">
          <label>Source IP</label>
          <input v-model="testIp" placeholder="192.168.100.1" />
        </div>
      </div>
      <div v-if="testRuleResult" class="test-result" :class="testRuleResult.match ? 'match' : 'nomatch'">
        <div class="test-verdict">{{ testRuleResult.match ? '✅ MATCH' : '❌ NO MATCH' }}</div>
        <div v-for="r in testRuleResult.reasons" :key="r" class="test-reason">{{ r }}</div>
      </div>
      <div class="modal-footer">
        <button class="btn-secondary" @click="showTestRule=false">Close</button>
        <button class="btn-primary" @click="runTestRule" :disabled="testRuleTesting">
          {{ testRuleTesting ? '⏳...' : '🧪 Test' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import SyslogSetupGuide from '../components/SyslogSetupGuide.vue'
import { ref, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

const events     = ref([])
const sourceIps  = ref([])
const sevFilter  = ref('')
const ipFilter   = ref('')
const search     = ref('')
const limitFilter = ref('100')
const hoursFilter = ref('24')
const timeMode   = ref('hours')
const dateFrom   = ref('')
const dateTo     = ref('')
const liveActive = ref(false)
let ws = null

const SEV_NAMES = ['EMERG','ALERT','CRIT','ERROR','WARN','NOTICE','INFO','DEBUG']
const sevName = (s) => s !== null && s !== undefined ? SEV_NAMES[s] ?? s : '—'
const fmtTime = (t) => t ? new Date(t).toLocaleString('en-GB') : '—'
const rowClass = (sev) => {
  if (sev <= 2) return 'row-crit'
  if (sev <= 4) return 'row-warn'
  return ''
}

const load = async () => {
  const params = {}
  if (sevFilter.value !== '') params.severity = sevFilter.value
  if (ipFilter.value)         params.source_ip = ipFilter.value
  if (search.value)           params.search = search.value
  if (limitFilter.value !== '0') params.limit = limitFilter.value
  else params.limit = 10000

  if (timeMode.value === 'hours') {
    params.hours = hoursFilter.value
  } else {
    if (dateFrom.value) params.date_from = new Date(dateFrom.value).toISOString()
    if (dateTo.value)   params.date_to   = new Date(dateTo.value).toISOString()
  }

  const r = await axios.get('/api/syslog', { params })
  events.value = r.data
}

const loadSourceIps = async () => {
  try {
    const r = await axios.get('/api/syslog/sources')
    sourceIps.value = r.data
  } catch {}
}

const resetFilters = () => {
  sevFilter.value   = ''
  ipFilter.value    = ''
  search.value      = ''
  limitFilter.value = '100'
  hoursFilter.value = '24'
  timeMode.value    = 'hours'
  dateFrom.value    = ''
  dateTo.value      = ''
  load()
}

const connectWs = () => {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(`${proto}://${location.host}/ws/syslog`)
  ws.onopen  = () => { liveActive.value = true }
  ws.onmessage = (e) => {
    const ev = JSON.parse(e.data)
    events.value.unshift(ev)
    if (events.value.length > 500) events.value.pop()
  }
  ws.onclose = () => {
    liveActive.value = false
    setTimeout(connectWs, 3000)
  }
}

const isAdmin    = ref(localStorage.getItem('role') === 'admin')
const showRules  = ref(false)
const showRuleForm = ref(false)
const showTestRule  = ref(false)
const rules      = ref([])
const devices    = ref([])
const ruleEditId = ref(null)
const ruleSaving = ref(false)
const ruleSaveError = ref('')
const rawPaste   = ref('')
const testRawPaste = ref('')
const testMsg    = ref('')
const testSev    = ref(3)
const testApp    = ref('')
const testIp     = ref('')
const testRuleObj    = ref(null)
const testRuleResult = ref(null)
const testRuleTesting = ref(false)

const emptyRuleForm = () => ({
  name:'', description:'', enabled:true,
  source_ip:'', device_id:null, severity_max:null,
  app_name:'', match_type:'contains', match_pattern:'',
  alert_severity:'warning', alert_type:'syslog',
  notify:true, create_alert:true, cooldown_sec:300, is_advanced:false
})
const ruleForm = ref(emptyRuleForm())

// Parsiranje syslog zapisa iz paste
function parseSyslogRaw(raw) {
  const result = { severity: null, app_name: '', message: raw, source_ip: '' }
  const m = raw.match(/^<(\d+)>/)
  if (m) result.severity = parseInt(m[1]) & 0x7
  const m2 = raw.match(/<\d+>\w+\s+\d+\s+[\d:]+\s+\S+\s+(\S+?):\s+(.*)/)
  if (m2) { result.app_name = m2[1]; result.message = m2[2] }
  else {
    const m3 = raw.match(/<\d+>1\s+\S+\s+\S+\s+(\S+)\s+\S+\s+\S+\s+(?:\[.*?\]|-)\s+(.*)/)
    if (m3) { result.app_name = m3[1] === '-' ? '' : m3[1]; result.message = m3[2] }
  }
  return result
}

function parsePaste() {
  if (!rawPaste.value.trim()) return
  const p = parseSyslogRaw(rawPaste.value)
  if (p.severity !== null) ruleForm.value.severity_max = p.severity
  if (p.app_name) ruleForm.value.app_name = p.app_name
  if (p.message)  ruleForm.value.match_pattern = p.message.substring(0, 60)
  if (!ruleForm.value.name && p.app_name) ruleForm.value.name = p.app_name + ' alert'
}

function parseTestPaste() {
  if (!testRawPaste.value.trim()) return
  const p = parseSyslogRaw(testRawPaste.value)
  if (p.severity !== null) testSev.value = p.severity
  if (p.app_name) testApp.value = p.app_name
  if (p.message)  testMsg.value = p.message
}

async function loadRules() {
  try {
    const r = await axios.get('/api/syslog/rules')
    rules.value = r.data
  } catch {}
}

async function loadDevices() {
  try {
    const r = await axios.get('/api/devices')
    devices.value = r.data
  } catch {}
}

function openCreateRule(prefill) {
  ruleEditId.value = null
  ruleForm.value = emptyRuleForm()
  rawPaste.value = ''
  ruleSaveError.value = ''
  if (prefill) Object.assign(ruleForm.value, prefill)
  showRuleForm.value = true
}

function openEditRule(r) {
  ruleEditId.value = r.id
  ruleForm.value = { ...emptyRuleForm(), ...r }
  rawPaste.value = ''
  ruleSaveError.value = ''
  showRuleForm.value = true
}

function openRuleFromEvent(e) {
  openCreateRule({
    source_ip:     e.source_ip?.replace('/32','') || '',
    severity_max:  e.severity,
    app_name:      e.app_name || '',
    match_pattern: (e.message || '').substring(0, 80),
    name:          (e.app_name || 'syslog') + ' alert',
    alert_severity: e.severity <= 2 ? 'critical' : 'warning',
  })
}

async function saveRule() {
  ruleSaving.value = true
  ruleSaveError.value = ''
  try {
    if (ruleEditId.value) {
      await axios.put('/api/syslog/rules/' + ruleEditId.value, ruleForm.value)
    } else {
      await axios.post('/api/syslog/rules', ruleForm.value)
    }
    showRuleForm.value = false
    await loadRules()
  } catch(e) {
    ruleSaveError.value = e.response?.data?.detail || e.message
  } finally {
    ruleSaving.value = false
  }
}

async function deleteRule(r) {
  if (!confirm('Delete rule "' + r.name + '"?')) return
  await axios.delete('/api/syslog/rules/' + r.id)
  await loadRules()
}

async function toggleRule(r) {
  await axios.patch('/api/syslog/rules/' + r.id + '/toggle')
  await loadRules()
}

function openTestRule(r) {
  testRuleObj.value = r
  testMsg.value = ''
  testSev.value = 3
  testApp.value = ''
  testIp.value  = ''
  testRawPaste.value = ''
  testRuleResult.value = null
  showTestRule.value = true
}

async function runTestRule() {
  testRuleTesting.value = true
  testRuleResult.value = null
  try {
    const r = await axios.post('/api/syslog/rules/' + testRuleObj.value.id + '/test', {
      message: testMsg.value, severity: testSev.value,
      app_name: testApp.value, source_ip: testIp.value
    })
    testRuleResult.value = r.data
  } catch(e) {
    testRuleResult.value = { match:false, reasons:[e.message] }
  } finally {
    testRuleTesting.value = false
  }
}

onMounted(() => { load(); loadSourceIps(); connectWs(); loadRules(); loadDevices() })
onUnmounted(() => ws?.close())
</script>

<style scoped>
.filter-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: flex-end;
}
.filter-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 140px;
}
.filter-group label {
  font-size: 11px;
  color: var(--text-dim);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.filter-group select,
.filter-group input {
  background: var(--bg-input);
  border: 1px solid var(--border);
  color: var(--text-main);
  padding: 7px 10px;
  border-radius: 6px;
  font-size: 13px;
}
.filter-group input[type="datetime-local"] {
  min-width: 190px;
}
.filter-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 1px;
}
.btn-search {
  background: var(--accent-bg);
  border: 1px solid var(--accent);
  color: var(--accent);
  padding: 7px 16px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
}
.btn-search:hover { opacity: 0.85; }
.btn-reset {
  background: var(--bg-input);
  border: 1px solid var(--border);
  color: var(--text-sub);
  padding: 7px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
}
.btn-reset:hover { border-color: var(--accent); color: var(--accent); }

.results-header { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; }
.results-header h2 { margin-bottom: 0; }
.results-count { font-size: 12px; color: var(--text-dim); background: var(--bg-input); padding: 2px 8px; border-radius: 10px; }

table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; padding: 8px 12px; color: var(--text-dim); border-bottom: 1px solid var(--border); font-size: 11px; text-transform: uppercase; }
td { padding: 7px 12px; border-bottom: 1px solid var(--border-sub); color: var(--text-main); }
tr:hover td { background: var(--bg-hover); }
.empty { color: var(--text-dim); text-align: center; padding: 20px; }
.mono { font-family: monospace; font-size: 12px; }
.msg { max-width: 500px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13px; }
.row-crit td { background: rgba(244,67,54,0.07); }
.row-warn td { background: rgba(255,152,0,0.07); }

.live-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--text-dim); display: inline-block; }
.live-dot.active { background: var(--green); box-shadow: 0 0 6px var(--green); }
.live-label { font-size: 11px; color: var(--text-dim); }

.badge { font-size: 11px; padding: 1px 6px; border-radius: 3px; font-weight: 600; }
.sev-0,.sev-1,.sev-2 { background: var(--red-bg);    color: var(--red); }
.sev-3,.sev-4         { background: var(--orange-bg); color: var(--orange); }
.sev-5,.sev-6,.sev-7  { background: var(--green-bg);  color: var(--green); }
.syslog-topbar { display:flex; justify-content:space-between; align-items:center; }
.btn-rules { background:#6366f120; border:1px solid #6366f1; color:#6366f1; border-radius:6px; padding:6px 14px; cursor:pointer; font-size:0.85rem; font-weight:600; }
.btn-rules:hover { background:#6366f130; }
.modal-overlay { position:fixed; inset:0; background:#00000080; display:flex; align-items:center; justify-content:center; z-index:1000; }
.modal-rules { background:var(--surface1,#1e293b); border:1px solid var(--border,#334155); border-radius:12px; width:100%; max-width:700px; max-height:85vh; display:flex; flex-direction:column; overflow:hidden; }
.modal-rules-header { display:flex; justify-content:space-between; align-items:center; padding:16px 20px; border-bottom:1px solid var(--border,#334155); }
.modal-rules-header h2 { margin:0; font-size:1.1rem; }
.btn-close { background:transparent; border:none; color:var(--text-dim,#94a3b8); cursor:pointer; font-size:1.2rem; }
.rules-list { flex:1; overflow-y:auto; padding:16px; display:flex; flex-direction:column; gap:10px; }
.modal-rules-footer { padding:12px 20px; border-top:1px solid var(--border,#334155); display:flex; justify-content:flex-end; }
.rule-card { background:var(--surface2,#0f172a); border:1px solid var(--border,#334155); border-radius:8px; padding:12px; }
.rule-card.disabled { opacity:0.5; }
.rule-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; }
.rule-title { display:flex; align-items:center; gap:8px; }
.rule-toggle { cursor:pointer; }
.rule-name { font-weight:600; font-size:0.9rem; }
.rule-conditions { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:6px; }
.cond-chip { background:var(--surface1,#1e293b); border:1px solid var(--border,#334155); border-radius:4px; padding:1px 7px; font-size:0.75rem; }
.rule-meta { display:flex; gap:10px; font-size:0.75rem; color:var(--text-dim,#94a3b8); }
.hit-count { color:#f59e0b; font-weight:600; }
.last-hit { color:#6366f1; }
.rule-actions { display:flex; gap:4px; }
.badge-sev { border-radius:4px; padding:1px 7px; font-size:0.72rem; font-weight:600; }
.sev-critical { background:#ef444420; color:#ef4444; }
.sev-warning  { background:#f59e0b20; color:#f59e0b; }
.sev-info     { background:#3b82f620; color:#3b82f6; }
.btn-sm { background:transparent; border:1px solid var(--border,#334155); color:var(--text-dim,#94a3b8); border-radius:4px; padding:3px 7px; cursor:pointer; font-size:0.78rem; }
.btn-sm:hover { border-color:#6366f1; color:#6366f1; }
.btn-danger:hover { border-color:#ef4444!important; color:#ef4444!important; }
.modal-form { background:var(--surface1,#1e293b); border:1px solid var(--border,#334155); border-radius:12px; padding:22px; width:100%; max-width:580px; max-height:90vh; overflow-y:auto; }
.modal-form h2 { margin:0 0 14px; font-size:1.05rem; }
.modal-footer { display:flex; justify-content:flex-end; gap:10px; margin-top:16px; padding-top:14px; border-top:1px solid var(--border,#334155); }
.form-group { margin-bottom:10px; }
.form-group label { display:block; font-size:0.8rem; color:var(--text-dim,#94a3b8); margin-bottom:3px; }
.form-group input,.form-group select,.form-group textarea { width:100%; background:var(--surface2,#0f172a); border:1px solid var(--border,#334155); border-radius:6px; padding:6px 9px; color:var(--text,#e2e8f0); font-size:0.88rem; box-sizing:border-box; }
.form-row { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.mode-tabs { display:flex; gap:6px; margin-bottom:14px; }
.tab { background:transparent; border:1px solid var(--border,#334155); color:var(--text-dim,#94a3b8); border-radius:6px; padding:5px 12px; cursor:pointer; font-size:0.82rem; }
.tab.active { background:#6366f1; border-color:#6366f1; color:#fff; }
.checks-row { display:flex; gap:14px; flex-wrap:wrap; margin:6px 0; font-size:0.85rem; }
.checks-row label { display:flex; align-items:center; gap:5px; cursor:pointer; }
.error-box { background:#ef444420; color:#ef4444; border-radius:6px; padding:8px; margin-top:6px; font-size:0.82rem; }
.test-result { border-radius:8px; padding:12px; margin-top:10px; }
.test-result.match { background:#10b98120; border:1px solid #10b981; }
.test-result.nomatch { background:#ef444420; border:1px solid #ef4444; }
.test-verdict { font-weight:700; margin-bottom:4px; }
.test-reason { font-size:0.82rem; color:var(--text-dim,#94a3b8); }
.btn-primary { background:#6366f1; color:#fff; border:none; border-radius:6px; padding:7px 16px; cursor:pointer; font-size:0.88rem; font-weight:600; }
.btn-primary:hover { background:#4f46e5; }
.btn-primary:disabled { opacity:0.5; cursor:not-allowed; }
.btn-secondary { background:transparent; border:1px solid var(--border,#334155); color:var(--text-dim,#94a3b8); border-radius:6px; padding:7px 16px; cursor:pointer; }
.empty { text-align:center; color:var(--text-dim,#94a3b8); padding:30px; }
.badge-paused { background:#374151; color:#9ca3af; border-radius:4px; padding:1px 7px; font-size:0.72rem; font-weight:600; }
</style>

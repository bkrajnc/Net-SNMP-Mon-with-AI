<template>
  <div class="rules-view">
    <div class="page-header">
      <h1>🔔 Syslog Rules</h1>
      <button v-if="isAdmin" class="btn-primary" @click="openCreate">+ New rule</button>
    </div>

    <div class="rules-list">
      <div v-for="r in rules" :key="r.id" class="rule-card" :class="{disabled: !r.enabled}">
        <div class="rule-header">
          <div class="rule-title">
            <span class="rule-toggle" @click="toggleRule(r)" :title="r.enabled ? 'Klikni za izklop' : 'Klikni za vklop'">
              {{ r.enabled ? '🟢' : '⚫' }}
            </span>
            <span class="rule-name">{{ r.name }}</span>
            <span class="badge-adv" v-if="r.is_advanced">advanced</span>
            <span class="badge-sev" :class="'sev-'+r.alert_severity">{{ r.alert_severity }}</span>
          </div>
          <div class="rule-actions" v-if="isAdmin">
            <button class="btn-sm" @click="openTest(r)" title="Test rule">🧪</button>
            <button class="btn-sm" @click="openEdit(r)" title="Edit">✏️</button>
            <button class="btn-sm btn-danger" @click="deleteRule(r)" title="Delete">🗑️</button>
          </div>
        </div>
        <div class="rule-desc" v-if="r.description">{{ r.description }}</div>
        <div class="rule-conditions">
          <span v-if="r.device_name" class="cond-chip">📡 {{ r.device_name }}</span>
          <span v-if="r.severity_max !== null" class="cond-chip">⚠ severity ≤ {{ SEV_NAMES[r.severity_max] }}</span>
          <span v-if="r.app_name" class="cond-chip">🔧 app: {{ r.app_name }}</span>
          <span v-if="r.match_pattern" class="cond-chip">🔍 {{ r.match_type }}: <code>{{ r.match_pattern }}</code></span>
          <span v-if="!r.device_name && r.severity_max===null && !r.match_pattern" class="cond-chip cond-all">🌐 all devices, all messages</span>
        </div>
        <div class="rule-meta">
          <span>⏱ cooldown: {{ r.cooldown_sec }}s</span>
          <span v-if="r.notify">📨 notify</span>
          <span v-if="r.create_alert">🚨 alert</span>
          <span v-if="r.hit_count" class="hit-count">{{ r.hit_count }}x hits</span>
          <span v-if="r.last_hit" class="last-hit">last: {{ fmtTime(r.last_hit) }}</span>
        </div>
      </div>
      <div v-if="!rules.length" class="empty">No rules. Create the first one!</div>
    </div>

    <!-- CREATE/EDIT MODAL -->
    <div v-if="showModal" class="modal-overlay" @click.self="showModal=false">
      <div class="modal modal-wide">
        <h2>{{ editId ? 'Edit rule' : 'New rule' }}</h2>

        <!-- BASIC / ADVANCED TABS -->
        <div class="mode-tabs">
          <button :class="['tab', {active: !form.is_advanced}]" @click="form.is_advanced=false">⚡ Simple</button>
          <button :class="['tab', {active: form.is_advanced}]"  @click="form.is_advanced=true">🔧 Advanced</button>
        </div>

        <div class="form-group">
          <label>Rule name *</label>
          <input v-model="form.name" placeholder="npr. Kritične napake USG" />
        </div>
        <div class="form-group">
          <label>Description</label>
          <input v-model="form.description" placeholder="Brief description..." />
        </div>

        <!-- BASIC MODE -->
        <div v-if="!form.is_advanced">
          <div class="form-row">
            <div class="form-group">
              <label>Device (optional)</label>
              <select v-model="form.device_id">
                <option :value="null">— all devices —</option>
                <option v-for="d in devices" :key="d.id" :value="d.id">{{ d.name }}</option>
              </select>
            </div>
            <div class="form-group">
              <label>Severity (max)</label>
              <select v-model="form.severity_max">
                <option :value="null">— vse —</option>
                <option v-for="(n,i) in SEV_NAMES" :key="i" :value="i">{{ i }} – {{ n }}</option>
              </select>
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Match type</label>
              <select v-model="form.match_type">
                <option value="contains">contains</option>
                <option value="regex">regex</option>
                <option value="exact">exact match</option>
              </select>
            </div>
            <div class="form-group">
              <label>Pattern (optional)</label>
              <input v-model="form.match_pattern" placeholder="npr. WAN down, link up..." />
            </div>
          </div>
        </div>

        <!-- ADVANCED MODE -->
        <div v-if="form.is_advanced">
          <div class="form-row">
            <div class="form-group">
              <label>Device</label>
              <select v-model="form.device_id">
                <option :value="null">— all devices —</option>
                <option v-for="d in devices" :key="d.id" :value="d.id">{{ d.name }}</option>
              </select>
            </div>
            <div class="form-group">
              <label>Severity max</label>
              <select v-model="form.severity_max">
                <option :value="null">— vse —</option>
                <option v-for="(n,i) in SEV_NAMES" :key="i" :value="i">{{ i }} – {{ n }}</option>
              </select>
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Facility</label>
              <select v-model="form.facility">
                <option :value="null">— vse —</option>
                <option v-for="(n,i) in FAC_NAMES" :key="i" :value="i">{{ i }} – {{ n }}</option>
              </select>
            </div>
            <div class="form-group">
              <label>App name (process)</label>
              <input v-model="form.app_name" placeholder="npr. kernel, sshd..." />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Match type</label>
              <select v-model="form.match_type">
                <option value="contains">contains</option>
                <option value="regex">regex</option>
                <option value="exact">exact match</option>
              </select>
            </div>
            <div class="form-group">
              <label>Pattern</label>
              <input v-model="form.match_pattern" placeholder="npr. WAN|link down" />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Alert type</label>
              <input v-model="form.alert_type" placeholder="syslog" />
            </div>
            <div class="form-group">
              <label>Cooldown (seconds)</label>
              <input v-model.number="form.cooldown_sec" type="number" min="0" />
            </div>
          </div>
          <div class="checks-row">
            <label><input type="checkbox" v-model="form.notify" /> 📨 Send notification</label>
            <label><input type="checkbox" v-model="form.create_alert" /> 🚨 Create alert</label>
            <label><input type="checkbox" v-model="form.enabled" /> 🟢 Active</label>
          </div>
        </div>

        <div class="form-row" style="margin-top:12px">
          <div class="form-group">
            <label>Alert severity</label>
            <select v-model="form.alert_severity">
              <option value="warning">⚠ warning</option>
              <option value="critical">🔴 critical</option>
              <option value="info">ℹ info</option>
            </select>
          </div>
          <div class="form-group" v-if="!form.is_advanced">
            <label>Cooldown (seconds)</label>
            <input v-model.number="form.cooldown_sec" type="number" min="0" />
          </div>
        </div>

        <div v-if="saveError" class="error-box">❌ {{ saveError }}</div>
        <div class="modal-footer">
          <button class="btn-secondary" @click="showModal=false">Cancel</button>
          <button class="btn-primary" @click="saveRule" :disabled="!form.name || saving">
            {{ saving ? '⏳...' : '💾 Save' }}
          </button>
        </div>
      </div>
    </div>

    <!-- TEST MODAL -->
    <div v-if="showTest" class="modal-overlay" @click.self="showTest=false">
      <div class="modal">
        <h2>🧪 Test pravila: {{ testRule?.name }}</h2>
        <div class="form-group">
          <label>Test message</label>
          <input v-model="testMsg" placeholder="npr. WAN interface down" />
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Severity</label>
            <select v-model.number="testSev">
              <option v-for="(n,i) in SEV_NAMES" :key="i" :value="i">{{ i }} – {{ n }}</option>
            </select>
          </div>
          <div class="form-group">
            <label>App name</label>
            <input v-model="testApp" placeholder="npr. kernel" />
          </div>
        </div>
        <div v-if="testResult" class="test-result" :class="testResult.match ? 'match' : 'nomatch'">
          <div class="test-verdict">{{ testResult.match ? '✅ MATCH' : '❌ NO MATCH' }}</div>
          <div v-for="r in testResult.reasons" :key="r" class="test-reason">{{ r }}</div>
          <div v-if="testResult.match" class="test-actions">
            <span v-if="testResult.would_alert">🚨 create alert</span>
            <span v-if="testResult.would_notify">📨 send notification</span>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn-secondary" @click="showTest=false">Close</button>
          <button class="btn-primary" @click="runTest" :disabled="testing">
            {{ testing ? '⏳...' : '🧪 Test' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'

const isAdmin = ref(localStorage.getItem('role') === 'admin')
const rules   = ref([])
const devices = ref([])
const showModal = ref(false)
const showTest  = ref(false)
const editId    = ref(null)
const saving    = ref(false)
const saveError = ref('')
const testing   = ref(false)
const testRule  = ref(null)
const testMsg   = ref('')
const testSev   = ref(3)
const testApp   = ref('')
const testResult = ref(null)

const SEV_NAMES = ['emergency','alert','critical','error','warning','notice','info','debug']
const FAC_NAMES = ['kern','user','mail','daemon','auth','syslog','lpr','news','uucp','cron','authpriv','ftp','ntp','audit','alert','clock','local0','local1','local2','local3','local4','local5','local6','local7']

const emptyForm = () => ({
  name:'', description:'', enabled:true,
  device_id:null, severity_max:null, facility:null, app_name:'',
  match_type:'contains', match_pattern:'',
  alert_severity:'warning', alert_type:'syslog',
  notify:true, create_alert:true, cooldown_sec:300, is_advanced:false
})
const form = ref(emptyForm())

const fmtTime = (t) => t ? new Date(t).toLocaleString('en-GB') : '—'

async function load() {
  const r = await axios.get('/api/syslog/rules')
  rules.value = r.data
}
async function loadDevices() {
  const r = await axios.get('/api/devices')
  devices.value = r.data.filter(d => d.monitor_type === 'snmp')
}
function openCreate() {
  editId.value = null
  form.value = emptyForm()
  saveError.value = ''
  showModal.value = true
}
function openEdit(r) {
  editId.value = r.id
  form.value = { ...emptyForm(), ...r }
  saveError.value = ''
  showModal.value = true
}
async function saveRule() {
  saving.value = true
  saveError.value = ''
  try {
    if (editId.value) {
      await axios.put(`/api/syslog/rules/${editId.value}`, form.value)
    } else {
      await axios.post('/api/syslog/rules', form.value)
    }
    showModal.value = false
    await load()
  } catch(e) {
    saveError.value = e.response?.data?.detail || e.message
  } finally {
    saving.value = false
  }
}
async function deleteRule(r) {
  if (!confirm(`Delete rule "${r.name}"?`)) return
  await axios.delete(`/api/syslog/rules/${r.id}`)
  await load()
}
async function toggleRule(r) {
  if (!isAdmin.value) return
  await axios.patch(`/api/syslog/rules/${r.id}/toggle`)
  await load()
}
function openTest(r) {
  testRule.value = r
  testMsg.value = ''
  testSev.value = 3
  testApp.value = ''
  testResult.value = null
  showTest.value = true
}
async function runTest() {
  testing.value = true
  testResult.value = null
  try {
    const r = await axios.post(`/api/syslog/rules/${testRule.value.id}/test`, {
      message: testMsg.value, severity: testSev.value, app_name: testApp.value
    })
    testResult.value = r.data
  } catch(e) {
    testResult.value = { match:false, reasons:[e.message] }
  } finally {
    testing.value = false
  }
}
onMounted(() => { load(); loadDevices() })
</script>

<style scoped>
.rules-view { padding:24px; max-width:1000px; margin:0 auto; }
.page-header { display:flex; align-items:center; justify-content:space-between; margin-bottom:24px; }
.page-header h1 { margin:0; font-size:1.4rem; }
.rules-list { display:flex; flex-direction:column; gap:12px; }
.rule-card { background:var(--surface1,#1e293b); border:1px solid var(--border,#334155); border-radius:10px; padding:14px 16px; transition:opacity 0.2s; }
.rule-card.disabled { opacity:0.5; }
.rule-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; }
.rule-title { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
.rule-toggle { cursor:pointer; font-size:1.1rem; }
.rule-name { font-weight:600; font-size:1rem; }
.rule-desc { font-size:0.85rem; color:var(--text-dim,#94a3b8); margin-bottom:8px; }
.rule-conditions { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px; }
.cond-chip { background:var(--surface2,#0f172a); border:1px solid var(--border,#334155); border-radius:4px; padding:2px 8px; font-size:0.78rem; color:var(--text,#e2e8f0); }
.cond-all { color:var(--text-dim,#94a3b8); }
.rule-meta { display:flex; gap:12px; font-size:0.78rem; color:var(--text-dim,#94a3b8); flex-wrap:wrap; }
.hit-count { color:#f59e0b; font-weight:600; }
.last-hit { color:#6366f1; }
.rule-actions { display:flex; gap:6px; }
.badge-adv { background:#7c3aed20; color:#7c3aed; border-radius:4px; padding:1px 6px; font-size:0.72rem; }
.badge-sev { border-radius:4px; padding:1px 8px; font-size:0.75rem; font-weight:600; }
.sev-critical { background:#ef444420; color:#ef4444; }
.sev-warning  { background:#f59e0b20; color:#f59e0b; }
.sev-info     { background:#3b82f620; color:#3b82f6; }
.btn-sm { background:transparent; border:1px solid var(--border,#334155); color:var(--text-dim,#94a3b8); border-radius:4px; padding:4px 8px; cursor:pointer; font-size:0.8rem; }
.btn-sm:hover { border-color:#6366f1; color:#6366f1; }
.btn-danger:hover { border-color:#ef4444; color:#ef4444; }
.btn-primary { background:#6366f1; color:#fff; border:none; border-radius:6px; padding:8px 18px; cursor:pointer; font-size:0.9rem; font-weight:600; }
.btn-primary:hover { background:#4f46e5; }
.btn-primary:disabled { opacity:0.5; cursor:not-allowed; }
.btn-secondary { background:transparent; border:1px solid var(--border,#334155); color:var(--text-dim,#94a3b8); border-radius:6px; padding:8px 18px; cursor:pointer; }
.modal-overlay { position:fixed; inset:0; background:#00000080; display:flex; align-items:center; justify-content:center; z-index:1000; }
.modal { background:var(--surface1,#1e293b); border:1px solid var(--border,#334155); border-radius:12px; padding:24px; width:100%; max-width:520px; max-height:90vh; overflow-y:auto; }
.modal-wide { max-width:680px; }
.modal h2 { margin:0 0 16px; font-size:1.1rem; }
.modal-footer { display:flex; justify-content:flex-end; gap:10px; margin-top:20px; padding-top:16px; border-top:1px solid var(--border,#334155); }
.form-group { margin-bottom:12px; }
.form-group label { display:block; font-size:0.82rem; color:var(--text-dim,#94a3b8); margin-bottom:4px; }
.form-group input, .form-group select { width:100%; background:var(--surface2,#0f172a); border:1px solid var(--border,#334155); border-radius:6px; padding:7px 10px; color:var(--text,#e2e8f0); font-size:0.9rem; box-sizing:border-box; }
.form-row { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.mode-tabs { display:flex; gap:8px; margin-bottom:16px; }
.tab { background:transparent; border:1px solid var(--border,#334155); color:var(--text-dim,#94a3b8); border-radius:6px; padding:6px 14px; cursor:pointer; font-size:0.85rem; }
.tab.active { background:#6366f1; border-color:#6366f1; color:#fff; }
.checks-row { display:flex; gap:16px; flex-wrap:wrap; margin:8px 0; }
.checks-row label { display:flex; align-items:center; gap:6px; cursor:pointer; font-size:0.88rem; }
.error-box { background:#ef444420; color:#ef4444; border-radius:6px; padding:10px; margin-top:8px; font-size:0.85rem; }
.test-result { border-radius:8px; padding:14px; margin-top:12px; }
.test-result.match { background:#10b98120; border:1px solid #10b981; }
.test-result.nomatch { background:#ef444420; border:1px solid #ef4444; }
.test-verdict { font-weight:700; font-size:1rem; margin-bottom:6px; }
.test-reason { font-size:0.85rem; color:var(--text-dim,#94a3b8); }
.test-actions { display:flex; gap:10px; margin-top:8px; font-size:0.85rem; }
.empty { text-align:center; color:var(--text-dim,#94a3b8); padding:40px; }
</style>

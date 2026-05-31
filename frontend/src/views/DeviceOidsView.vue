<template>
  <div class="oid-manager">
    <div class="top-bar">
      <button class="btn-back" @click="$router.push('/devices')">← Devices</button>
      <div class="device-info" v-if="device">
        <span class="device-name">{{ device.name }}</span>
        <code>{{ device.ip_address?.replace('/32','') }}</code>
        <span v-if="device.vendor" :class="'vendor vendor-'+device.vendor">{{ device.vendor }}</span>
      </div>
      <button class="btn-dash" @click="$router.push('/devices/'+deviceId+'/dashboard')">
        📊 Dashboard
      </button>
    </div>

    <!-- ZAVIHKI -->
    <div class="tabs-bar">
      <button class="tab-btn" :class="{active: activeTab==='active'}" @click="activeTab='active'">
        ✅ Active monitoring
        <span class="tab-count">{{ activeOids.length }}</span>
      </button>
      <button class="tab-btn" :class="{active: activeTab==='walk'}" @click="activeTab='walk'">
        🔍 SNMP Walk / Discovery
      </button>
    </div>

    <!-- ══ TAB: AKTIVNI MONITORING ══ -->
    <div v-if="activeTab==='active'">
      <div class="card">
        <div class="active-header">
          <h2>✅ Active OIDs ({{ activeOids.length }})</h2>
          <span class="active-hint">OIDs actively collected and stored (Tier 1)</span>
          <button v-if="isAdmin && activeOids.length > 0" class="btn-ai-translate"
                  @click="translateOidNames" :disabled="translating">
            <span v-if="translating" class="spin">↻</span>
            🤖 Translate OID names with AI
          </button>
        </div>

        <div v-if="activeOids.length === 0" class="empty-active">
          No active OIDs. Use SNMP Walk or Wizard to add some.
        </div>

        <table v-else>
          <thead>
            <tr>
              <th>Name</th>
              <th>OID</th>
              <th>Unit</th>
              <th>Last value</th>
              <th>Type</th>
              <th v-if="isAdmin">Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="o in activeOids" :key="o.id" :class="{'row-disabled': !o.enabled}">
              <td>
                <span v-if="!editingOid || editingOid.id !== o.id">{{ o.name || o.oid }}</span>
                <input v-else v-model="editingOid.name" class="edit-inp" @keyup.enter="saveOidEdit" @keyup.escape="editingOid=null"/>
              </td>
              <td><code>{{ o.oid }}</code></td>
              <td>
                <span v-if="!editingOid || editingOid.id !== o.id">{{ o.unit || '—' }}</span>
                <input v-else v-model="editingOid.unit" class="edit-inp edit-inp-sm" @keyup.enter="saveOidEdit"/>
              </td>
              <td>
                <span class="last-val" v-if="o.last_value !== null">{{ formatVal(o.last_value, o.unit) }}</span>
                <span class="dim" v-else>—</span>
              </td>
              <td>
                <span class="type-badge" :class="'tb-'+o.oid_type">{{ o.oid_type }}</span>
              </td>
              <td v-if="isAdmin" class="oid-actions">
                <!-- Edit mode -->
                <template v-if="editingOid?.id === o.id">
                  <button class="btn-oid-save" @click="saveOidEdit" title="Save">✓</button>
                  <button class="btn-oid-cancel" @click="editingOid=null" title="Cancel">✕</button>
                </template>
                <template v-else>
                  <button class="btn-oid-edit" @click="startOidEdit(o)" title="Rename">✏️</button>
                  <button class="btn-oid-toggle" @click="toggleOidEnabled(o)"
                    :title="o.enabled ? 'Deaktiviraj' : 'Aktiviraj'">
                    {{ o.enabled ? '⏸' : '▶️' }}
                  </button>
                  <button class="btn-oid-del" @click="deleteActiveOid(o)" title="Remove from monitoring">🗑</button>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- ══ TAB: WALK ══ -->
    <div v-if="activeTab==='walk'">

    <!-- WALK DISCOVERY -->
    <div class="card">
      <div class="walk-header">
        <div>
          <h2>🔍 SNMP Walk Discovery</h2>
          <p class="hint">The system will read ALL OIDs from the device and offer a list of values for monitoring. Takes 30-120 seconds.</p>
        </div>
        <button v-if="isAdmin" class="btn-walk" @click="startWalk" :disabled="walking">
          <span v-if="walking" class="spinner"></span>
          {{ walking ? `Walk... ${walkCount} OIDs` : '🚀 Start SNMP Walk' }}
        </button>
      </div>
      <div class="progress-wrap" v-if="walking || walkDone">
        <div class="progress-bar" :style="{width: walking ? '100%' : '100%',
          animation: walking ? 'pulse 1s infinite' : 'none',
          background: walkDone ? '#4caf50' : 'linear-gradient(90deg,#1a5a8a,#4fc3f7)'}">
        </div>
      </div>
      <div class="walk-stats" v-if="walkDone">
        <span class="s-found">✓ {{ walkResults.length }} OIDs with values</span>
        <span class="s-total">out of {{ walkCount }} total</span>
        <button v-if="isAdmin" class="btn-save-sel" @click="saveSelected" :disabled="selectedOids.length===0">
          💾 Save {{ selectedOids.length }} selected for monitoring
        </button>
      </div>
    </div>

    <!-- WALK REZULTATI -->
    <div class="card" v-if="walkResults.length > 0">
      <div class="results-header">
        <h2>Found OIDs <span class="badge-count">{{ walkResults.length }}</span></h2>
        <div class="filter-bar">
          <input v-model="filterText" placeholder="Filter..." class="filter-input" />
          <select v-model="filterGroup">
            <option value="">All groups</option>
            <option v-for="g in groups" :key="g" :value="g">{{ g }}</option>
          </select>
          <select v-model="filterType">
            <option value="">All types</option>
            <option value="gauge">Gauge (chart)</option>
            <option value="counter">Counter (delta)</option>
            <option value="status">Status</option>
            <option value="info">Info</option>
          </select>
        </div>
        <div v-if="isAdmin" class="select-btns">
          <button class="btn-ghost" @click="selectNumeric">All numeric</button>
          <button class="btn-ghost" @click="selectGauge">Gauge only</button>
          <button class="btn-ghost" @click="clearSel">Clear</button>
        </div>
      </div>

      <table>
        <thead>
          <tr>
            <th v-if="isAdmin" class="th-check">
              <input type="checkbox" @change="toggleAll" />
            </th>
            <th>Name / OID</th>
            <th>Group</th>
            <th>Value</th>
            <th>Display type</th>
            <th>Unit</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="o in filteredResults" :key="o.oid"
              :class="{'row-selected': o.selected, 'row-info': o.type==='info'}">
            <td v-if="isAdmin" class="td-check">
              <input type="checkbox" v-model="o.selected"
                 />
            </td>
            <td class="td-name">
              <span class="oid-name">{{ o.name }}</span>
              <code class="oid-code">{{ o.oid }}</code>
            </td>
            <td>
              <span class="group-badge" :class="'grp-'+o.group.toLowerCase().replace(' ','-')">
                {{ o.group }}
              </span>
            </td>
            <td class="td-value">
              <span :class="o.type!=='info' ? 'num-val' : 'str-val'">
                {{ formatValue(o.value, o.unit) }}
              </span>
            </td>
            <td class="td-type">
              <select v-if="isAdmin && o.type!=='info'" v-model="o.display_type" class="type-select">
                <option value="gauge">📈 Chart</option>
                <option value="counter">🔢 Counter (delta)</option>
                <option value="status">🔴 Status</option>
                <option value="info">ℹ️ Info display</option>
              </select>
              <span v-else class="type-info">ℹ Info</span>
            </td>
            <td>
              <span v-if="!isAdmin" class="unit-ro">{{ o.unit || "—" }}</span>
              <input v-if="isAdmin" v-model="o.unit" class="unit-input"
                :placeholder="o.type!=='info' ? 'enota' : ''" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- AKTIVNI OID-i (že monitorirani) -->
    <div class="card" v-if="activeOids.length > 0">
      <h2>✅ Active OIDs ({{ activeOids.length }})</h2>
      <table>
        <thead>
          <tr><th>Name</th><th>OID</th><th>Unit</th><th>Akcija</th></tr>
        </thead>
        <tbody>
          <tr v-for="o in activeOids" :key="o.id">
            <td>{{ o.name }}</td>
            <td><code>{{ o.oid }}</code></td>
            <td>{{ o.unit || '—' }}</td>
            <td>
              <button v-if="isAdmin" class="btn-disable" @click="disableOid(o)">⏸ Disable</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    </div><!-- /walk tab -->

    <!-- Save success -->
    <div class="save-toast" v-if="saveMsg" @click="saveMsg=''">
      {{ saveMsg }}
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import axios from 'axios'
// ── Role check ──
const isAdmin = computed(() => {
  const token = localStorage.getItem('token')
  if (!token) return false
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return payload.role === 'admin'
  } catch { return false }
})


const route    = useRoute()
const activeTab   = ref('active')
const editingOid  = ref(null)
const deviceId = parseInt(route.params.id)

const device      = ref(null)
const walkResults = ref([])
const activeOids  = ref([])
const walking     = ref(false)
const walkDone    = ref(false)
const walkCount   = ref(0)
const filterText  = ref('')
const filterGroup = ref('')
const filterType  = ref('')
const saveMsg     = ref('')

const groups = computed(() => [...new Set(walkResults.value.map(o => o.group))].sort())

const selectedOids = computed(() => walkResults.value.filter(o => o.selected))

const filteredResults = computed(() => {
  return walkResults.value.filter(o => {
    if (filterText.value && !o.name.toLowerCase().includes(filterText.value.toLowerCase())
        && !o.oid.includes(filterText.value)) return false
    if (filterGroup.value && o.group !== filterGroup.value) return false
    if (filterType.value && o.type !== filterType.value) return false
    return true
  })
})

const formatValue = (v, unit) => {
  if (v === null || v === undefined) return '—'
  const n = parseFloat(v)
  if (isNaN(n)) return v?.toString()?.slice(0, 60) || '—'
  if (unit === 'bytes' && n > 1e9) return (n/1e9).toFixed(2)+' GB'
  if (unit === 'bytes' && n > 1e6) return (n/1e6).toFixed(1)+' MB'
  if (unit === 'KB'    && n > 1e6) return (n/1e3).toFixed(0)+' MB'
  if (unit === '%') return n.toFixed(1)+'%'
  if (n > 1e12) return (n/1e12).toFixed(2)+'T'
  if (n > 1e9)  return (n/1e9).toFixed(2)+'G'
  if (n > 1e6)  return (n/1e6).toFixed(2)+'M'
  if (n > 1e3)  return (n/1e3).toFixed(1)+'K'
  return n.toFixed(n % 1 === 0 ? 0 : 2) + (unit ? ' '+unit : '')
}

const loadDevice = async () => {
  const r = await axios.get(`/api/devices/${deviceId}`)
  device.value = r.data
}

const loadActiveOids = async () => {
  try {
    const r = await axios.get(`/api/oid/device/${deviceId}/active`)
    activeOids.value = r.data
  } catch(e) { console.error('Active OIDs error:', e) }
}

const startWalk = async () => {
  walking.value  = true
  walkDone.value = false
  walkResults.value = []
  walkCount.value   = 0

  try {
    const response = await fetch(`/api/oid/walk/${deviceId}`, { method: 'POST' })
    const reader   = response.body.getReader()
    const decoder  = new TextDecoder()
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
          if (data.type === 'oid') {
            walkCount.value = data.count
            const oid = {
              ...data.data,
              selected:     data.data.oid.endsWith('.0') && data.data.type !== 'info' && data.data.group !== 'Other',
              display_type: data.data.type === 'counter' ? 'counter' :
                            data.data.type === 'status'  ? 'status'  : 'gauge',
              is_table:     !data.data.oid.endsWith('.0'),
            }
            walkResults.value.push(oid)
          } else if (data.type === 'done') {
            walkCount.value = data.total
            walkDone.value  = true
          }
        } catch {}
      }
    }
  } catch (e) {
    alert('Error: ' + e.message)
  } finally {
    walking.value = false
    walkDone.value = true
  }
}

const translateUnknownOids = async () => {
  const unknown = walkResults.value.filter(o => o.name.startsWith('OID '))
  if (unknown.length === 0) return
  const oids = unknown.map(o => o.oid)
  try {
    const r = await axios.post('/api/oid/translate-bulk', { oids })
    const names = r.data
    walkResults.value.forEach(o => {
      if (names[o.oid] && names[o.oid] !== o.oid) {
        o.name = names[o.oid].split('::').pop()
      }
    })
  } catch {}
}
const saveSelected = async () => {
  const toSave = selectedOids.value.map(o => ({
    oid:          o.oid,
    name:         o.name,
    unit:         o.unit || '',
    display_type: o.display_type,
    is_table:     o.is_table,
  }))
  try {
    const r = await axios.post(`/api/oid/save/${deviceId}`, { oids: toSave })
    saveMsg.value = `✓ ${r.data.count} OIDs saved for monitoring!`
    setTimeout(() => saveMsg.value = '', 4000)
    await loadActiveOids()
  } catch (e) {
    alert('Error: ' + e.message)
  }
}

const disableOid = async (o) => {
  try {
    await axios.post(`/api/oid/device/${deviceId}/disable`, { template_id: o.id })
    await loadActiveOids()
  } catch (e) {
    alert('Error: ' + e.message)
  }
}

const toggleAll    = (e) => walkResults.value.forEach(o => { if (o.type !== 'info') o.selected = e.target.checked })
const selectNumeric= () => walkResults.value.forEach(o => { o.selected = o.type !== 'info' })
const selectGauge  = () => walkResults.value.forEach(o => { o.selected = o.type === 'gauge' })
const clearSel     = () => walkResults.value.forEach(o => { o.selected = false })

const translating = ref(false)

async function translateOidNames() {
  translating.value = true
  try {
    const r = await axios.post(`/api/ai/translate-oids/${deviceId}`)
    await loadActiveOids()
    alert(`✅ ${r.data.translated} OID names translated!`)
  } catch(e) {
    alert('Translation error: ' + (e.response?.data?.detail || e.message))
  } finally {
    translating.value = false
  }
}

function startOidEdit(o) {
  editingOid.value = { id: o.id, name: o.name || '', unit: o.unit || '' }
}

async function saveOidEdit() {
  if (!editingOid.value) return
  try {
    await axios.put(`/api/oid/device/${deviceId}/active/${editingOid.value.id}`, {
      name: editingOid.value.name,
      unit: editingOid.value.unit
    })
    editingOid.value = null
    await loadActiveOids()
  } catch(e) { alert('Error: ' + e.message) }
}

async function toggleOidEnabled(o) {
  try {
    await axios.put(`/api/oid/device/${deviceId}/active/${o.id}`, { enabled: !o.enabled })
    await loadActiveOids()
  } catch(e) { alert('Error: ' + e.message) }
}

async function deleteActiveOid(o) {
  if (!confirm(`Remove "${o.name || o.oid}" from monitoring?`)) return
  try {
    await axios.delete(`/api/oid/device/${deviceId}/active/${o.id}`)
    await loadActiveOids()
  } catch(e) { alert('Error: ' + e.message) }
}

function formatVal(v, unit) {
  if (v === null || v === undefined) return '—'
  const n = parseFloat(v)
  if (isNaN(n)) return String(v).slice(0, 30)
  if (unit === '%') return n.toFixed(1) + '%'
  if (n > 1e9) return (n/1e9).toFixed(2) + ' G'
  if (n > 1e6) return (n/1e6).toFixed(2) + ' M'
  if (n > 1e3) return (n/1e3).toFixed(1) + ' K'
  return n.toFixed(n % 1 === 0 ? 0 : 2) + (unit ? ' ' + unit : '')
}

onMounted(async () => {
  await loadDevice()
  await loadActiveOids()
})
</script>

<style scoped>
.oid-manager { max-width:1400px; }
.top-bar { display:flex; align-items:center; gap:16px; margin-bottom:20px; flex-wrap:wrap; }
.btn-back { background:#12151f; border:1px solid #252838; color:#888;
            padding:7px 14px; border-radius:6px; cursor:pointer; font-size:13px; }
.btn-dash { background:#0a2a3a; border:1px solid #4fc3f7; color:#4fc3f7;
            padding:7px 16px; border-radius:6px; cursor:pointer; font-size:13px; margin-left:auto; }
.device-info { display:flex; align-items:center; gap:12px; flex:1; }
.device-name { font-weight:700; font-size:16px; color:#e0e0e0; }
code { color:#4fc3f7; font-family:monospace; font-size:11px; }

.walk-header { display:flex; align-items:flex-start; justify-content:space-between; gap:20px; }
h2 { font-size:13px; color:#777; text-transform:uppercase; letter-spacing:1px; margin-bottom:12px; }
.hint { color:#555; font-size:13px; margin-top:4px; max-width:600px; }
.btn-walk { background:linear-gradient(135deg,#0a3a6a,#1a6aaa); border:1px solid #4fc3f7;
            color:#4fc3f7; padding:12px 28px; border-radius:8px; font-size:14px;
            font-weight:600; cursor:pointer; white-space:nowrap;
            display:flex; align-items:center; gap:10px; }
.btn-walk:disabled { opacity:0.6; cursor:not-allowed; }

.progress-wrap { margin-top:12px; height:4px; background:#12151f; border-radius:2px; overflow:hidden; }
.progress-bar  { height:100%; transition:width 0.3s; border-radius:2px; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.6} }

.walk-stats { margin-top:12px; display:flex; align-items:center; gap:16px; flex-wrap:wrap; }
.s-found { color:#4caf50; font-weight:600; font-size:14px; }
.s-total { color:#555; font-size:13px; }
.btn-save-sel { background:#0a3a1a; border:1px solid #4caf50; color:#4caf50;
                padding:8px 20px; border-radius:6px; cursor:pointer; font-size:13px;
                font-weight:600; margin-left:auto; }
.btn-save-sel:disabled { opacity:0.4; cursor:not-allowed; }
.btn-disable  { background:none; border:1px solid #3a3a1a; color:#888;
                padding:3px 10px; border-radius:4px; cursor:pointer; font-size:12px; }

/* Results */
.results-header { display:flex; align-items:center; gap:12px; margin-bottom:16px; flex-wrap:wrap; }
.results-header h2 { margin:0; }
.badge-count { background:#1a2a3a; color:#4fc3f7; padding:2px 10px;
               border-radius:12px; font-size:12px; text-transform:none; letter-spacing:0; }
.filter-bar { display:flex; gap:8px; flex-wrap:wrap; }
.filter-input { background:#0a0d14; border:1px solid #252838; color:#ddd;
                padding:6px 10px; border-radius:6px; font-size:13px; min-width:160px; }
.filter-bar select { background:#0a0d14; border:1px solid #252838; color:#ddd;
                     padding:6px 10px; border-radius:6px; font-size:13px; }
.select-btns { display:flex; gap:6px; margin-left:auto; }
.btn-ghost { background:none; border:1px solid #252838; color:#666;
             padding:5px 12px; border-radius:4px; font-size:12px; cursor:pointer; }
.btn-ghost:hover { border-color:#4fc3f7; color:#4fc3f7; }

table { width:100%; border-collapse:collapse; font-size:12px; }
th { text-align:left; padding:7px 10px; color:#444; font-size:10px;
     text-transform:uppercase; border-bottom:1px solid #1a1d2a; }
td { padding:6px 10px; border-bottom:1px solid #12151f; vertical-align:middle; }
.th-check, .td-check { width:32px; text-align:center; }
.td-name { max-width:280px; }
.oid-name { display:block; color:#ccc; font-weight:500; margin-bottom:2px; }
.oid-code { display:block; color:#444; font-size:10px; }
.td-value { font-family:monospace; }
.num-val { color:#4fc3f7; font-weight:600; }
.str-val { color:#888; }
.td-type { min-width:140px; }
.type-select { background:#0a0d14; border:1px solid #252838; color:#ddd;
               padding:4px 8px; border-radius:4px; font-size:11px; width:100%; }
.type-info { color:#555; font-size:11px; }
.unit-input { background:#0a0d14; border:1px solid #1a1d2a; color:#888;
              padding:3px 8px; border-radius:4px; font-size:11px; width:60px; }

.row-selected td { background:rgba(79,195,247,0.06) !important; }

tr:hover td { background:rgba(255,255,255,0.02); }

/* Group badges */
.group-badge { padding:2px 7px; border-radius:3px; font-size:10px; font-weight:600; text-transform:uppercase; }
.grp-system      { background:#1a2a1a; color:#4caf50; }
.grp-interface   { background:#0a1a2e; color:#4fc3f7; }
.grp-cpu         { background:#2e1a0a; color:#ff9800; }
.grp-memory      { background:#1a0a2e; color:#aa55ff; }
.grp-ip          { background:#0a2a2a; color:#00bcd4; }
.grp-tcp         { background:#2a1a0a; color:#ff7043; }
.grp-host-resources { background:#1a2a2a; color:#80cbc4; }
.grp-vendor      { background:#2a2a0a; color:#cddc39; }
.grp-env         { background:#2a0a1a; color:#f06292; }
.grp-other       { background:#1a1a1a; color:#666; }

.vendor { padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600; text-transform:uppercase; }
.vendor-cisco    { background:#0a1f2e; color:#1a9fd4; }
.vendor-mikrotik { background:#2e0a0a; color:#e05555; }
.vendor-extreme  { background:#1a0a2e; color:#aa55ff; }
.vendor-ubiquiti { background:#2e1a0a; color:#ff7722; }
.vendor-linux    { background:#2e2a0a; color:#ddbb00; }

input[type=checkbox] { accent-color:#4fc3f7; width:14px; height:14px; cursor:pointer; }
input[type=checkbox]:disabled { opacity:0.3; cursor:not-allowed; }
.spinner { width:13px; height:13px; border:2px solid rgba(79,195,247,0.3);
           border-top-color:#4fc3f7; border-radius:50%;
           animation:spin 0.7s linear infinite; display:inline-block; }
@keyframes spin { to { transform:rotate(360deg); } }

/* ── Zavihki ── */
.tabs-bar { display:flex; gap:0; margin-bottom:16px; border-bottom:2px solid var(--border); }
.tab-btn { background:none; border:none; color:var(--text-dim); padding:10px 20px; cursor:pointer; font-size:13px; font-weight:500; border-bottom:2px solid transparent; margin-bottom:-2px; transition:all .15s; display:flex; align-items:center; gap:6px; }
.tab-btn:hover { color:var(--text-main); }
.tab-btn.active { color:var(--accent); border-bottom-color:var(--accent); font-weight:700; }
.tab-count { background:var(--accent-bg); color:var(--accent); border-radius:12px; padding:1px 7px; font-size:11px; }

/* ── Aktivni OID-i ── */
.active-header { display:flex; align-items:center; gap:12px; margin-bottom:16px; flex-wrap:wrap; }
.active-hint { font-size:12px; color:var(--text-dim); }
.empty-active { text-align:center; color:var(--text-dim); padding:2rem; font-size:13px; }
.row-disabled td { opacity:0.45; }
.last-val { color:var(--accent); font-family:monospace; font-size:12px; font-weight:600; }
.type-badge { font-size:10px; padding:1px 6px; border-radius:3px; }
.tb-template { background:#0a1f2e; color:#4fc3f7; }
.tb-custom   { background:#1a0a2e; color:#9c6fe0; }
.oid-actions { display:flex; gap:4px; white-space:nowrap; }
.btn-oid-edit, .btn-oid-toggle, .btn-oid-del, .btn-oid-save, .btn-oid-cancel {
  background:var(--bg-input); border:1px solid var(--border); border-radius:4px;
  padding:3px 7px; cursor:pointer; font-size:12px; }
.btn-oid-del:hover { border-color:#c0392b; color:#c0392b; }
.btn-oid-save:hover { border-color:#4caf50; color:#4caf50; }
.edit-inp { background:var(--bg-input); border:1px solid var(--accent); color:var(--text-main); border-radius:4px; padding:3px 6px; font-size:12px; width:120px; }
.edit-inp-sm { width:60px; }
.btn-ai-translate { background:linear-gradient(135deg,#1a2a4a,#0d47a1); border:1px solid var(--accent); color:var(--accent); padding:6px 14px; border-radius:6px; cursor:pointer; font-size:12px; font-weight:600; display:flex; align-items:center; gap:5px; }
.btn-ai-translate:hover:not(:disabled) { background:var(--accent); color:#000; }
.btn-ai-translate:disabled { opacity:0.5; cursor:not-allowed; }

.save-toast { position:fixed; bottom:24px; right:24px; background:#0a3a1a;
              border:1px solid #4caf50; color:#4caf50; padding:14px 24px;
              border-radius:8px; font-size:14px; font-weight:600;
              cursor:pointer; z-index:1000; animation:fadeIn 0.3s; }
@keyframes fadeIn { from{opacity:0;transform:translateY(10px)} to{opacity:1;transform:translateY(0)} }
</style>

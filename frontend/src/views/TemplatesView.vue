<template>
  <div class="templates-view">
    <div class="page-header">
      <h1>📋 Monitoring Templates</h1>
      <input ref="importInput" type="file" accept=".json" style="display:none" @change="importTemplate"/>
      <button class="btn-secondary" @click="$refs.importInput.click()">⬆ Import JSON</button>
      <button v-if="isAdmin" class="btn-primary" @click="openCreate">+ New template</button>
    </div>

    <!-- Seznam templateov -->
    <div class="templates-grid">
      <div v-for="t in templates" :key="t.id" class="template-card">
        <div class="template-header">
          <div class="template-title">
            <span class="template-name">{{ t.name }}</span>
            <span class="badge-vendor" v-if="t.vendor">{{ t.vendor }}</span>
            <span class="badge-type" v-if="t.device_type">{{ t.device_type }}</span>
            <span class="badge-public" v-if="t.is_public">public</span>
          </div>
          <div class="template-actions" v-if="isAdmin">
            <button class="btn-sm" @click="openEdit(t)">✏️</button>
            <button class="btn-sm btn-danger" @click="deleteTemplate(t)" title="Delete template">🗑️</button>
          </div>
        </div>
        <div class="template-desc">{{ t.description }}</div>
        <div class="template-meta">
          <span>📊 {{ t.oid_count }} OIDs</span>
          <span v-if="t.author">👤 {{ t.author }}</span>
          <span>📅 {{ new Date(t.created_at).toLocaleDateString() }}</span>
        </div>
        <div class="template-footer">
          <button class="btn-apply" @click="openApply(t)">▶ Apply to device</button>
          <button class="btn-detail" @click="openDetail(t)">🔍 Details</button>
          <button class="btn-export" @click="exportTemplate(t)" title="Izvozi kot JSON">⬇ Export</button>
        </div>
      </div>
      <div v-if="templates.length === 0" class="empty">No templates. Create the first one!</div>
    </div>

    <!-- Modal: Create/Edit -->
    <div v-if="showModal" class="modal-overlay" @click.self="showModal=false">
      <div class="modal">
        <h2>{{ editId ? 'Edit template' : 'New template' }}</h2>
        <div class="form-group">
          <label>Name *</label>
          <input v-model="form.name" placeholder="npr. Cisco Switch Basic" />
        </div>
        <div class="form-group">
          <label>Description</label>
          <textarea v-model="form.description" rows="2" placeholder="Brief description..."></textarea>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Vendor</label>
            <input v-model="form.vendor" placeholder="vmware, cisco, hp..." />
          </div>
          <div class="form-group">
            <label>Device type</label>
            <input v-model="form.device_type" placeholder="server, switch, router..." />
          </div>
        </div>
        <div class="form-group checkbox-group">
          <label><input type="checkbox" v-model="form.is_public" /> Public template (visible to all)</label>
        </div>
        <div class="modal-footer">
          <button class="btn-secondary" @click="showModal=false">Cancel</button>
          <button class="btn-primary" @click="saveTemplate">💾 Save</button>
        </div>
      </div>
    </div>

    <!-- Modal: Detail -->
    <div v-if="showDetail" class="modal-overlay" @click.self="showDetail=false">
      <div class="modal modal-wide">
        <h2>📋 {{ detail?.name }}</h2>
        <p class="detail-desc">{{ detail?.description }}</p>
        <table class="oid-table">
          <thead>
            <tr><th>OID</th><th>Name</th><th>Unit</th><th>Chart</th><th>Warn</th><th>Crit</th></tr>
          </thead>
          <tbody>
            <tr v-for="o in detail?.oids" :key="o.id">
              <td><code>{{ o.oid }}</code></td>
              <td>{{ o.name }}</td>
              <td>{{ o.unit || '—' }}</td>
              <td>{{ o.graph_type }}</td>
              <td>{{ o.threshold_warn || '—' }}</td>
              <td>{{ o.threshold_crit || '—' }}</td>
            </tr>
          </tbody>
        </table>
        <div class="modal-footer">
          <button class="btn-secondary" @click="showDetail=false">Close</button>
        </div>
      </div>
    </div>

    <!-- Modal: Apply -->
    <div v-if="showApply" class="modal-overlay" @click.self="showApply=false">
      <div class="modal">
        <h2>▶ Apply: {{ applyTemplate?.name }}</h2>
        <div class="form-group">
          <label>Select device</label>
          <select v-model="applyDeviceId">
            <option value="">— select device —</option>
            <option v-for="d in devices" :key="d.id" :value="d.id">
              {{ d.name }} ({{ d.ip_address }})
            </option>
          </select>
        </div>
        <div class="apply-options">
          <label class="opt-label">
            <input type="checkbox" v-model="applyOids" />
            <span>📊 Import OIDs <small>(enables monitoring)</small></span>
          </label>
          <label class="opt-label">
            <input type="checkbox" v-model="applyDashboard" />
            <span>🖥️ Import dashboard layout <small>(replaces existing)</small></span>
          </label>
        </div>
        <div v-if="applyResult" class="apply-result" :class="applyResult.ok ? 'ok' : 'err'">
          {{ applyResult.msg }}
        </div>
        <div class="modal-footer">
          <button class="btn-secondary" @click="showApply=false">Close</button>
          <button class="btn-primary" :disabled="!applyDeviceId || applying || (!applyOids && !applyDashboard)" @click="applyNow">
            {{ applying ? '⏳ Applying...' : '▶ Apply' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'

const templates = ref([])
const devices   = ref([])
const isAdmin   = ref(localStorage.getItem('role') === 'admin')

const showModal  = ref(false)
const showDetail = ref(false)
const showApply  = ref(false)
const editId     = ref(null)
const detail     = ref(null)
const applyTemplate  = ref(null)
const applyDeviceId  = ref('')
const applyResult    = ref(null)
const applying       = ref(false)
const applyOids      = ref(true)
const applyDashboard = ref(true)

const form = ref({ name:'', description:'', vendor:'', device_type:'', is_public:true })

async function load() {
  const r = await axios.get('/api/templates')
  templates.value = r.data
}
async function loadDevices() {
  const r = await axios.get('/api/devices')
  devices.value = r.data.filter(d => d.monitor_type === 'snmp')
}
function openCreate() {
  editId.value = null
  form.value = { name:'', description:'', vendor:'', device_type:'', is_public:true }
  showModal.value = true
}
function openEdit(t) {
  editId.value = t.id
  form.value = { name:t.name, description:t.description, vendor:t.vendor||'', device_type:t.device_type||'', is_public:t.is_public }
  showModal.value = true
}
async function saveTemplate() {
  if (!form.value.name) return alert('Name is required!')
  if (editId.value) {
    await axios.put(`/api/templates/${editId.value}`, form.value)
  } else {
    await axios.post('/api/templates', form.value)
  }
  showModal.value = false
  await load()
}
async function deleteTemplate(t) {
  if (!confirm(`Delete template "${t.name}"?`)) return
  await axios.delete(`/api/templates/${t.id}`)
  await load()
}
async function openDetail(t) {
  const r = await axios.get(`/api/templates/${t.id}`)
  detail.value = r.data
  showDetail.value = true
}
function openApply(t) {
  applyTemplate.value = t
  applyDeviceId.value = ''
  applyResult.value = null
  applyOids.value = true
  applyDashboard.value = true
  showApply.value = true
}
async function applyNow() {
  applying.value = true
  applyResult.value = null
  try {
    const r = await axios.post(
      `/api/templates/${applyTemplate.value.id}/apply/${applyDeviceId.value}`,
      null,
      { params: { apply_oids: applyOids.value, apply_dashboard: applyDashboard.value } }
    )
    const d = r.data
    let msg = `✅ Applied to ${d.device_name}!`
    if (applyOids.value) msg += ` OID-i: +${d.oids_added}.`
    if (applyDashboard.value) {
      if (d.layout_source === 'template') msg += ' Dashboard: ✓ from template.'
      else if (d.layout_source === 'ai')  msg += ' Dashboard: 🤖 AI generated.'
      else if (!d.layout_applied)         msg += ' Dashboard: ⚠ no layout (wait for poller to collect data).'
      else                                msg += ` Dashboard: ⚠ ${d.layout_source}`
    }
    applyResult.value = { ok:true, msg }
  } catch(e) {
    applyResult.value = { ok:false, msg:`❌ Error: ${e.response?.data?.detail || e.message}` }
  } finally {
    applying.value = false
  }
}
const exportTemplate = async (t) => {
  try {
    const r = await axios.get(`/api/templates/${t.id}/export`)
    const blob = new Blob([JSON.stringify(r.data, null, 2)], {type: 'application/json'})
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `template_${t.name.replace(/[^a-z0-9]/gi,'_').toLowerCase()}.json`
    a.click()
    URL.revokeObjectURL(url)
  } catch(e) { alert('Export error: ' + e.message) }
}
const importTemplate = async (e) => {
  const file = e.target.files[0]
  if (!file) return
  try {
    const text = await file.text()
    const data = JSON.parse(text)
    const r = await axios.post('/api/templates/import', data)
    if (r.data.error) { alert('Error: ' + r.data.error); return }
    alert(`✅ Template "${r.data.name}" imported (${r.data.oids} OIDs)`)
    await load()
  } catch(e) { alert('Import error: ' + e.message) }
  e.target.value = ''
}
onMounted(() => { load(); loadDevices() })
</script>

<style scoped>
.templates-view { padding: 24px; max-width: 1200px; margin: 0 auto; }
.page-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:24px; }
.page-header h1 { font-size:1.5rem; color:var(--text-primary); margin:0; }
.templates-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(340px,1fr)); gap:16px; }
.template-card { background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:16px; display:flex; flex-direction:column; gap:10px; }
.template-header { display:flex; justify-content:space-between; align-items:flex-start; }
.template-title { display:flex; flex-wrap:wrap; gap:6px; align-items:center; }
.template-name { font-weight:600; color:var(--text-primary); font-size:1rem; }
.badge-vendor { background:#6366f120; color:#6366f1; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.badge-type { background:#10b98120; color:#10b981; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.badge-public { background:#f59e0b20; color:#f59e0b; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.template-desc { color:var(--text-secondary); font-size:0.875rem; }
.template-meta { display:flex; gap:12px; font-size:0.8rem; color:var(--text-muted); }
.template-footer { display:flex; gap:8px; margin-top:4px; }
.btn-apply { flex:1; background:#6366f1; color:#fff; border:none; border-radius:6px; padding:8px; cursor:pointer; font-size:0.875rem; }
.btn-apply:hover { background:#4f46e5; }
.btn-export{background:var(--surface2);color:var(--text-dim);border:1px solid var(--border);border-radius:6px;padding:6px 10px;cursor:pointer;font-size:0.8rem;}
.btn-export:hover{border-color:#4fc3f7;color:#4fc3f7}
.btn-danger{background:#c62828;color:#fff;border:none;border-radius:6px;padding:6px 10px;cursor:pointer;font-size:1rem;line-height:1;transition:background 0.2s;}
.btn-danger:hover{background:#b71c1c;}
.btn-detail { background:transparent; border:1px solid var(--border); color:var(--text-secondary); border-radius:6px; padding:8px 12px; cursor:pointer; font-size:0.875rem; }
.btn-detail:hover { border-color:#6366f1; color:#6366f1; }
.template-actions { display:flex; gap:4px; }
.btn-sm { background:transparent; border:1px solid var(--border); border-radius:4px; padding:4px 8px; cursor:pointer; font-size:0.8rem; }
.btn-sm:hover { border-color:#6366f1; }
.btn-sm.btn-danger:hover { border-color:#ef4444; }
.empty { color:var(--text-muted); text-align:center; padding:40px; grid-column:1/-1; }
.modal-overlay { position:fixed; inset:0; background:#00000080; display:flex; align-items:center; justify-content:center; z-index:1000; }
.modal { background:var(--bg-card); border:1px solid var(--border); border-radius:12px; padding:24px; width:480px; max-width:95vw; }
.modal-wide { width:800px; }
.modal h2 { margin:0 0 16px; color:var(--text-primary); }
.form-group { margin-bottom:14px; }
.form-row { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.form-group label { display:block; font-size:0.85rem; color:var(--text-secondary); margin-bottom:4px; }
.form-group input, .form-group select, .form-group textarea { width:100%; background:var(--bg-input,#1e293b); border:1px solid var(--border); border-radius:6px; padding:8px 10px; color:var(--text-primary); font-size:0.9rem; box-sizing:border-box; }
.checkbox-group label { display:flex; align-items:center; gap:8px; cursor:pointer; }
.modal-footer { display:flex; justify-content:flex-end; gap:8px; margin-top:16px; }
.btn-primary { background:#6366f1; color:#fff; border:none; border-radius:6px; padding:8px 16px; cursor:pointer; }
.btn-primary:hover { background:#4f46e5; }
.btn-primary:disabled { opacity:0.5; cursor:not-allowed; }
.btn-secondary { background:transparent; border:1px solid var(--border); color:var(--text-secondary); border-radius:6px; padding:8px 16px; cursor:pointer; }
.oid-table { width:100%; border-collapse:collapse; font-size:0.85rem; margin-top:8px; }
.oid-table th { text-align:left; padding:8px; border-bottom:1px solid var(--border); color:var(--text-secondary); }
.oid-table td { padding:8px; border-bottom:1px solid var(--border)20; color:var(--text-primary); }
.oid-table code { font-size:0.75rem; color:#6366f1; }
.apply-result { padding:10px; border-radius:6px; font-size:0.9rem; }
.apply-options { display:flex; flex-direction:column; gap:8px; margin:12px 0; padding:12px; background:var(--bg-input,#1e293b); border-radius:8px; border:1px solid var(--border); }
.opt-label { display:flex; align-items:center; gap:10px; cursor:pointer; font-size:0.9rem; color:var(--text-primary); }
.opt-label input[type=checkbox] { width:16px; height:16px; cursor:pointer; flex-shrink:0; }
.opt-label small { color:var(--text-secondary); font-size:0.78rem; }
.apply-result.ok { background:#10b98120; color:#10b981; }
.apply-result.err { background:#ef444420; color:#ef4444; }
.detail-desc { color:var(--text-secondary); margin-bottom:12px; }
</style>

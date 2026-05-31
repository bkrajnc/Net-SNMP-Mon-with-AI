<template>
  <div class="wizard-wrap">
    <div class="wizard-card">
      <!-- Header -->
      <div class="wizard-header">
        <button class="btn-back" @click="$router.push('/templates')">← Templates</button>
        <h1>🧙 Template Wizard</h1>
        <div class="steps">
          <div v-for="s in 4" :key="s" class="step" :class="{active: step===s, done: step>s}">{{ s }}</div>
        </div>
      </div>

      <!-- Korak 1: Povezava -->
      <div v-if="step===1" class="wizard-body">
        <h2>1. Podatki naprave</h2>
        <p class="hint">Enter SNMP data for the device you want to scan</p>
        <div class="form-group">
          <label>IP address *</label>
          <input v-model="scan.ip" placeholder="npr. 192.168.1.10" @keyup.enter="startScan" />
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Community string</label>
            <input v-model="scan.community" placeholder="public" />
          </div>
          <div class="form-group">
            <label>SNMP version</label>
            <select v-model="scan.version">
              <option value="1">v1</option>
              <option value="2c">v2c</option>
              <option value="3">v3</option>
            </select>
          </div>
        </div>
        <div v-if="scanError" class="error-box">❌ {{ scanError }}</div>
        <div class="wizard-footer">
          <button class="btn-primary" @click="startScan" :disabled="!scan.ip || scanning">
            {{ scanning ? '⏳ Scanning...' : '🔍 Start scan' }}
          </button>
        </div>
      </div>

      <!-- Korak 2: Skeniranje -->
      <div v-if="step===2" class="wizard-body center">
        <div class="scan-anim">📡</div>
        <h2>Scanning device...</h2>
        <p class="hint">SNMP Walk on {{ scan.ip }} — this may take 30-60 seconds</p>
        <div class="progress-bar"><div class="progress-fill" :style="{width: scanProgress+'%'}"></div></div>
        <p class="scan-status">{{ scanStatus }}</p>
      </div>

      <!-- Korak 3: AI analiza + izbor OID-ov -->
      <div v-if="step===3" class="wizard-body">
        <div class="device-detected">
          <div class="device-icon">{{ vendorIcon(aiResult?.vendor) }}</div>
          <div>
            <h2>{{ aiResult?.device_name }}</h2>
            <p class="hint">{{ aiResult?.description }}</p>
            <div class="badges">
              <span class="badge-vendor">{{ aiResult?.vendor }}</span>
              <span class="badge-type">{{ aiResult?.device_type }}</span>
              <span class="badge-count">{{ scanResult?.count }} OID-ov najdenih</span>
            </div>
          </div>
        </div>

        <div class="oid-select-header">
          <h3>Recommended OIDs for monitoring</h3>
          <div class="select-actions">
            <button class="btn-sm" @click="selectAll">Vse</button>
            <button class="btn-sm" @click="selectNone">Nič</button>
          </div>
        </div>

        <div class="oid-list">
          <div v-for="o in selectedOids" :key="o.oid" class="oid-row" :class="{selected: o.selected}">
            <input type="checkbox" v-model="o.selected" />
            <div class="oid-info">
              <div class="oid-name">{{ o.name }}</div>
              <code class="oid-code">{{ o.oid }}</code>
              <span class="oid-reason">{{ o.reason }}</span>
            </div>
            <div class="oid-meta">
              <span class="badge-graph">{{ o.graph_type }}</span>
              <span v-if="o.unit" class="badge-unit">{{ o.unit }}</span>
            </div>
          </div>
        </div>

        <div class="wizard-footer">
          <button class="btn-secondary" @click="step=1">← Back</button>
          <button class="btn-primary" @click="step=4" :disabled="!selectedOids.filter(o=>o.selected).length">
            Next ({{ selectedOids.filter(o=>o.selected).length }} OIDs) →
          </button>
        </div>
      </div>

      <!-- Korak 4: Shrani template -->
      <div v-if="step===4" class="wizard-body">
        <h2>4. Save template</h2>
        <div class="form-group">
          <label>Template name *</label>
          <input v-model="tmpl.name" :placeholder="aiResult?.device_name || 'Ime templatea'" />
        </div>
        <div class="form-group">
          <label>Description</label>
          <textarea v-model="tmpl.description" rows="2" :placeholder="aiResult?.description" />
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Vendor</label>
            <input v-model="tmpl.vendor" />
          </div>
          <div class="form-group">
            <label>Device type</label>
            <input v-model="tmpl.device_type" />
          </div>
        </div>
        <div class="form-group checkbox-group">
          <label><input type="checkbox" v-model="tmpl.is_public" /> Public template</label>
        </div>

        <div class="summary-box">
          <strong>📊 {{ selectedOids.filter(o=>o.selected).length }} OID-ov will be saved</strong>
          <div class="summary-oids">
            <span v-for="o in selectedOids.filter(o=>o.selected)" :key="o.oid" class="oid-chip">{{ o.name }}</span>
          </div>
        </div>

        <div v-if="saveError" class="error-box">❌ {{ saveError }}</div>
        <div v-if="saveOk" class="success-box">✅ Template saved! Redirecting...</div>

        <div class="wizard-footer">
          <button class="btn-secondary" @click="step=3">← Back</button>
          <button class="btn-primary" @click="saveTemplate" :disabled="!tmpl.name || saving">
            {{ saving ? '⏳ Saving...' : '💾 Save template' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import { useRouter } from 'vue-router'

const router = useRouter()
const step = ref(1)
const scan = ref({ ip:'', community:'public', version:'2c' })
const scanError = ref('')
const scanning = ref(false)
const scanProgress = ref(0)
const scanStatus = ref('Establishing connection...')
const scanResult = ref(null)
const aiResult = ref(null)
const selectedOids = ref([])
const saving = ref(false)
const saveError = ref('')
const saveOk = ref(false)
const tmpl = ref({ name:'', description:'', vendor:'', device_type:'', is_public:true })

async function startScan() {
  if (!scan.value.ip) return
  scanError.value = ''
  scanning.value = true
  step.value = 2
  scanProgress.value = 10
  scanStatus.value = 'Sending SNMP Walk request...'

  // Progress animacija
  const timer = setInterval(() => {
    if (scanProgress.value < 80) scanProgress.value += 5
  }, 2000)

  try {
    scanStatus.value = 'Reading device OIDs...'
    const r = await axios.post('/api/templates/wizard/scan', scan.value)
    clearInterval(timer)

    if (r.data.error) {
      scanError.value = r.data.error
      step.value = 1
      scanning.value = false
      return
    }

    scanResult.value = r.data
    scanProgress.value = 85
    scanStatus.value = `Najdenih ${r.data.count} OID-ov — AI analyzing...`

    // AI analiza
    const ai = await axios.post('/api/ai/wizard/analyze', { oids: r.data.oids })
    scanProgress.value = 100
    aiResult.value = ai.data

    // Pripravi OID-e za izbor
    selectedOids.value = (ai.data.recommended_oids || []).map(o => ({ ...o, selected: true }))

    // Prefill template forme
    tmpl.value.name = ai.data.device_name || ''
    tmpl.value.description = ai.data.description || ''
    tmpl.value.vendor = ai.data.vendor || ''
    tmpl.value.device_type = ai.data.device_type || ''

    step.value = 3
  } catch(e) {
    clearInterval(timer)
    scanError.value = e.message
    step.value = 1
  } finally {
    scanning.value = false
  }
}

function selectAll() { selectedOids.value.forEach(o => o.selected = true) }
function selectNone() { selectedOids.value.forEach(o => o.selected = false) }

function vendorIcon(vendor) {
  const icons = { ubiquiti:'📡', vmware:'🖥️', cisco:'🔵', hp:'🖨️', extreme:'🔀', mikrotik:'🛜' }
  return icons[vendor?.toLowerCase()] || '📦'
}

async function saveTemplate() {
  if (!tmpl.value.name) return
  saving.value = true
  saveError.value = ''
  try {
    // Ustvari template
    const r = await axios.post('/api/templates', tmpl.value)
    const templateId = r.data.id

    // Dodaj OID-e — najprej ustvari oid_templates zapise
    const chosen = selectedOids.value.filter(o => o.selected)
    for (const o of chosen) {
      // Ustvari ali najdi oid_template
      const ot = await axios.post('/api/oid/template', {
        name: o.name,
        oid: o.oid,
        unit: o.unit || '',
        vendor: tmpl.value.vendor,
        description: o.reason || ''
      })
      // Dodaj v template
      await axios.post(`/api/templates/${templateId}/oids`, {
        oid_template_id: ot.data.id,
        graph_type: o.graph_type,
        display_order: chosen.indexOf(o)
      })
    }

    saveOk.value = true
    setTimeout(() => router.push('/templates'), 1500)
  } catch(e) {
    saveError.value = e.response?.data?.detail || e.message
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.wizard-wrap { min-height:100vh; display:flex; align-items:flex-start; justify-content:center; padding:32px 16px; }
.wizard-card { background:var(--bg-card); border:1px solid var(--border); border-radius:14px; width:100%; max-width:760px; overflow:hidden; }
.wizard-header { padding:20px 24px; border-bottom:1px solid var(--border); display:flex; align-items:center; gap:16px; }
.wizard-header h1 { font-size:1.3rem; margin:0; flex:1; }
.steps { display:flex; gap:8px; }
.step { width:28px; height:28px; border-radius:50%; border:2px solid var(--border); display:flex; align-items:center; justify-content:center; font-size:0.8rem; color:var(--text-muted); }
.step.active { border-color:#6366f1; color:#6366f1; font-weight:700; }
.step.done { background:#6366f1; border-color:#6366f1; color:#fff; }
.wizard-body { padding:24px; }
.wizard-body.center { text-align:center; padding:48px 24px; }
.wizard-footer { display:flex; justify-content:flex-end; gap:10px; margin-top:24px; padding-top:16px; border-top:1px solid var(--border); }
.form-group { margin-bottom:14px; }
.form-row { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.form-group label { display:block; font-size:0.85rem; color:var(--text-secondary); margin-bottom:4px; }
.form-group input, .form-group select, .form-group textarea { width:100%; background:var(--bg-input,#1e293b); border:1px solid var(--border); border-radius:6px; padding:8px 10px; color:var(--text-primary); font-size:0.9rem; box-sizing:border-box; }
.hint { color:var(--text-secondary); font-size:0.9rem; margin-bottom:20px; }
.scan-anim { font-size:4rem; margin-bottom:16px; animation: pulse 1.5s infinite; }
@keyframes pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.1)} }
.progress-bar { height:8px; background:var(--border); border-radius:4px; margin:16px 0; overflow:hidden; }
.progress-fill { height:100%; background:#6366f1; border-radius:4px; transition:width 0.5s; }
.scan-status { color:var(--text-secondary); font-size:0.9rem; }
.device-detected { display:flex; gap:16px; align-items:flex-start; margin-bottom:20px; padding:16px; background:var(--bg-input,#1e293b); border-radius:10px; }
.device-icon { font-size:3rem; }
.device-detected h2 { margin:0 0 4px; }
.badges { display:flex; gap:8px; flex-wrap:wrap; margin-top:8px; }
.badge-vendor { background:#6366f120; color:#6366f1; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.badge-type { background:#10b98120; color:#10b981; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.badge-count { background:#f59e0b20; color:#f59e0b; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.badge-graph { background:#3b82f620; color:#3b82f6; border-radius:4px; padding:2px 6px; font-size:0.72rem; }
.badge-unit { background:#8b5cf620; color:#8b5cf6; border-radius:4px; padding:2px 6px; font-size:0.72rem; }
.oid-select-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; }
.oid-select-header h3 { margin:0; font-size:1rem; }
.select-actions { display:flex; gap:6px; }
.btn-sm { background:transparent; border:1px solid var(--border); color:var(--text-secondary); border-radius:4px; padding:4px 10px; cursor:pointer; font-size:0.8rem; }
.btn-sm:hover { border-color:#6366f1; color:#6366f1; }
.oid-list { max-height:380px; overflow-y:auto; border:1px solid var(--border); border-radius:8px; }
.oid-row { display:flex; align-items:center; gap:12px; padding:10px 14px; border-bottom:1px solid var(--border)40; cursor:pointer; transition:background 0.15s; }
.oid-row:last-child { border-bottom:none; }
.oid-row:hover { background:var(--bg-input,#1e293b); }
.oid-row.selected { background:#6366f108; }
.oid-row input[type=checkbox] { flex-shrink:0; width:16px; height:16px; cursor:pointer; }
.oid-info { flex:1; min-width:0; }
.oid-name { font-weight:500; color:var(--text-primary); font-size:0.9rem; }
.oid-code { font-size:0.75rem; color:#6366f1; display:block; }
.oid-reason { font-size:0.78rem; color:var(--text-muted); }
.oid-meta { display:flex; flex-direction:column; gap:4px; align-items:flex-end; flex-shrink:0; }
.summary-box { background:var(--bg-input,#1e293b); border-radius:8px; padding:14px; margin-top:16px; }
.summary-oids { display:flex; flex-wrap:wrap; gap:6px; margin-top:8px; }
.oid-chip { background:#6366f120; color:#6366f1; border-radius:4px; padding:2px 8px; font-size:0.75rem; }
.error-box { background:#ef444420; color:#ef4444; border-radius:6px; padding:10px; margin-top:12px; font-size:0.9rem; }
.success-box { background:#10b98120; color:#10b981; border-radius:6px; padding:10px; margin-top:12px; font-size:0.9rem; }
.checkbox-group label { display:flex; align-items:center; gap:8px; cursor:pointer; }
.btn-back { background:transparent; border:1px solid var(--border); color:var(--text-secondary); border-radius:6px; padding:6px 12px; cursor:pointer; font-size:0.85rem; }
.btn-primary { background:#6366f1; color:#fff; border:none; border-radius:6px; padding:10px 20px; cursor:pointer; font-size:0.9rem; }
.btn-primary:hover { background:#4f46e5; }
.btn-primary:disabled { opacity:0.5; cursor:not-allowed; }
.btn-secondary { background:transparent; border:1px solid var(--border); color:var(--text-secondary); border-radius:6px; padding:10px 20px; cursor:pointer; }
</style>

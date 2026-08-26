<template>
  <div class="wizard-overlay" @click.self="$emit('close')">
    <div class="wizard-modal">

      <!-- Header -->
      <div class="wiz-header">
        <div class="wiz-header-left">
          <span class="wiz-icon">🧙</span>
          <div>
            <h2 class="wiz-title">Device wizard</h2>
            <p class="wiz-subtitle">{{ device?.name }} — device not recognized</p>
          </div>
        </div>
        <button class="wiz-close" @click="$emit('close')">✕</button>
      </div>

      <!-- Steps -->
      <div class="wiz-steps">
        <div v-for="(s, i) in steps" :key="i"
             class="wiz-step" :class="{ active: step === i, done: step > i }">
          <span class="step-num">{{ step > i ? '✓' : i+1 }}</span>
          <span class="step-label">{{ s }}</span>
        </div>
      </div>

      <!-- Loading -->
      <div v-if="loading" class="wiz-loading">
        <span class="spin">↻</span> Loading device data...
      </div>

      <!-- ══ STEP 0: Info + AI ══ -->
      <div v-else-if="step === 0" class="wiz-body">
        <h3 class="step-title">📋 Device information</h3>

        <div class="info-grid">
          <div class="info-row"><span class="info-lbl">Name</span><span class="info-val">{{ device?.name }}</span></div>
          <div class="info-row"><span class="info-lbl">SNMP</span><span class="info-val">v{{ device?.snmp_version }}</span></div>
          <div class="info-row" v-if="device?.sys_object_id">
            <span class="info-lbl">sysObjectID</span><code class="info-val">{{ device.sys_object_id }}</code>
          </div>
          <div class="info-row" v-if="sysDescr">
            <span class="info-lbl">sysDescr</span><span class="info-val highlight">{{ sysDescr }}</span>
          </div>
          <div class="info-row" v-if="sysName">
            <span class="info-lbl">sysName</span><span class="info-val">{{ sysName }}</span>
          </div>
        </div>

        <!-- AI sekcija -->
        <div class="ai-section">
          <div class="ai-header">
            <span class="ai-icon">🤖</span>
            <span class="ai-title">AI device analysis</span>
            <span class="ai-badge" :class="aiTokenOk ? 'badge-ok' : 'badge-warn'">
              {{ aiTokenOk ? '✓ Token configured' : '⚠ Token not configured' }}
            </span>
          </div>

          <!-- Token vnos -->
          <div v-if="!aiTokenOk" class="token-wrap">
            <p class="token-hint">Enter your Anthropic API key for AI device analysis:</p>
            <div class="token-row">
              <input v-model="tempToken" :type="showToken ? 'text' : 'password'"
                     class="token-inp" placeholder="sk-ant-api03-..."/>
              <button class="btn-eye" @click="showToken=!showToken">{{ showToken ? '🙈' : '👁' }}</button>
              <button class="btn-save-token" @click="saveToken" :disabled="!tempToken || savingToken">
                <span v-if="savingToken" class="spin">↻</span> Save
              </button>
            </div>
          </div>

          <div v-if="aiTokenOk && !aiResult" class="ai-actions">
            <select v-if="aiModels.length" v-model="aiModel" class="ai-model-sel">
              <option v-for="m in aiModels" :key="m.id" :value="m.id">{{ m.label }} — {{ m.tier }}</option>
            </select>
            <button class="btn-ai" @click="runAiAnalysis" :disabled="aiLoading">
              <span v-if="aiLoading" class="spin">↻</span>
              {{ aiLoading ? 'Analyzing...' : '🤖 Analyze with AI' }}
            </button>
            <span class="ai-hint">AI will analyze the device and suggest monitoring settings</span>
          </div>

          <div v-if="aiResult" class="ai-result">
            <div class="ai-summary">{{ aiResult.summary }}</div>
            <div class="ai-role"><strong>Role:</strong> {{ aiResult.device_role }}</div>
            <div v-if="aiResult.recommendations?.length" class="ai-list">
              <div class="ai-list-title">💡 Recommendations</div>
              <div v-for="r in aiResult.recommendations" :key="r" class="ai-item">• {{ r }}</div>
            </div>
            <div v-if="aiResult.security_notes?.length" class="ai-list ai-sec">
              <div class="ai-list-title">🔒 Security notes</div>
              <div v-for="r in aiResult.security_notes" :key="r" class="ai-item">• {{ r }}</div>
            </div>
            <div v-if="aiResult.missing_oids?.length" class="ai-list ai-oids-list">
              <div class="ai-list-title">📊 AI suggests monitoring</div>
              <div v-for="r in aiResult.missing_oids" :key="r" class="ai-item">• {{ r }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- ══ STEP 1: Identifikacija ══ -->
      <div v-else-if="step === 1" class="wiz-body">
        <h3 class="step-title">🏷️ Device identification</h3>

        <!-- Obstoječi profili -->
        <div class="profile-section">
          <label class="field-lbl">Select existing vendor profile</label>
          <div class="profile-grid">
            <div v-for="p in vendorProfiles" :key="p.id"
                 class="profile-card" :class="{ selected: selectedProfile?.id === p.id }"
                 @click="selectProfile(p)">
              <span class="profile-vendor" :class="'vendor vendor-'+p.vendor?.toLowerCase()">{{ p.vendor }}</span>
              <span class="profile-type">{{ p.device_type }}</span>
              <span class="profile-desc">{{ p.description }}</span>
            </div>
          </div>
        </div>

        <div class="divider-or"><span>or define manually</span></div>

        <!-- Ročni vnos -->
        <div class="manual-section">
          <div class="field-row">
            <label class="field-lbl">Vendor</label>
            <select v-model="form.vendor" class="field-inp">
              <option value="">— select —</option>
              <option value="cisco">Cisco</option>
              <option value="extreme">Extreme Networks</option>
              <option value="mikrotik">MikroTik</option>
              <option value="ubiquiti">Ubiquiti</option>
              <option value="hpe">HPE</option>
              <option value="juniper">Juniper</option>
              <option value="fortinet">Fortinet</option>
              <option value="apc">APC</option>
              <option value="net-snmp">Linux/Net-SNMP</option>
              <option value="vmware">VMware</option>
              <option value="other">Drugo</option>
            </select>
          </div>
          <div class="field-row">
            <label class="field-lbl">Device type</label>
            <select v-model="form.device_type" class="field-inp">
              <option value="">— select —</option>
              <option value="switch">Switch (L2)</option>
              <option value="switch-l3">Switch (L3)</option>
              <option value="router">Router</option>
              <option value="firewall">Firewall</option>
              <option value="ap">Access Point</option>
              <option value="server">Server</option>
              <option value="ups">UPS</option>
              <option value="printer">Printer</option>
              <option value="camera">IP Camera</option>
              <option value="other">Drugo</option>
            </select>
          </div>
          <div class="field-row">
            <label class="field-lbl">Description (optional)</label>
            <input v-model="form.description" class="field-inp" placeholder="npr. Ubiquiti EdgeSwitch 8XP"/>
          </div>
        </div>

        <!-- Shrani kot profil -->
        <div class="save-profile-row" v-if="device?.sys_object_id">
          <label class="checkbox-lbl">
            <input type="checkbox" v-model="form.save_as_profile"/>
            Save as vendor profile for future devices with this sysObjectID
            <code>{{ device.sys_object_id }}</code>
          </label>
        </div>
      </div>

      <!-- ══ STEP 2: OID aktivacija ══ -->
      <div v-else-if="step === 2" class="wiz-body">
        <h3 class="step-title">📊 Monitoring activation</h3>
        <p class="step-desc">Select which OIDs to actively monitor (Tier 1 — long-term storage):</p>

        <!-- Whitelist predlog -->
        <div class="oid-section" v-if="suggestedOids.length">
          <div class="oid-section-title">
            ✅ Recommended OIDs
            <button class="btn-select-all" @click="selectAllSuggested">Select all</button>
          </div>
          <div class="oid-list">
            <div v-for="o in suggestedOids" :key="o.oid" class="oid-item"
                 :class="{ 'oid-active': selectedOids.includes(o.oid) }"
                 @click="toggleOid(o.oid)">
              <input type="checkbox" :checked="selectedOids.includes(o.oid)" @click.stop="toggleOid(o.oid)"/>
              <span class="oid-name">{{ o.name || o.oid }}</span>
              <code class="oid-code">{{ o.oid }}</code>
              <span class="oid-reason">{{ o.reason }}</span>
            </div>
          </div>
        </div>

        <!-- Katalog (discovery rezultati) -->
        <div class="oid-section" v-if="catalogOids.length">
          <div class="oid-section-title">
            📋 Device catalog ({{ catalogOids.length }} OIDs)
            <input v-model="oidSearch" class="oid-search" placeholder="Search OIDs..."/>
          </div>
          <div class="oid-list catalog-list">
            <div v-for="o in filteredCatalog" :key="o.oid" class="oid-item"
                 :class="{ 'oid-active': selectedOids.includes(o.oid) }"
                 @click="toggleOid(o.oid)">
              <input type="checkbox" :checked="selectedOids.includes(o.oid)" @click.stop="toggleOid(o.oid)"/>
              <span class="oid-cat-badge" :class="'cat-'+o.category">{{ o.category || 'other' }}</span>
              <code class="oid-code">{{ o.oid }}</code>
              <span class="oid-val-preview">{{ o.raw_value?.slice(0,40) }}</span>
            </div>
          </div>
        </div>

        <!-- Tier 2 deaktivacija -->
        <div class="tier2-row">
          <label class="checkbox-lbl">
            <input type="checkbox" v-model="form.deactivate_tier2"/>
            Deactivate all Tier 2 OIDs for this device (recommended — reduces DB load)
          </label>
        </div>

        <div class="selected-summary">
          <span class="sel-count">{{ selectedOids.length }} OIDs selected for active monitoring</span>
        </div>
      </div>

      <!-- ══ STEP 3: Summary ══ -->
      <div v-else-if="step === 3" class="wiz-body">
        <h3 class="step-title">✅ Summary</h3>

        <div class="summary-grid">
          <div class="sum-row"><span class="sum-lbl">Device</span><span class="sum-val">{{ device?.name }}</span></div>
          <div class="sum-row"><span class="sum-lbl">Vendor</span>
            <span class="sum-val vendor" :class="'vendor vendor-'+form.vendor">{{ form.vendor || '—' }}</span>
          </div>
          <div class="sum-row"><span class="sum-lbl">Tip</span><span class="sum-val">{{ form.device_type || '—' }}</span></div>
          <div class="sum-row"><span class="sum-lbl">Active OIDs</span>
            <span class="sum-val ok">{{ selectedOids.length }} OID-ov</span>
          </div>
          <div class="sum-row" v-if="form.save_as_profile">
            <span class="sum-lbl">Vendor profil</span>
            <span class="sum-val ok">✓ Will be saved</span>
          </div>
          <div class="sum-row" v-if="form.deactivate_tier2">
            <span class="sum-lbl">Tier 2</span>
            <span class="sum-val warn">Deactivated</span>
          </div>
        </div>

        <div v-if="saveError" class="save-error">❌ {{ saveError }}</div>
        <div v-if="saveSuccess" class="save-success">✅ Wizard completed successfully!</div>
      </div>

      <!-- Footer / navigacija -->
      <div class="wiz-footer">
        <button class="btn-back" @click="prevStep" v-if="step > 0 && !saveSuccess">← Back</button>
        <div class="wiz-footer-right">
          <button v-if="step < steps.length - 1" class="btn-next" @click="nextStep"
                  :disabled="!canProceed">
            Next →
          </button>
          <button v-if="step === steps.length - 1 && !saveSuccess"
                  class="btn-finish" @click="applyWizard" :disabled="saving">
            <span v-if="saving" class="spin">↻</span>
            ✅ Complete wizard
          </button>
          <button v-if="saveSuccess" class="btn-finish" @click="$emit('done')">
            Close ✕
          </button>
        </div>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const props = defineProps({ deviceId: Number })
const emit = defineEmits(['close', 'done'])

// ── State ──
const loading      = ref(true)
const step         = ref(0)
const steps        = ['Info & AI', 'Identifikacija', 'OID Monitoring', 'Summary']
const device       = ref(null)
const sysDescr     = ref('')
const sysName      = ref('')
const vendorProfiles = ref([])
const discoveryResults = ref([])
const activeOids   = ref([])
const whitelist    = ref([])
const selectedProfile = ref(null)
const selectedOids = ref([])
const oidSearch    = ref('')
const aiResult     = ref(null)
const aiLoading    = ref(false)
const aiTokenOk    = ref(false)
const aiModels     = ref([])
const aiModel      = ref('')
const tempToken    = ref('')
const showToken    = ref(false)
const savingToken  = ref(false)
const saving       = ref(false)
const saveError    = ref('')
const saveSuccess  = ref(false)

const form = ref({
  vendor: '',
  device_type: '',
  description: '',
  save_as_profile: true,
  deactivate_tier2: true,
})

// ── Load ──
onMounted(async () => {
  try {
    const [wizData, tokenStatus, models] = await Promise.all([
      axios.get(`/api/wizard/${props.deviceId}`),
      axios.get('/api/system/ai-status').catch(() => ({ data: { configured: false } })),
      axios.get('/api/system/ai-models').catch(() => ({ data: { models: [], default: '' } }))
    ])

    const d = wizData.data
    device.value         = d.device
    vendorProfiles.value = d.vendor_profiles
    discoveryResults.value = d.discovery_results
    activeOids.value     = d.active_oids
    whitelist.value      = d.whitelist
    aiTokenOk.value      = tokenStatus.data.configured
    aiModels.value       = models.data.models || []
    aiModel.value        = models.data.default || aiModels.value[0]?.id || ''

    // sysDescr/sysName come from the active_oids metrics
    // Prefill the form from the device
    form.value.vendor      = d.device.vendor || ''
    form.value.device_type = d.device.device_type || ''

    // Auto-select suggested OIDs
    selectedOids.value = suggestedOids.value.map(o => o.oid)

  } catch(e) {
    console.error('Wizard load error:', e)
  } finally {
    loading.value = false
  }
})

// ── Computed ──
const suggestedOids = computed(() => {
  const wl = whitelist.value.map(w => w.oid_prefix)
  return discoveryResults.value
    .filter(o => wl.some(prefix => o.oid.startsWith(prefix)))
    .map(o => ({
      oid: o.oid,
      name: o.oid,
      reason: whitelist.value.find(w => o.oid.startsWith(w.oid_prefix))?.reason || ''
    }))
    .slice(0, 30)
})

const catalogOids = computed(() =>
  discoveryResults.value.filter(o =>
    !suggestedOids.value.some(s => s.oid === o.oid)
  )
)

const filteredCatalog = computed(() => {
  if (!oidSearch.value) return catalogOids.value.slice(0, 50)
  const q = oidSearch.value.toLowerCase()
  return catalogOids.value
    .filter(o => o.oid.includes(q) || (o.raw_value||'').toLowerCase().includes(q) || (o.category||'').includes(q))
    .slice(0, 50)
})

const canProceed = computed(() => {
  if (step.value === 1) return !!(form.value.vendor && form.value.device_type)
  return true
})

// ── Methods ──
function selectProfile(p) {
  selectedProfile.value = p
  form.value.vendor      = p.vendor
  form.value.device_type = p.device_type
  form.value.description = p.description
}

function toggleOid(oid) {
  const idx = selectedOids.value.indexOf(oid)
  if (idx >= 0) selectedOids.value.splice(idx, 1)
  else selectedOids.value.push(oid)
}

function selectAllSuggested() {
  suggestedOids.value.forEach(o => {
    if (!selectedOids.value.includes(o.oid)) selectedOids.value.push(o.oid)
  })
}

function nextStep() {
  if (step.value < steps.length - 1) step.value++
}
function prevStep() {
  if (step.value > 0) step.value--
}

async function runAiAnalysis() {
  aiLoading.value = true
  try {
    const r = await axios.post(`/api/ai/analyze/${props.deviceId}`, { model: aiModel.value })
    aiResult.value = r.data
  } catch(e) {
    aiResult.value = { summary: '❌ AI analysis failed: ' + (e.response?.data?.detail || e.message) }
  } finally {
    aiLoading.value = false
  }
}

async function saveToken() {
  savingToken.value = true
  try {
    await axios.put('/api/system/ai-token', { token: tempToken.value })
    // Posodobi AI assistant env
    await axios.put('/api/notify/config', {}) // dummy klic da se osveži
    aiTokenOk.value = true
    tempToken.value = ''
  } catch(e) {
    alert('Error saving token: ' + e.message)
  } finally {
    savingToken.value = false
  }
}

async function applyWizard() {
  saving.value = true
  saveError.value = ''
  try {
    await axios.post(`/api/wizard/${props.deviceId}/apply`, {
      vendor:           form.value.vendor,
      device_type:      form.value.device_type,
      description:      form.value.description,
      save_as_profile:  form.value.save_as_profile,
      sys_object_id:    device.value?.sys_object_id,
      activate_oids:    selectedOids.value,
      deactivate_tier2: form.value.deactivate_tier2,
    })
    saveSuccess.value = true
  } catch(e) {
    saveError.value = e.response?.data?.detail || e.message
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.wizard-overlay {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.75);
  backdrop-filter: blur(4px);
  z-index: 500;
  display: flex; align-items: center; justify-content: center;
  padding: 1rem;
}

.wizard-modal {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 14px;
  width: 100%; max-width: 780px;
  max-height: 90vh;
  display: flex; flex-direction: column;
  box-shadow: 0 24px 64px rgba(0,0,0,0.5);
  overflow: hidden;
}

/* Header */
.wiz-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 1.2rem 1.5rem;
  border-bottom: 1px solid var(--border);
  background: var(--bg-nav);
}
.wiz-header-left { display: flex; align-items: center; gap: 1rem; }
.wiz-icon { font-size: 2rem; }
.wiz-title { font-size: 1.1rem; font-weight: 700; color: var(--text-main); margin: 0; }
.wiz-subtitle { font-size: 0.8rem; color: var(--text-dim); margin: 0; }
.wiz-close { background: none; border: none; color: var(--text-dim); font-size: 1.2rem; cursor: pointer; padding: 0.25rem; }
.wiz-close:hover { color: var(--text-main); }

/* Steps */
.wiz-steps {
  display: flex; gap: 0;
  border-bottom: 1px solid var(--border);
  background: var(--bg-input);
}
.wiz-step {
  display: flex; align-items: center; gap: 0.5rem;
  padding: 0.75rem 1.2rem;
  font-size: 0.8rem; color: var(--text-dim);
  border-right: 1px solid var(--border);
  transition: background 0.15s;
}
.wiz-step.active { background: var(--accent-bg); color: var(--accent); font-weight: 600; }
.wiz-step.done { color: #4caf50; }
.step-num { background: var(--bg-card); border: 1px solid var(--border); border-radius: 50%; width: 22px; height: 22px; display: flex; align-items: center; justify-content: center; font-size: 0.7rem; font-weight: 700; flex-shrink: 0; }
.wiz-step.active .step-num { background: var(--accent); color: #000; border-color: var(--accent); }
.wiz-step.done .step-num { background: #4caf50; color: #000; border-color: #4caf50; }

/* Body */
.wiz-body {
  flex: 1; overflow-y: auto;
  padding: 1.5rem;
  display: flex; flex-direction: column; gap: 1.2rem;
}
.wiz-loading { padding: 3rem; text-align: center; color: var(--text-dim); font-size: 1rem; display: flex; align-items: center; justify-content: center; gap: 0.5rem; }
.step-title { font-size: 1rem; font-weight: 700; color: var(--text-main); margin: 0; }
.step-desc { font-size: 0.85rem; color: var(--text-dim); margin: 0; }

/* Info grid */
.info-grid { display: flex; flex-direction: column; gap: 0.5rem; }
.info-row { display: flex; align-items: flex-start; gap: 1rem; font-size: 0.88rem; }
.info-lbl { min-width: 100px; color: var(--text-dim); font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; padding-top: 2px; }
.info-val { color: var(--text-main); flex: 1; }
.info-val.highlight { color: var(--accent); font-weight: 500; }
code.info-val { font-family: monospace; font-size: 0.8rem; background: var(--bg-input); padding: 2px 8px; border-radius: 4px; }

/* AI sekcija */
.ai-section { background: var(--bg-input); border: 1px solid var(--border); border-radius: 10px; padding: 1rem; }
.ai-header { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.75rem; }
.ai-icon { font-size: 1.2rem; }
.ai-title { font-size: 0.9rem; font-weight: 700; color: var(--text-main); flex: 1; }
.ai-badge { font-size: 0.72rem; padding: 2px 8px; border-radius: 12px; font-weight: 600; }
.badge-ok   { background: rgba(76,175,80,0.15); color: #4caf50; }
.badge-warn { background: rgba(255,152,0,0.15); color: var(--orange); }

.token-wrap { margin-bottom: 0.75rem; }
.token-hint { font-size: 0.82rem; color: var(--text-dim); margin: 0 0 0.5rem; }
.token-row { display: flex; gap: 0.5rem; }
.token-inp { flex: 1; background: var(--bg-card); border: 1px solid var(--border); color: var(--text-main); border-radius: 6px; padding: 7px 10px; font-size: 13px; font-family: monospace; }
.btn-eye { background: none; border: 1px solid var(--border); border-radius: 6px; padding: 6px 10px; cursor: pointer; font-size: 14px; }
.btn-save-token { background: var(--accent); color: #000; border: none; border-radius: 6px; padding: 7px 14px; cursor: pointer; font-size: 12px; font-weight: 700; white-space: nowrap; }
.btn-save-token:disabled { opacity: 0.5; cursor: not-allowed; }

.ai-actions { display: flex; align-items: center; gap: 1rem; }
.btn-ai { background: linear-gradient(135deg, #1a2a4a, #0d47a1); border: 1px solid var(--accent); color: var(--accent); padding: 8px 18px; border-radius: 7px; cursor: pointer; font-size: 13px; font-weight: 600; display: flex; align-items: center; gap: 0.4rem; }
.btn-ai:hover:not(:disabled) { background: var(--accent); color: #000; }
.btn-ai:disabled { opacity: 0.5; cursor: not-allowed; }
.ai-hint { font-size: 0.78rem; color: var(--text-dim); }
.ai-model-sel { background: var(--bg-card); border: 1px solid var(--border); color: var(--text-main); border-radius: 6px; padding: 7px 8px; font-size: 12px; }

.ai-result { display: flex; flex-direction: column; gap: 0.75rem; }
.ai-summary { font-size: 0.9rem; color: var(--text-main); font-style: italic; padding: 0.5rem; background: rgba(79,195,247,0.06); border-radius: 6px; border-left: 3px solid var(--accent); }
.ai-role { font-size: 0.85rem; color: var(--text-sub); }
.ai-list { font-size: 0.82rem; }
.ai-list-title { font-weight: 700; color: var(--text-sub); margin-bottom: 0.3rem; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; }
.ai-item { color: var(--text-dim); padding: 1px 0; }
.ai-sec .ai-list-title { color: #f0a500; }
.ai-oids-list .ai-list-title { color: #4caf50; }

/* Vendor profili */
.profile-section { display: flex; flex-direction: column; gap: 0.5rem; }
.field-lbl { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-dim); }
.profile-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 0.5rem; max-height: 180px; overflow-y: auto; }
.profile-card { background: var(--bg-input); border: 1px solid var(--border); border-radius: 8px; padding: 0.6rem 0.8rem; cursor: pointer; transition: border-color 0.15s, background 0.15s; display: flex; flex-direction: column; gap: 2px; }
.profile-card:hover { border-color: var(--accent); }
.profile-card.selected { border-color: var(--accent); background: var(--accent-bg); }
.profile-vendor { font-size: 0.75rem; font-weight: 700; text-transform: uppercase; }
.profile-type { font-size: 0.78rem; color: var(--text-sub); }
.profile-desc { font-size: 0.7rem; color: var(--text-dim); }

.divider-or { display: flex; align-items: center; gap: 0.75rem; color: var(--text-dim); font-size: 0.78rem; }
.divider-or::before, .divider-or::after { content: ''; flex: 1; height: 1px; background: var(--border); }

.manual-section { display: flex; flex-direction: column; gap: 0.75rem; }
.field-row { display: flex; align-items: center; gap: 1rem; }
.field-row .field-lbl { min-width: 100px; }
.field-inp { flex: 1; background: var(--bg-input); border: 1px solid var(--border); color: var(--text-main); border-radius: 6px; padding: 7px 10px; font-size: 13px; }
.save-profile-row { background: var(--bg-input); border-radius: 7px; padding: 0.75rem; }
.checkbox-lbl { display: flex; align-items: center; gap: 0.5rem; font-size: 0.85rem; color: var(--text-sub); cursor: pointer; flex-wrap: wrap; }
.checkbox-lbl input { accent-color: var(--accent); width: 15px; height: 15px; }

/* OID sekcija */
.oid-section { background: var(--bg-input); border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }
.oid-section-title { display: flex; align-items: center; justify-content: space-between; padding: 0.6rem 0.8rem; font-size: 0.78rem; font-weight: 700; color: var(--text-sub); text-transform: uppercase; letter-spacing: 0.05em; border-bottom: 1px solid var(--border); background: var(--bg-nav); }
.btn-select-all { background: var(--accent-bg); border: 1px solid var(--accent); color: var(--accent); border-radius: 4px; padding: 2px 8px; cursor: pointer; font-size: 11px; font-weight: 600; }
.oid-search { background: var(--bg-card); border: 1px solid var(--border); color: var(--text-main); border-radius: 4px; padding: 3px 8px; font-size: 11px; width: 150px; }
.oid-list { max-height: 200px; overflow-y: auto; }
.catalog-list { max-height: 150px; }
.oid-item { display: flex; align-items: center; gap: 0.5rem; padding: 0.4rem 0.8rem; cursor: pointer; font-size: 0.78rem; border-bottom: 1px solid rgba(79,195,247,0.08); transition: background 0.1s; }
.oid-item:hover { background: rgba(79,195,247,0.06); }
.oid-item.oid-active { background: rgba(79,195,247,0.1); }
.oid-item input { accent-color: var(--accent); flex-shrink: 0; }
.oid-name { color: var(--text-main); flex: 1; }
.oid-code { font-family: monospace; font-size: 0.72rem; color: var(--accent); max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.oid-reason { font-size: 0.7rem; color: var(--text-dim); max-width: 120px; }
.oid-val-preview { font-size: 0.7rem; color: var(--text-dim); max-width: 150px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.oid-cat-badge { font-size: 0.65rem; padding: 1px 5px; border-radius: 3px; background: var(--bg-card); color: var(--text-dim); min-width: 55px; text-align: center; }
.cat-cpu     { background: rgba(255,152,0,0.15); color: var(--orange); }
.cat-memory  { background: rgba(170,85,255,0.15); color: #aa55ff; }
.cat-network { background: rgba(79,195,247,0.15); color: var(--accent); }
.cat-system  { background: rgba(76,175,80,0.15); color: #4caf50; }
.cat-storage { background: rgba(244,67,54,0.15); color: var(--red); }

.tier2-row { background: var(--bg-input); border-radius: 7px; padding: 0.75rem; }
.selected-summary { text-align: right; font-size: 0.82rem; }
.sel-count { color: var(--accent); font-weight: 600; }

/* Summary */
.summary-grid { display: flex; flex-direction: column; gap: 0.6rem; }
.sum-row { display: flex; align-items: center; gap: 1rem; padding: 0.5rem 0.75rem; background: var(--bg-input); border-radius: 6px; }
.sum-lbl { min-width: 120px; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-dim); }
.sum-val { font-size: 0.9rem; color: var(--text-main); font-weight: 500; }
.sum-val.ok   { color: #4caf50; }
.sum-val.warn { color: var(--orange); }
.save-error   { background: rgba(244,67,54,0.1); border: 1px solid rgba(244,67,54,0.3); color: #f44336; padding: 0.75rem; border-radius: 6px; font-size: 0.85rem; }
.save-success { background: rgba(76,175,80,0.1); border: 1px solid rgba(76,175,80,0.3); color: #4caf50; padding: 0.75rem; border-radius: 6px; font-size: 0.85rem; font-weight: 600; }

/* Footer */
.wiz-footer { display: flex; align-items: center; justify-content: space-between; padding: 1rem 1.5rem; border-top: 1px solid var(--border); background: var(--bg-nav); }
.wiz-footer-right { display: flex; gap: 0.6rem; }
.btn-back { background: var(--bg-input); border: 1px solid var(--border); color: var(--text-sub); padding: 8px 18px; border-radius: 7px; cursor: pointer; font-size: 13px; }
.btn-back:hover { border-color: var(--accent); color: var(--accent); }
.btn-next { background: var(--accent-bg); border: 1px solid var(--accent); color: var(--accent); padding: 8px 20px; border-radius: 7px; cursor: pointer; font-size: 13px; font-weight: 600; }
.btn-next:hover:not(:disabled) { background: var(--accent); color: #000; }
.btn-next:disabled { opacity: 0.4; cursor: not-allowed; }
.btn-finish { background: #4caf50; border: none; color: #000; padding: 8px 20px; border-radius: 7px; cursor: pointer; font-size: 13px; font-weight: 700; display: flex; align-items: center; gap: 0.4rem; }
.btn-finish:hover:not(:disabled) { filter: brightness(1.1); }
.btn-finish:disabled { opacity: 0.5; cursor: not-allowed; }

.vendor { padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; text-transform: uppercase; }
.vendor-cisco    { background:#0a1f2e; color:#1a9fd4; }
.vendor-mikrotik { background:#2e0a0a; color:#e05555; }
.vendor-extreme  { background:#1a0a2e; color:#aa55ff; }
.vendor-ubiquiti { background:#2e1a0a; color:#ff7722; }
.vendor-hpe      { background:#0a1a2e; color:#55aaff; }
.vendor-juniper  { background:#0a2a0a; color:#4caf50; }
.vendor-fortinet { background:#2e1500; color:#ff6600; }

.spin { display: inline-block; animation: spin 0.8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>

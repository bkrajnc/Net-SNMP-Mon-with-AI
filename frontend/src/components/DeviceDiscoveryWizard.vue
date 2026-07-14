<template>
  <div class="wizard-overlay" @click.self="$emit('close')">
    <div class="wizard-panel">

      <!-- ── Header ─────────────────────────────────────────────────────── -->
      <div class="wizard-header">
        <div class="wizard-title">
          <span class="wizard-icon">🔍</span>
          <div>
            <h2>Device Discovery</h2>
            <p class="wizard-subtitle">{{ device?.hostname || device?.ip_address }}</p>
          </div>
        </div>
        <button class="btn-close" @click="$emit('close')">✕</button>
      </div>

      <!-- ── Progress koraki ────────────────────────────────────────────── -->
      <div class="wizard-steps">
        <div
          v-for="(step, i) in steps"
          :key="i"
          :class="['step', { active: currentStep === i, done: currentStep > i }]"
        >
          <div class="step-dot">{{ currentStep > i ? '✓' : i + 1 }}</div>
          <span>{{ step }}</span>
        </div>
      </div>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- KORAK 0 — Začetek                                                -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <div v-if="currentStep === 0" class="step-content">
        <div class="info-card">
          <h3>What will discovery do?</h3>
          <ul>
            <li>📡 Checked device reachability (SNMP ping)</li>
            <li>🏷️ Read basic description (sysDescr, sysObjectID)</li>
            <li>📋 Looked up the vendor profile in the known-device database</li>
            <li>🧙 If profile is unknown — showed all found OIDs for manual selection</li>
          </ul>
        </div>

        <div class="device-info-grid">
          <div class="di-item">
            <label>IP address</label>
            <value>{{ device?.ip_address }}</value>
          </div>
          <div class="di-item">
            <label>Community</label>
            <value>{{ device?.snmp_community || 'public' }}</value>
          </div>
          <div class="di-item">
            <label>SNMP version</label>
            <value>{{ device?.snmp_version || '2c' }}</value>
          </div>
          <div class="di-item">
            <label>Vendor</label>
            <value>{{ device?.vendor || '—' }}</value>
          </div>
        </div>

        <div class="step-actions">
          <button class="btn-secondary" @click="$emit('close')">Cancel</button>
          <button class="btn-primary" @click="startDiscovery">
            🚀 Start discovery
          </button>
        </div>
      </div>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- KORAK 1 — SNMP discovery v teku                                  -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <div v-if="currentStep === 1" class="step-content center">
        <div class="discovery-animation">
          <div class="radar-ring"></div>
          <div class="radar-ring delay1"></div>
          <div class="radar-ring delay2"></div>
          <div class="radar-icon">📡</div>
        </div>
        <h3 class="mt-4">Discovery in progress...</h3>
        <p class="text-muted">{{ discoveryMessage }}</p>
        <div class="progress-bar">
          <div class="progress-fill" :style="{ width: progressPct + '%' }"></div>
        </div>
        <p class="progress-label">{{ progressPct }}%</p>
      </div>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- KORAK 2a — Profil najden                                         -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <div v-if="currentStep === 2 && discoveryResult?.status === 'profile_found'" class="step-content">
        <div class="success-banner">
          <span class="success-icon">✅</span>
          <div>
            <h3>Vendor profile found!</h3>
            <p>OIDs were added automatically.</p>
          </div>
        </div>

        <div class="profile-info">
          <div class="pi-row">
            <span class="pi-label">Profile</span>
            <span class="pi-val tag tag-blue">{{ discoveryResult.profile_name }}</span>
          </div>
          <div class="pi-row">
            <span class="pi-label">Vendor</span>
            <span class="pi-val">{{ discoveryResult.profile?.vendor }}</span>
          </div>
          <div class="pi-row">
            <span class="pi-label">Model</span>
            <span class="pi-val">{{ discoveryResult.profile?.model }}</span>
          </div>
          <div class="pi-row">
            <span class="pi-label">OIDs added</span>
            <span class="pi-val tag tag-green">{{ discoveryResult.oids_inserted }}</span>
          </div>
        </div>

        <div class="vendor-info-block" v-if="discoveryResult.vendor_info">
          <h4>SNMP device data</h4>
          <table class="vi-table">
            <tr v-for="(val, key) in discoveryResult.vendor_info" :key="key">
              <td class="vi-key">{{ key }}</td>
              <td class="vi-val">{{ val }}</td>
            </tr>
          </table>
        </div>

        <div class="step-actions">
          <button class="btn-primary" @click="finish">
            ✓ Finish
          </button>
        </div>
      </div>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- KORAK 2b — Wizard: izbor OID-jev                                 -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <div v-if="currentStep === 2 && discoveryResult?.status === 'wizard_needed'" class="step-content">
        <div class="wizard-info-banner">
          <span>⚠️</span>
          <p>Vendor profile not found. Select the OIDs you want to monitor:</p>
        </div>

        <!-- Toolbar -->
        <div class="oid-toolbar">
          <input
            v-model="oidSearch"
            placeholder="🔍 Search OID or value..."
            class="oid-search"
          />

          <div class="category-filters">
            <button
              v-for="cat in availableCategories"
              :key="cat"
              :class="['cat-btn', { active: activeCategory === cat }]"
              @click="activeCategory = activeCategory === cat ? null : cat"
            >
              {{ categoryIcon(cat) }} {{ cat }}
            </button>
          </div>

          <div class="oid-stats">
            <span>Total: <b>{{ filteredOids.length }}</b></span>
            <span>Selected: <b class="text-accent">{{ selectedCount }}</b></span>
            <button class="btn-xs" @click="selectAll">All</button>
            <button class="btn-xs" @click="deselectAll">None</button>
          </div>
        </div>

        <!-- OID tabela -->
        <div class="oid-table-wrapper">
          <table class="oid-table">
            <thead>
              <tr>
                <th style="width:40px">✓</th>
                <th>OID</th>
                <th>Value</th>
                <th>Category</th>
                <th>Label</th>
                <th>Unit</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="oid in paginatedOids"
                :key="oid.oid"
                :class="{ selected: oid.selected }"
                @click="toggleOid(oid)"
              >
                <td class="td-check">
                  <input
                    type="checkbox"
                    :checked="oid.selected"
                    @change.stop="toggleOid(oid)"
                    @click.stop
                  />
                </td>
                <td class="td-oid">
                  <span class="oid-text">{{ oid.oid }}</span>
                </td>
                <td class="td-val">{{ truncate(oid.raw_value || oid.value, 40) }}</td>
                <td class="td-cat">
                  <span :class="['cat-tag', 'cat-' + oid.category]">
                    {{ categoryIcon(oid.category) }} {{ oid.category }}
                  </span>
                </td>
                <td class="td-label" @click.stop>
                  <input
                    v-if="oid.selected"
                    v-model="oid.label"
                    placeholder="OID name..."
                    class="label-input"
                    @click.stop
                  />
                  <span v-else class="text-muted">—</span>
                </td>
                <td class="td-unit" @click.stop>
                  <input
                    v-if="oid.selected"
                    v-model="oid.unit"
                    placeholder="°C, %, ..."
                    class="unit-input"
                    @click.stop
                  />
                  <span v-else class="text-muted">—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Paginacija -->
        <div class="pagination" v-if="totalPages > 1">
          <button :disabled="page === 1" @click="page--">←</button>
          <span>{{ page }} / {{ totalPages }}</span>
          <button :disabled="page === totalPages" @click="page++">→</button>
        </div>

        <!-- Shrani kot profil -->
        <div class="save-profile-row">
          <label class="checkbox-label">
            <input type="checkbox" v-model="saveAsProfile" />
            Save as new vendor profile:
          </label>
          <input
            v-if="saveAsProfile"
            v-model="profileName"
            placeholder="Profile name (e.g. my_switch_v2)"
            class="profile-name-input"
          />
        </div>

        <div class="step-actions">
          <button class="btn-secondary" @click="currentStep = 0">← Back</button>
          <button
            class="btn-primary"
            :disabled="selectedCount === 0 || applying"
            @click="applyWizard"
          >
            <span v-if="applying">⏳ Saving...</span>
            <span v-else>💾 Save {{ selectedCount }} OIDs</span>
          </button>
        </div>
      </div>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- KORAK 2c — Napaka / nedosegljivo                                 -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <div v-if="currentStep === 2 && discoveryResult?.status === 'unreachable'" class="step-content center">
        <div class="error-banner">
          <span class="error-icon">❌</span>
          <div>
            <h3>Device unreachable</h3>
            <p>No SNMP response received. Check:</p>
            <ul>
              <li>IP address: <b>{{ device?.ip_address }}</b></li>
              <li>Community: <b>{{ device?.snmp_community }}</b></li>
              <li>Is the SNMP agent running?</li>
              <li>Is a firewall blocking UDP/161?</li>
            </ul>
          </div>
        </div>
        <div class="step-actions">
          <button class="btn-secondary" @click="currentStep = 0">← Try again</button>
          <button class="btn-primary" @click="$emit('close')">Close</button>
        </div>
      </div>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- KORAK 3 — Zaključek                                              -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <div v-if="currentStep === 3" class="step-content center">
        <div class="finish-animation">🎉</div>
        <h3>Discovery complete!</h3>
        <p class="text-muted">
          <b>{{ applyResult?.oids_inserted || discoveryResult?.oids_inserted }}</b>
          OIDs are active for this device.
        </p>
        <p v-if="applyResult?.profile_saved" class="text-muted">
          Profile saved as: <b>{{ applyResult.profile_saved }}</b>
        </p>
        <div class="step-actions">
          <button class="btn-primary" @click="finish">
            ✓ Go to dashboard
          </button>
        </div>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

// ── Props & Emits ─────────────────────────────────────────────────────────────
const props = defineProps({
  device: { type: Object, required: true },
  apiBase: { type: String, default: '' },
})

const emit = defineEmits(['close', 'done'])

// ── State ─────────────────────────────────────────────────────────────────────
const currentStep = ref(0)
const discoveryResult = ref(null)
const applyResult = ref(null)
const oidSearch = ref('')
const activeCategory = ref(null)
const page = ref(1)
const perPage = 50
const applying = ref(false)
const saveAsProfile = ref(false)
const profileName = ref('')
const discoveryMessage = ref('Establishing SNMP session...')
const progressPct = ref(0)

const steps = ['Start', 'Discovery', 'Configuration', 'Finish']

// ── Computed ──────────────────────────────────────────────────────────────────
const allOids = computed(() => discoveryResult.value?.discovery_oids || [])

const availableCategories = computed(() => {
  const cats = new Set(allOids.value.map(o => o.category))
  return [...cats].filter(Boolean).sort()
})

const filteredOids = computed(() => {
  let oids = allOids.value
  if (activeCategory.value) {
    oids = oids.filter(o => o.category === activeCategory.value)
  }
  if (oidSearch.value.trim()) {
    const q = oidSearch.value.toLowerCase()
    oids = oids.filter(o =>
      o.oid.toLowerCase().includes(q) ||
      (o.raw_value || o.value || '').toLowerCase().includes(q)
    )
  }
  return oids
})

const totalPages = computed(() => Math.max(1, Math.ceil(filteredOids.value.length / perPage)))

const paginatedOids = computed(() => {
  const start = (page.value - 1) * perPage
  return filteredOids.value.slice(start, start + perPage)
})

const selectedCount = computed(() => allOids.value.filter(o => o.selected).length)

// Reset page on filter change
watch([oidSearch, activeCategory], () => { page.value = 1 })

// ── Metode ────────────────────────────────────────────────────────────────────

async function startDiscovery() {
  currentStep.value = 1
  discoveryMessage.value = 'Establishing SNMP session...'
  progressPct.value = 10

  // Simuliraj progress med čakanjem na odgovor
  const interval = setInterval(() => {
    if (progressPct.value < 85) progressPct.value += 5
    updateDiscoveryMessage(progressPct.value)
  }, 600)

  try {
    const res = await fetch(`${props.apiBase}/api/devices/${props.device.id}/discover`, {
      method: 'POST',
    })
    clearInterval(interval)
    progressPct.value = 100

    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    discoveryResult.value = await res.json()

    // Inicializiraj label/unit za wizard OID-je
    if (discoveryResult.value.discovery_oids) {
      discoveryResult.value.discovery_oids = discoveryResult.value.discovery_oids.map(o => ({
        ...o,
        label: o.label || guessLabel(o.oid),
        unit: o.unit || '',
        selected: false,
      }))
    }

    setTimeout(() => { currentStep.value = 2 }, 400)
  } catch (err) {
    clearInterval(interval)
    discoveryResult.value = { status: 'unreachable' }
    currentStep.value = 2
  }
}

function updateDiscoveryMessage(pct) {
  if (pct < 20) discoveryMessage.value = 'Establishing SNMP session...'
  else if (pct < 40) discoveryMessage.value = 'Reading sysDescr and sysObjectID...'
  else if (pct < 60) discoveryMessage.value = 'Looking up vendor profile...'
  else if (pct < 80) discoveryMessage.value = 'Performing SNMP walk...'
  else discoveryMessage.value = 'Processing results...'
}

function toggleOid(oid) {
  oid.selected = !oid.selected
  if (oid.selected && !oid.label) {
    oid.label = guessLabel(oid.oid)
  }
}

function selectAll() {
  filteredOids.value.forEach(o => {
    o.selected = true
    if (!o.label) o.label = guessLabel(o.oid)
  })
}

function deselectAll() {
  filteredOids.value.forEach(o => { o.selected = false })
}

async function applyWizard() {
  applying.value = true
  const selected = allOids.value.filter(o => o.selected).map(o => ({
    oid: o.oid,
    label: o.label || guessLabel(o.oid),
    unit: o.unit || '',
    category: o.category || 'other',
  }))

  try {
    const res = await fetch(`${props.apiBase}/api/devices/${props.device.id}/discover/apply`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        selected_oids: selected,
        save_as_profile: (saveAsProfile.value && profileName.value) ? profileName.value : null,
      }),
    })
    applyResult.value = await res.json()
    currentStep.value = 3
  } catch (err) {
    alert('Error saving: ' + err.message)
  } finally {
    applying.value = false
  }
}

function finish() {
  emit('done', {
    deviceId: props.device.id,
    oidsInserted: applyResult.value?.oids_inserted || discoveryResult.value?.oids_inserted || 0,
  })
  emit('close')
}

// ── Pomočniki ─────────────────────────────────────────────────────────────────

function guessLabel(oid) {
  // Vzemi zadnje dve komponenti OID-ja kot hint
  const parts = oid.split('.')
  return parts.slice(-2).join('.')
}

function truncate(str, n) {
  if (!str) return '—'
  return str.length > n ? str.slice(0, n) + '…' : str
}

function categoryIcon(cat) {
  const icons = {
    temperature: '🌡️', fans: '💨', power: '⚡',
    cpu: '🖥️', memory: '💾', disk: '💿',
    network: '🌐', health: '❤️', uptime: '⏱️', other: '📦',
  }
  return icons[cat] || '📦'
}
</script>

<style scoped>
/* ── Overlay & Panel ─────────────────────────────────────────────────────── */
.wizard-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.65);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 1rem;
}

.wizard-panel {
  background: #0f1318;
  border: 1px solid #1e2830;
  border-radius: 16px;
  width: 100%;
  max-width: 960px;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: 0 24px 80px rgba(0, 0, 0, 0.6);
}

/* ── Header ──────────────────────────────────────────────────────────────── */
.wizard-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid #1e2830;
  background: #141920;
  flex-shrink: 0;
}

.wizard-title {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.wizard-icon { font-size: 1.75rem; }
.wizard-title h2 { font-size: 1.1rem; font-weight: 600; color: #e2eaf2; margin: 0; }
.wizard-subtitle { font-size: 0.8rem; color: #6a8090; margin: 0; font-family: monospace; }

.btn-close {
  background: none;
  border: 1px solid #1e2830;
  color: #6a8090;
  border-radius: 8px;
  width: 32px; height: 32px;
  cursor: pointer;
  font-size: 0.9rem;
  transition: all 0.15s;
}
.btn-close:hover { border-color: #ff3355; color: #ff3355; }

/* ── Steps ───────────────────────────────────────────────────────────────── */
.wizard-steps {
  display: flex;
  align-items: center;
  padding: 0.75rem 1.5rem;
  gap: 0;
  border-bottom: 1px solid #1e2830;
  flex-shrink: 0;
}

.step {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  color: #4a6070;
  font-size: 0.8rem;
  flex: 1;
  position: relative;
}

.step:not(:last-child)::after {
  content: '';
  position: absolute;
  right: 0;
  top: 50%;
  width: calc(100% - 140px);
  height: 1px;
  background: #1e2830;
  margin-left: 8px;
}

.step.active { color: #00ccff; }
.step.done { color: #00ff88; }

.step-dot {
  width: 24px; height: 24px;
  border-radius: 50%;
  border: 1px solid #1e2830;
  display: flex; align-items: center; justify-content: center;
  font-size: 0.7rem;
  flex-shrink: 0;
  background: #0a0c0f;
}

.step.active .step-dot { border-color: #00ccff; background: rgba(0,204,255,0.1); }
.step.done .step-dot { border-color: #00ff88; background: rgba(0,255,136,0.1); color: #00ff88; }

/* ── Step Content ────────────────────────────────────────────────────────── */
.step-content {
  padding: 1.5rem;
  overflow-y: auto;
  flex: 1;
}

.step-content.center {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 1rem;
}

/* ── Info Card ───────────────────────────────────────────────────────────── */
.info-card {
  background: rgba(0, 204, 255, 0.04);
  border: 1px solid rgba(0, 204, 255, 0.15);
  border-radius: 10px;
  padding: 1.25rem;
  margin-bottom: 1.25rem;
}

.info-card h3 { color: #00ccff; margin-bottom: 0.75rem; font-size: 0.95rem; }
.info-card ul { list-style: none; padding: 0; }
.info-card li { padding: 0.3rem 0; color: #c8d8e8; font-size: 0.875rem; }

/* ── Device Info Grid ────────────────────────────────────────────────────── */
.device-info-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 0.75rem;
  margin-bottom: 1.5rem;
}

.di-item {
  background: #141920;
  border: 1px solid #1e2830;
  border-radius: 8px;
  padding: 0.75rem;
}

.di-item label { display: block; font-size: 0.7rem; color: #4a6070; margin-bottom: 0.25rem; }
.di-item value { font-family: monospace; font-size: 0.875rem; color: #e2eaf2; }

/* ── Discovery Animation ─────────────────────────────────────────────────── */
.discovery-animation {
  position: relative;
  width: 100px; height: 100px;
  margin: 0 auto;
}

.radar-ring {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  border: 2px solid rgba(0, 204, 255, 0.4);
  animation: radar 2s ease-out infinite;
}

.radar-ring.delay1 { animation-delay: 0.66s; }
.radar-ring.delay2 { animation-delay: 1.33s; }

@keyframes radar {
  0%   { transform: scale(0.3); opacity: 1; }
  100% { transform: scale(1.8); opacity: 0; }
}

.radar-icon {
  position: absolute;
  inset: 0;
  display: flex; align-items: center; justify-content: center;
  font-size: 2rem;
}

/* ── Progress Bar ────────────────────────────────────────────────────────── */
.progress-bar {
  width: 300px;
  height: 6px;
  background: #1e2830;
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #00ccff, #00ff88);
  border-radius: 3px;
  transition: width 0.5s ease;
}

.progress-label { font-size: 0.8rem; color: #4a6070; }

/* ── Success / Error Banners ─────────────────────────────────────────────── */
.success-banner, .error-banner, .wizard-info-banner {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  border-radius: 10px;
  padding: 1rem 1.25rem;
  margin-bottom: 1.25rem;
}

.success-banner {
  background: rgba(0, 255, 136, 0.05);
  border: 1px solid rgba(0, 255, 136, 0.2);
}

.error-banner {
  background: rgba(255, 51, 85, 0.05);
  border: 1px solid rgba(255, 51, 85, 0.2);
}

.wizard-info-banner {
  background: rgba(255, 170, 0, 0.05);
  border: 1px solid rgba(255, 170, 0, 0.2);
  font-size: 0.875rem;
  color: #c8a060;
}

.success-icon, .error-icon { font-size: 1.5rem; flex-shrink: 0; }

.success-banner h3, .error-banner h3 { margin-bottom: 0.25rem; font-size: 0.95rem; }
.error-banner ul { margin-top: 0.5rem; padding-left: 1rem; font-size: 0.8rem; color: #c8d8e8; }
.error-banner li { margin: 0.2rem 0; }

/* ── Profile Info ────────────────────────────────────────────────────────── */
.profile-info {
  background: #141920;
  border: 1px solid #1e2830;
  border-radius: 10px;
  padding: 1rem;
  margin-bottom: 1rem;
}

.pi-row {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 0.4rem 0;
  border-bottom: 1px solid #1e2830;
}
.pi-row:last-child { border: none; }
.pi-label { color: #6a8090; font-size: 0.8rem; min-width: 120px; }
.pi-val { color: #e2eaf2; font-size: 0.875rem; }

/* ── Tags ─────────────────────────────────────────────────────────────────── */
.tag {
  font-size: 0.75rem;
  padding: 0.2rem 0.6rem;
  border-radius: 4px;
  font-family: monospace;
}
.tag-blue { background: rgba(0,204,255,0.1); color: #00ccff; border: 1px solid rgba(0,204,255,0.2); }
.tag-green { background: rgba(0,255,136,0.1); color: #00ff88; border: 1px solid rgba(0,255,136,0.2); }

/* ── Vendor Info Table ───────────────────────────────────────────────────── */
.vendor-info-block {
  background: #141920;
  border: 1px solid #1e2830;
  border-radius: 10px;
  padding: 1rem;
  margin-bottom: 1rem;
}
.vendor-info-block h4 { color: #6a8090; font-size: 0.8rem; margin-bottom: 0.75rem; }
.vi-table { width: 100%; border-collapse: collapse; }
.vi-table tr { border-bottom: 1px solid #1e2830; }
.vi-table tr:last-child { border: none; }
.vi-key { color: #6a8090; font-size: 0.75rem; padding: 0.3rem 0.5rem; font-family: monospace; width: 150px; }
.vi-val { color: #c8d8e8; font-size: 0.8rem; padding: 0.3rem 0.5rem; word-break: break-all; }

/* ── OID Toolbar ─────────────────────────────────────────────────────────── */
.oid-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: center;
  margin-bottom: 0.75rem;
}

.oid-search {
  flex: 1;
  min-width: 200px;
  background: #141920;
  border: 1px solid #1e2830;
  color: #e2eaf2;
  border-radius: 8px;
  padding: 0.5rem 0.75rem;
  font-size: 0.875rem;
  outline: none;
}
.oid-search:focus { border-color: #00ccff; }

.category-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.cat-btn {
  background: #141920;
  border: 1px solid #1e2830;
  color: #6a8090;
  border-radius: 6px;
  padding: 0.3rem 0.6rem;
  font-size: 0.75rem;
  cursor: pointer;
  transition: all 0.15s;
}
.cat-btn.active, .cat-btn:hover {
  border-color: #00ccff;
  color: #00ccff;
  background: rgba(0,204,255,0.05);
}

.oid-stats {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  font-size: 0.8rem;
  color: #6a8090;
  margin-left: auto;
}

.text-accent { color: #00ccff; }

.btn-xs {
  background: #1e2830;
  border: 1px solid #2a3840;
  color: #c8d8e8;
  border-radius: 4px;
  padding: 0.2rem 0.5rem;
  font-size: 0.75rem;
  cursor: pointer;
}
.btn-xs:hover { border-color: #00ccff; }

/* ── OID Table ───────────────────────────────────────────────────────────── */
.oid-table-wrapper {
  overflow-x: auto;
  border: 1px solid #1e2830;
  border-radius: 10px;
  margin-bottom: 0.75rem;
  max-height: 380px;
  overflow-y: auto;
}

.oid-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
}

.oid-table thead {
  position: sticky;
  top: 0;
  background: #141920;
  z-index: 1;
}

.oid-table th {
  padding: 0.6rem 0.75rem;
  text-align: left;
  color: #4a6070;
  font-weight: 500;
  border-bottom: 1px solid #1e2830;
  white-space: nowrap;
}

.oid-table td {
  padding: 0.45rem 0.75rem;
  border-bottom: 1px solid #0f1318;
  color: #c8d8e8;
  vertical-align: middle;
}

.oid-table tr:hover { background: rgba(255,255,255,0.02); cursor: pointer; }
.oid-table tr.selected { background: rgba(0,204,255,0.04); }

.oid-text { font-family: monospace; font-size: 0.75rem; color: #00ccff; }
.td-cat { white-space: nowrap; }

/* Category tags */
.cat-tag {
  font-size: 0.7rem;
  padding: 0.15rem 0.5rem;
  border-radius: 4px;
  white-space: nowrap;
}
.cat-temperature { background: rgba(255,100,50,0.1); color: #ff6432; border: 1px solid rgba(255,100,50,0.2); }
.cat-fans        { background: rgba(0,204,255,0.08); color: #00ccff; border: 1px solid rgba(0,204,255,0.2); }
.cat-power       { background: rgba(255,170,0,0.1);  color: #ffaa00; border: 1px solid rgba(255,170,0,0.2); }
.cat-cpu         { background: rgba(120,80,255,0.1); color: #8060ff; border: 1px solid rgba(120,80,255,0.2); }
.cat-memory      { background: rgba(0,255,136,0.08); color: #00ff88; border: 1px solid rgba(0,255,136,0.2); }
.cat-network     { background: rgba(0,180,200,0.08); color: #00b4c8; border: 1px solid rgba(0,180,200,0.2); }
.cat-health      { background: rgba(255,51,85,0.08); color: #ff3355; border: 1px solid rgba(255,51,85,0.2); }
.cat-other       { background: rgba(100,110,120,0.1); color: #8090a0; border: 1px solid #1e2830; }

.label-input, .unit-input {
  background: #0a0c0f;
  border: 1px solid #1e2830;
  color: #e2eaf2;
  border-radius: 4px;
  padding: 0.2rem 0.4rem;
  font-size: 0.75rem;
  outline: none;
}
.label-input { width: 140px; }
.unit-input  { width: 60px; }
.label-input:focus, .unit-input:focus { border-color: #00ccff; }

/* ── Paginacija ──────────────────────────────────────────────────────────── */
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 1rem;
  margin-bottom: 0.75rem;
  font-size: 0.8rem;
  color: #6a8090;
}
.pagination button {
  background: #141920;
  border: 1px solid #1e2830;
  color: #c8d8e8;
  border-radius: 6px;
  padding: 0.25rem 0.75rem;
  cursor: pointer;
}
.pagination button:disabled { opacity: 0.3; cursor: not-allowed; }

/* ── Save Profile Row ────────────────────────────────────────────────────── */
.save-profile-row {
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-bottom: 1rem;
  font-size: 0.85rem;
  color: #c8d8e8;
}
.checkbox-label { display: flex; align-items: center; gap: 0.5rem; cursor: pointer; }
.profile-name-input {
  background: #141920;
  border: 1px solid #1e2830;
  color: #e2eaf2;
  border-radius: 6px;
  padding: 0.4rem 0.75rem;
  font-size: 0.8rem;
  outline: none;
  width: 220px;
}
.profile-name-input:focus { border-color: #00ccff; }

/* ── Step Actions ────────────────────────────────────────────────────────── */
.step-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
  padding-top: 1rem;
  border-top: 1px solid #1e2830;
  margin-top: 1rem;
}

.btn-primary {
  background: linear-gradient(135deg, #006690, #004a6a);
  border: 1px solid #0088cc;
  color: #e2eaf2;
  padding: 0.6rem 1.5rem;
  border-radius: 8px;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s;
}
.btn-primary:hover:not(:disabled) {
  background: linear-gradient(135deg, #0088cc, #005580);
  box-shadow: 0 0 16px rgba(0, 136, 204, 0.3);
}
.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }

.btn-secondary {
  background: transparent;
  border: 1px solid #1e2830;
  color: #6a8090;
  padding: 0.6rem 1.25rem;
  border-radius: 8px;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s;
}
.btn-secondary:hover { border-color: #6a8090; color: #c8d8e8; }

/* ── Finish ──────────────────────────────────────────────────────────────── */
.finish-animation { font-size: 3rem; animation: bounce 0.5s ease; }

@keyframes bounce {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.3); }
}

/* ── Utilities ───────────────────────────────────────────────────────────── */
.mt-4 { margin-top: 1rem; }
.text-muted { color: #6a8090; font-size: 0.875rem; }
</style>

<template>
  <div class="device-dashboard">

    <!-- ── Glava naprave ────────────────────────────────────────────────── -->
    <div class="dash-header">
      <div class="dash-device-info">
        <div class="device-icon" :class="deviceTypeClass">{{ deviceIcon }}</div>
        <div>
          <h2>{{ device.hostname }}</h2>
          <span class="device-meta">{{ device.ip_address }}</span>
          <span class="device-meta sep">·</span>
          <span class="device-meta">{{ device.vendor }} {{ device.device_type }}</span>
        </div>
      </div>

      <div class="dash-status">
        <div :class="['health-badge', healthStatus]">
          {{ healthIcon }} {{ healthLabel }}
        </div>
        <span class="last-update">Updated: {{ lastUpdateAgo }}</span>
      </div>
    </div>

    <!-- ── Loading ──────────────────────────────────────────────────────── -->
    <div v-if="loading" class="dash-loading">
      <div class="spinner"></div>
      <span>Loading data...</span>
    </div>

    <!-- ── Ni podatkov ───────────────────────────────────────────────────── -->
    <div v-else-if="!hasData" class="dash-empty">
      <p>📭 No data available for this device.</p>
      <button class="btn-discover" @click="$emit('discover', device)">
        🔍 Run Discovery
      </button>
    </div>

    <!-- ── Vsebina ─────────────────────────────────────────────────────── -->
    <div v-else class="dash-body">

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- 1. HEALTH OVERVIEW (samo za management naprave iLO)              -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <section v-if="isManagement" class="dash-section">
        <h3 class="section-title">
          <span>❤️</span> System Health
        </h3>
        <div class="health-grid">
          <div
            v-for="metric in healthMetrics"
            :key="metric.oid"
            :class="['health-card', statusClass(metric.value, metric.valueMap)]"
          >
            <div class="hc-label">{{ metric.label }}</div>
            <div class="hc-value">
              {{ translateValue(metric.value, metric.valueMap) }}
            </div>
            <div :class="['hc-dot', statusClass(metric.value, metric.valueMap)]"></div>
          </div>
        </div>
      </section>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- 2. TEMPERATURE                                                   -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <section v-if="tempMetrics.length > 0" class="dash-section">
        <h3 class="section-title">
          <span>🌡️</span> Temperature
        </h3>
        <div class="metric-cards">
          <div
            v-for="metric in tempMetrics"
            :key="metric.oid"
            class="metric-card temp-card"
          >
            <div class="mc-label">{{ metric.label }}</div>
            <div class="mc-gauge">
              <svg viewBox="0 0 100 60" class="gauge-svg">
                <!-- Ozadje loka -->
                <path
                  d="M 10 55 A 40 40 0 0 1 90 55"
                  fill="none" stroke="#1e2830" stroke-width="8"
                  stroke-linecap="round"
                />
                <!-- Vrednost loka -->
                <path
                  :d="gaugePath()"
                  fill="none"
                  :stroke="tempColor(metric.numValue, metric.warnThreshold, metric.critThreshold)"
                  stroke-width="8"
                  stroke-linecap="round"
                  :stroke-dasharray="gaugeLen(metric.numValue, 100)"
                  stroke-dashoffset="0"
                />
                <!-- Vrednost tekst -->
                <text x="50" y="48" text-anchor="middle" font-size="13" fill="#e2eaf2" font-family="monospace">
                  {{ metric.numValue ?? '—' }}
                </text>
                <text x="50" y="58" text-anchor="middle" font-size="6" fill="#6a8090">
                  {{ metric.unit || '°C' }}
                </text>
              </svg>
            </div>
            <div :class="['mc-status', tempStatusClass(metric.numValue, metric.warnThreshold, metric.critThreshold)]">
              {{ tempStatusLabel(metric.numValue, metric.warnThreshold, metric.critThreshold) }}
            </div>
            <div class="mc-thresholds" v-if="metric.warnThreshold">
              <span>⚠️ {{ metric.warnThreshold }}°C</span>
              <span>🔴 {{ metric.critThreshold }}°C</span>
            </div>
          </div>
        </div>
      </section>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- 3. FANS                                                          -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <section v-if="fanMetrics.length > 0" class="dash-section">
        <h3 class="section-title">
          <span>💨</span> Ventilatorji
        </h3>
        <div class="fan-grid">
          <div
            v-for="metric in fanMetrics"
            :key="metric.oid"
            :class="['fan-card', fanStatusClass(metric.value, metric.valueMap)]"
          >
            <div class="fan-icon-wrap">
              <div :class="['fan-spinner', fanIsOk(metric.value, metric.valueMap) ? 'spinning' : 'stopped']">
                🌀
              </div>
            </div>
            <div class="fan-label">{{ metric.label }}</div>
            <div class="fan-value">
              {{ translateValue(metric.value, metric.valueMap) }}
            </div>
            <div v-if="metric.unit === 'RPM' && metric.numValue" class="fan-rpm">
              {{ metric.numValue }} RPM
            </div>
          </div>
        </div>
      </section>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- 4. NAPAJANJE (PSU)                                               -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <section v-if="powerMetrics.length > 0" class="dash-section">
        <h3 class="section-title">
          <span>⚡</span> Napajanje
        </h3>
        <div class="psu-grid">
          <div
            v-for="metric in powerMetrics"
            :key="metric.oid"
            :class="['psu-card', statusClass(metric.value, metric.valueMap)]"
          >
            <div class="psu-icon">🔌</div>
            <div class="psu-label">{{ metric.label }}</div>
            <div class="psu-status">
              {{ translateValue(metric.value, metric.valueMap) }}
            </div>
            <div v-if="metric.unit === 'W' && metric.numValue" class="psu-watts">
              {{ metric.numValue }} W
            </div>
          </div>
        </div>
      </section>

      <!-- ════════════════════════════════════════════════════════════════ -->
      <!-- 5. OSTALE METRIKE (CPU, Memory, Network...)                      -->
      <!-- ════════════════════════════════════════════════════════════════ -->
      <section v-if="otherMetrics.length > 0" class="dash-section">
        <h3 class="section-title">
          <span>📊</span> Ostale metrike
        </h3>
        <div class="other-table-wrap">
          <table class="other-table">
            <thead>
              <tr>
                <th>Metric</th>
                <th>Value</th>
                <th>Unit</th>
                <th>Category</th>
                <th>OID</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="metric in otherMetrics" :key="metric.oid">
                <td>{{ metric.label }}</td>
                <td class="val-cell">{{ metric.value ?? '—' }}</td>
                <td>{{ metric.unit || '—' }}</td>
                <td><span :class="['cat-tag', 'cat-' + metric.category]">{{ metric.category }}</span></td>
                <td class="oid-cell">{{ metric.oid }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

    </div><!-- /.dash-body -->
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'

// ── Props & Emits ─────────────────────────────────────────────────────────────
const props = defineProps({
  device: { type: Object, required: true },
  apiBase: { type: String, default: '' },
  refreshInterval: { type: Number, default: 30000 }, // ms
})

const emit = defineEmits(['discover'])

// ── State ─────────────────────────────────────────────────────────────────────
const loading = ref(true)
const metrics = ref([])           // [{oid, label, value, unit, category, ...}]
const lastUpdate = ref(null)
let refreshTimer = null

// ── iLO value map za status vrednosti ────────────────────────────────────────
const ILO_STATUS_MAP = {
  '1': 'Other', '2': 'OK', '3': 'Degraded',
  '4': 'Failed', '5': 'Not Present', '6': 'Not Installed',
}

const FAN_STATUS_MAP = {
  '1': 'Other', '2': 'OK', '3': 'Degraded', '4': 'Failed',
}

// ── Computed ──────────────────────────────────────────────────────────────────
const isManagement = computed(() =>
  props.device.device_type === 'management'
)

const hasData = computed(() => metrics.value.length > 0)

const healthMetrics = computed(() =>
  metrics.value.filter(m => m.category === 'health')
)

const tempMetrics = computed(() =>
  metrics.value
    .filter(m => m.category === 'temperature')
    .map(m => ({
      ...m,
      numValue: parseFloat(m.value),
      valueMap: null,
    }))
)

const fanMetrics = computed(() =>
  metrics.value
    .filter(m => m.category === 'fans')
    .map(m => ({
      ...m,
      numValue: parseInt(m.value),
      valueMap: m.unit === 'RPM' ? null : FAN_STATUS_MAP,
    }))
)

const powerMetrics = computed(() =>
  metrics.value
    .filter(m => m.category === 'power')
    .map(m => ({
      ...m,
      numValue: parseFloat(m.value),
      valueMap: m.unit ? null : ILO_STATUS_MAP,
    }))
)

const otherMetrics = computed(() =>
  metrics.value.filter(m =>
    !['health', 'temperature', 'fans', 'power'].includes(m.category)
  )
)

// ── Health status (iz health metrik) ─────────────────────────────────────────
const healthStatus = computed(() => {
  const vals = healthMetrics.value.map(m => m.value)
  if (vals.some(v => v === '4')) return 'status-crit'
  if (vals.some(v => v === '3')) return 'status-warn'
  if (vals.every(v => v === '2')) return 'status-ok'
  return 'status-unknown'
})

const healthIcon = computed(() => {
  const s = healthStatus.value
  if (s === 'status-ok') return '✅'
  if (s === 'status-warn') return '⚠️'
  if (s === 'status-crit') return '🔴'
  return '❓'
})

const healthLabel = computed(() => {
  const s = healthStatus.value
  if (s === 'status-ok') return 'OK'
  if (s === 'status-warn') return 'Warning'
  if (s === 'status-crit') return 'Critical'
  return 'Unknown'
})

const lastUpdateAgo = computed(() => {
  if (!lastUpdate.value) return '—'
  const diff = Math.floor((Date.now() - lastUpdate.value) / 1000)
  if (diff < 60) return `${diff}s`
  return `${Math.floor(diff / 60)}m ${diff % 60}s`
})

const deviceTypeClass = computed(() => {
  const t = props.device.device_type
  if (t === 'management') return 'icon-management'
  if (t === 'switch' || t === 'router') return 'icon-network'
  return 'icon-server'
})

const deviceIcon = computed(() => {
  const t = props.device.device_type
  if (t === 'management') return '🖥️'
  if (t === 'switch') return '🔀'
  if (t === 'router') return '📡'
  if (t === 'ups') return '🔋'
  return '🖧'
})

// ── API klic ──────────────────────────────────────────────────────────────────
async function fetchMetrics() {
  try {
    // Pridobi zadnje vrednosti iz poller-ja
    const res = await fetch(
      `${props.apiBase}/api/devices/${props.device.id}/metrics/latest`
    )
    if (!res.ok) return

    const data = await res.json()
    // Pričakujemo: [{oid, label, value, unit, category, warn_threshold, crit_threshold}]
    metrics.value = (data.metrics || data || []).map(m => ({
      ...m,
      warnThreshold: m.warn_threshold ?? m.warnThreshold,
      critThreshold: m.crit_threshold ?? m.critThreshold,
    }))
    lastUpdate.value = Date.now()
  } catch {
    // Tiha napaka — refresh bo poskusil znova
  } finally {
    loading.value = false
  }
}

// ── Lifecycle ─────────────────────────────────────────────────────────────────
onMounted(() => {
  fetchMetrics()
  refreshTimer = setInterval(fetchMetrics, props.refreshInterval)
})

onUnmounted(() => {
  clearInterval(refreshTimer)
})

// ── Pomočniki ─────────────────────────────────────────────────────────────────

function translateValue(raw, valueMap) {
  if (!valueMap || raw === null || raw === undefined) return raw ?? '—'
  return valueMap[String(raw)] ?? raw
}

function statusClass(raw, valueMap) {
  const val = valueMap ? (valueMap[String(raw)] || raw) : raw
  const v = String(val).toLowerCase()
  if (v === 'ok' || v === '2') return 'status-ok'
  if (v === 'degraded' || v === '3') return 'status-warn'
  if (v === 'failed' || v === '4') return 'status-crit'
  if (v === 'not present' || v === '5') return 'status-absent'
  return 'status-unknown'
}

function fanStatusClass(raw, valueMap) {
  return statusClass(raw, valueMap)
}

function fanIsOk(raw, valueMap) {
  const status = statusClass(raw, valueMap)
  return status === 'status-ok' || status === 'status-unknown'
}

function tempColor(val, warn, crit) {
  if (val === null || val === undefined) return '#1e2830'
  if (crit && val >= crit) return '#ff3355'
  if (warn && val >= warn) return '#ffaa00'
  return '#00ff88'
}

function tempStatusClass(val, warn, crit) {
  if (val === null) return 'status-unknown'
  if (crit && val >= crit) return 'status-crit'
  if (warn && val >= warn) return 'status-warn'
  return 'status-ok'
}

function tempStatusLabel(val, warn, crit) {
  if (val === null) return '—'
  if (crit && val >= crit) return '🔴 Critical'
  if (warn && val >= warn) return '⚠️ Warning'
  return '✅ OK'
}

// Gauge SVG lok
function gaugePath() {
  return 'M 10 55 A 40 40 0 0 1 90 55'
}

function gaugeLen(val, max) {
  const pct = Math.min(1, Math.max(0, (val || 0) / (max || 100)))
  const total = 125.66  // pol kroga, r=40, π*40
  return `${pct * total} ${total}`
}
</script>

<style scoped>
/* ── Layout ──────────────────────────────────────────────────────────────── */
.device-dashboard {
  background: #0a0c0f;
  border-radius: 12px;
  color: #c8d8e8;
  font-family: 'Barlow', system-ui, sans-serif;
}

/* ── Header ──────────────────────────────────────────────────────────────── */
.dash-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid #1e2830;
  background: #0f1318;
  border-radius: 12px 12px 0 0;
}

.dash-device-info {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.device-icon {
  width: 48px; height: 48px;
  border-radius: 10px;
  display: flex; align-items: center; justify-content: center;
  font-size: 1.5rem;
  border: 1px solid #1e2830;
}

.icon-management { background: rgba(0,204,255,0.08); border-color: rgba(0,204,255,0.2); }
.icon-network    { background: rgba(0,255,136,0.08); border-color: rgba(0,255,136,0.2); }
.icon-server     { background: rgba(120,80,255,0.08); border-color: rgba(120,80,255,0.2); }

.dash-device-info h2 {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: #e2eaf2;
}

.device-meta { font-size: 0.78rem; color: #6a8090; }
.device-meta.sep { margin: 0 0.25rem; }

.dash-status { display: flex; flex-direction: column; align-items: flex-end; gap: 0.3rem; }

.health-badge {
  font-size: 0.8rem;
  padding: 0.3rem 0.75rem;
  border-radius: 6px;
  font-weight: 600;
}
.health-badge.status-ok    { background: rgba(0,255,136,0.1); color: #00ff88; border: 1px solid rgba(0,255,136,0.2); }
.health-badge.status-warn  { background: rgba(255,170,0,0.1); color: #ffaa00; border: 1px solid rgba(255,170,0,0.2); }
.health-badge.status-crit  { background: rgba(255,51,85,0.1); color: #ff3355; border: 1px solid rgba(255,51,85,0.2); }
.health-badge.status-unknown { background: #1e2830; color: #6a8090; border: 1px solid #2a3840; }

.last-update { font-size: 0.7rem; color: #4a6070; }

/* ── Loading / Empty ─────────────────────────────────────────────────────── */
.dash-loading, .dash-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 3rem;
  gap: 1rem;
  color: #6a8090;
}

.spinner {
  width: 32px; height: 32px;
  border: 2px solid #1e2830;
  border-top-color: #00ccff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.btn-discover {
  background: rgba(0,204,255,0.08);
  border: 1px solid rgba(0,204,255,0.2);
  color: #00ccff;
  border-radius: 8px;
  padding: 0.6rem 1.25rem;
  cursor: pointer;
  font-size: 0.875rem;
}

/* ── Body & Sections ─────────────────────────────────────────────────────── */
.dash-body { padding: 1.25rem 1.5rem; display: flex; flex-direction: column; gap: 1.5rem; }

.dash-section {}

.section-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.85rem;
  font-weight: 600;
  color: #6a8090;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin-bottom: 0.875rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid #1e2830;
}

/* ── Health Grid ─────────────────────────────────────────────────────────── */
.health-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.health-card {
  background: #0f1318;
  border: 1px solid #1e2830;
  border-radius: 8px;
  padding: 0.75rem 1rem;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-width: 160px;
}

.hc-label { font-size: 0.78rem; color: #6a8090; flex: 1; }
.hc-value { font-size: 0.85rem; font-weight: 600; }
.hc-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }

.health-card.status-ok    { border-color: rgba(0,255,136,0.15); }
.health-card.status-warn  { border-color: rgba(255,170,0,0.2); }
.health-card.status-crit  { border-color: rgba(255,51,85,0.2); }
.health-card.status-absent { opacity: 0.4; }

.status-ok    .hc-value { color: #00ff88; }
.status-warn  .hc-value { color: #ffaa00; }
.status-crit  .hc-value { color: #ff3355; }
.status-unknown .hc-value { color: #6a8090; }

.status-ok   .hc-dot { background: #00ff88; box-shadow: 0 0 6px #00ff88; }
.status-warn .hc-dot { background: #ffaa00; box-shadow: 0 0 6px #ffaa00; }
.status-crit .hc-dot { background: #ff3355; animation: blink 1s ease infinite; }
.status-unknown .hc-dot { background: #2a3840; }

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

/* ── Temperature Cards ───────────────────────────────────────────────────── */
.metric-cards {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.metric-card {
  background: #0f1318;
  border: 1px solid #1e2830;
  border-radius: 10px;
  padding: 1rem;
  min-width: 140px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.25rem;
}

.mc-label { font-size: 0.75rem; color: #6a8090; text-align: center; }

.gauge-svg { width: 90px; height: 56px; }

.mc-status { font-size: 0.75rem; font-weight: 600; }
.mc-status.status-ok   { color: #00ff88; }
.mc-status.status-warn { color: #ffaa00; }
.mc-status.status-crit { color: #ff3355; }
.mc-status.status-unknown { color: #4a6070; }

.mc-thresholds {
  display: flex;
  gap: 0.75rem;
  font-size: 0.65rem;
  color: #4a6070;
}

/* ── Fan Grid ────────────────────────────────────────────────────────────── */
.fan-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.fan-card {
  background: #0f1318;
  border: 1px solid #1e2830;
  border-radius: 10px;
  padding: 1rem;
  min-width: 100px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.4rem;
  text-align: center;
}

.fan-card.status-ok   { border-color: rgba(0,255,136,0.15); }
.fan-card.status-warn { border-color: rgba(255,170,0,0.2); }
.fan-card.status-crit { border-color: rgba(255,51,85,0.2); }

.fan-icon-wrap { font-size: 1.5rem; }

.fan-spinner { transition: all 0.3s; }
.fan-spinner.spinning { animation: spinFan 1.5s linear infinite; }
.fan-spinner.stopped  { filter: grayscale(1); opacity: 0.4; }

@keyframes spinFan { to { transform: rotate(360deg); } }

.fan-label { font-size: 0.72rem; color: #6a8090; }
.fan-value { font-size: 0.8rem; font-weight: 600; color: #e2eaf2; }
.fan-rpm   { font-size: 0.7rem; color: #4a6070; font-family: monospace; }

.fan-card.status-ok   .fan-value { color: #00ff88; }
.fan-card.status-warn .fan-value { color: #ffaa00; }
.fan-card.status-crit .fan-value { color: #ff3355; }

/* ── PSU Grid ─────────────────────────────────────────────────────────────── */
.psu-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.psu-card {
  background: #0f1318;
  border: 1px solid #1e2830;
  border-radius: 10px;
  padding: 1rem 1.25rem;
  min-width: 140px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.3rem;
  text-align: center;
}

.psu-card.status-ok     { border-color: rgba(0,255,136,0.15); }
.psu-card.status-warn   { border-color: rgba(255,170,0,0.2); }
.psu-card.status-crit   { border-color: rgba(255,51,85,0.2); }
.psu-card.status-absent { opacity: 0.35; }

.psu-icon { font-size: 1.5rem; }
.psu-label { font-size: 0.75rem; color: #6a8090; }
.psu-status { font-size: 0.85rem; font-weight: 600; }
.psu-watts  { font-size: 0.7rem; color: #4a6070; font-family: monospace; }

.psu-card.status-ok   .psu-status { color: #00ff88; }
.psu-card.status-warn .psu-status { color: #ffaa00; }
.psu-card.status-crit .psu-status { color: #ff3355; }
.psu-card.status-absent .psu-status { color: #4a6070; }

/* ── Other Metrics Table ─────────────────────────────────────────────────── */
.other-table-wrap {
  overflow-x: auto;
  border: 1px solid #1e2830;
  border-radius: 8px;
}

.other-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
}

.other-table th {
  padding: 0.5rem 0.75rem;
  background: #141920;
  color: #4a6070;
  text-align: left;
  font-weight: 500;
  border-bottom: 1px solid #1e2830;
}

.other-table td {
  padding: 0.4rem 0.75rem;
  border-bottom: 1px solid #0f1318;
  color: #c8d8e8;
}

.other-table tr:last-child td { border: none; }

.val-cell { font-family: monospace; color: #00ccff; }
.oid-cell { font-family: monospace; font-size: 0.7rem; color: #4a6070; }

/* ── Cat Tags ─────────────────────────────────────────────────────────────── */
.cat-tag {
  font-size: 0.68rem;
  padding: 0.15rem 0.4rem;
  border-radius: 4px;
  border: 1px solid #1e2830;
  color: #6a8090;
}
.cat-temperature { color: #ff6432; border-color: rgba(255,100,50,0.3); }
.cat-fans    { color: #00ccff; border-color: rgba(0,204,255,0.3); }
.cat-power   { color: #ffaa00; border-color: rgba(255,170,0,0.3); }
.cat-cpu     { color: #8060ff; border-color: rgba(120,80,255,0.3); }
.cat-memory  { color: #00ff88; border-color: rgba(0,255,136,0.3); }
.cat-network { color: #00b4c8; border-color: rgba(0,180,200,0.3); }
.cat-health  { color: #ff3355; border-color: rgba(255,51,85,0.3); }
</style>

<template>
  <div class="alerts-view">
    <div class="av-header">
      <div class="av-title">🔔 Alerts</div>
      <div class="av-actions">
        <!-- Snooze -->
        <div class="snooze-wrap" v-if="!snoozeUntil">
          <select v-model="snoozeMinutes" class="snooze-sel">
            <option :value="15">15 min</option>
            <option :value="30">30 min</option>
            <option :value="60">1 hour</option>
            <option :value="120">2 hours</option>
            <option :value="240">4 hours</option>
            <option :value="480">8 hours</option>
            <option :value="720">12 hours</option>
            <option :value="1440">24 hours</option>
            <option :value="4320">3 days</option>
            <option :value="10080">7 days</option>
            <option :value="525600">Indefinitely</option>
          </select>
          <button class="btn-snooze" @click="setSnooze">🔕 Mute notifications</button>
        </div>
        <div v-else class="snooze-active">
          🔕 Muted until {{ fmtTime(snoozeUntil) }}
          <button class="btn-snooze-clear" @click="clearSnooze">✕ Cancel</button>
        </div>
        <!-- Filtri -->
        <select v-model="filter.resolved" @change="loadAlerts" class="f-sel">
          <option :value="false">Active only</option>
          <option :value="true">All (including resolved)</option>
        </select>
        <select v-model="filter.severity" class="f-sel">
          <option value="">All severities</option>
          <option value="critical">🔴 Critical</option>
          <option value="warning">⚠️ Warning</option>
          <option value="info">ℹ️ Info</option>
        </select>
        <button class="btn-refresh" @click="loadAlerts">↻ Refresh</button>
      </div>
    </div>

    <!-- Statistika -->
    <div class="av-stats">
      <div class="av-stat" :class="stats.critical > 0 ? 'stat-crit' : ''">
        <span class="av-stat-num">{{ stats.critical }}</span>
        <span class="av-stat-lbl">🔴 Critical</span>
      </div>
      <div class="av-stat" :class="stats.warning > 0 ? 'stat-warn' : ''">
        <span class="av-stat-num">{{ stats.warning }}</span>
        <span class="av-stat-lbl">⚠️ Warning</span>
      </div>
      <div class="av-stat">
        <span class="av-stat-num">{{ stats.resolved }}</span>
        <span class="av-stat-lbl">✅ Resolved</span>
      </div>
      <div class="av-stat">
        <span class="av-stat-num">{{ stats.acknowledged }}</span>
        <span class="av-stat-lbl">👁️ Acknowledged</span>
      </div>
    </div>

    <!-- Tabela -->
    <div class="av-table-wrap">
      <div v-if="loading" class="av-loading">Loading...</div>
      <div v-else-if="!filteredAlerts.length" class="av-empty">
        ✅ No active alerts
      </div>
      <table v-else class="av-table">
        <thead>
          <tr>
            <th>Severity</th>
            <th>Time</th>
            <th>Device</th>
            <th>IP Address</th>
            <th>Type</th>
            <th>Message</th>
            <th>Status</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="a in filteredAlerts" :key="a.id"
              :class="rowClass(a)">
            <td>
              <span :class="['sev-badge', 'sev-'+a.severity]">
                {{ sevIcon(a.severity) }} {{ a.severity }}
              </span>
            </td>
            <td class="td-time">{{ fmtTime(a.triggered_at) }}</td>
            <td class="td-device">
              <a @click="$router.push('/devices/'+a.device_id+'/dashboard')" class="dev-link">
                {{ a.device_name || '—' }}
              </a>
            </td>
            <td class="td-ip mono">{{ a.ip_address || '—' }}</td>
            <td class="td-type">{{ a.alert_type }}</td>
            <td class="td-msg">{{ a.message }}</td>
            <td>
              <span v-if="a.resolved_at" class="status-badge status-resolved">✅ Resolved</span>
              <span v-else-if="a.acknowledged" class="status-badge status-ack">👁️ Acknowledged</span>
              <span v-else class="status-badge status-active">🔴 Active</span>
              <div v-if="a.resolved_at" class="td-resolved">{{ fmtTime(a.resolved_at) }}</div>
            </td>
            <td class="td-actions">
              <button v-if="!a.acknowledged && !a.resolved_at"
                class="btn-ack" @click="acknowledge(a)" title="Acknowledge alert">
                👁️
              </button>
              <button v-if="!a.resolved_at"
                class="btn-resolve" @click="resolve(a)" title="Mark as resolved">
                ✅
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

const alerts = ref([])
const loading = ref(true)
const snoozeUntil = ref(null)
const snoozeMinutes = ref(60)
const filter = ref({ resolved: false, severity: '' })
let timer = null

const filteredAlerts = computed(() => {
  return alerts.value.filter(a => {
    if (filter.value.severity && a.severity !== filter.value.severity) return false
    return true
  })
})

const stats = computed(() => ({
  critical: alerts.value.filter(a => a.severity==='critical' && !a.resolved_at).length,
  warning: alerts.value.filter(a => a.severity==='warning' && !a.resolved_at).length,
  resolved: alerts.value.filter(a => a.resolved_at).length,
  acknowledged: alerts.value.filter(a => a.acknowledged && !a.resolved_at).length,
}))

const fmtTime = (t) => {
  if (!t) return '—'
  return new Date(t).toLocaleString('en-GB', {
    day:'2-digit', month:'2-digit', year:'numeric',
    hour:'2-digit', minute:'2-digit', second:'2-digit'
  })
}

const sevIcon = (s) => s==='critical'?'🔴':s==='warning'?'⚠️':'ℹ️'

const rowClass = (a) => {
  if (a.resolved_at) return 'row-resolved'
  if (a.severity==='critical') return 'row-crit'
  if (a.severity==='warning') return 'row-warn'
  return ''
}

const loadAlerts = async () => {
  loading.value = true
  try {
    const r = await axios.get('/api/alerts', { params: { resolved: filter.value.resolved } })
    // Dodaj IP naslov iz device
    const devRes = await axios.get('/api/devices')
    const devMap = {}
    devRes.data.forEach(d => devMap[d.id] = d.ip_address?.replace('/32',''))
    alerts.value = r.data.map(a => ({ ...a, ip_address: devMap[a.device_id] || '—' }))
  } catch {}
  finally { loading.value = false }
}

const loadSnooze = async () => {
  try {
    const r = await axios.get('/api/alerts/snooze')
    snoozeUntil.value = r.data.snooze_until
  } catch {}
}

const setSnooze = async () => {
  try {
    const r = await axios.post('/api/alerts/snooze', { minutes: snoozeMinutes.value })
    snoozeUntil.value = r.data.snooze_until
  } catch(e) { alert('Error: ' + e.message) }
}

const clearSnooze = async () => {
  try {
    await axios.delete('/api/alerts/snooze')
    snoozeUntil.value = null
  } catch(e) { alert('Error: ' + e.message) }
}

const acknowledge = async (a) => {
  try {
    await axios.post(`/api/alerts/${a.id}/acknowledge`)
    a.acknowledged = true
  } catch(e) { alert('Error: ' + e.message) }
}

const resolve = async (a) => {
  try {
    await axios.post(`/api/alerts/${a.id}/resolve`)
    a.resolved_at = new Date().toISOString()
  } catch(e) { alert('Error: ' + e.message) }
}

onMounted(async () => {
  await Promise.all([loadAlerts(), loadSnooze()])
  timer = setInterval(loadAlerts, 30000)
})
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
.alerts-view { padding:16px; max-width:1600px; margin:0 auto; }
.av-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:20px; flex-wrap:wrap; gap:12px; }
.av-title { font-size:20px; font-weight:700; color:var(--text-main); }
.av-actions { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.snooze-wrap { display:flex; align-items:center; gap:6px; }
.snooze-sel { background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); padding:6px 10px; border-radius:6px; font-size:13px; }
.btn-snooze { background:#1a1500; border:1px solid #f0a500; color:#f0a500; padding:6px 14px; border-radius:6px; cursor:pointer; font-size:13px; font-weight:600; }
.btn-snooze:hover { background:#f0a500; color:#000; }
.snooze-active { background:#1a1500; border:1px solid #f0a500; color:#f0a500; padding:6px 14px; border-radius:6px; font-size:13px; display:flex; align-items:center; gap:8px; }
.btn-snooze-clear { background:none; border:none; color:#f0a500; cursor:pointer; font-size:14px; }
.f-sel { background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); padding:6px 10px; border-radius:6px; font-size:13px; }
.btn-refresh { background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); padding:6px 14px; border-radius:6px; cursor:pointer; }

/* Stats */
.av-stats { display:flex; gap:12px; margin-bottom:20px; flex-wrap:wrap; }
.av-stat { background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:16px 24px; display:flex; flex-direction:column; align-items:center; gap:4px; min-width:120px; }
.av-stat-num { font-size:32px; font-weight:700; color:var(--accent); }
.av-stat-lbl { font-size:12px; color:var(--text-dim); }
.stat-crit { border-color:#c62828; background:var(--red-bg); }
.stat-crit .av-stat-num { color:var(--red); }
.stat-warn { border-color:#e65100; background:var(--orange-bg); }
.stat-warn .av-stat-num { color:var(--orange); }

/* Tabela */
.av-table-wrap { background:var(--bg-card); border:1px solid var(--border); border-radius:10px; overflow:hidden; }
.av-loading, .av-empty { padding:60px; text-align:center; color:var(--text-dim); font-size:16px; }
.av-table { width:100%; border-collapse:collapse; font-size:13px; }
.av-table th { padding:10px 14px; background:var(--bg-input); color:var(--text-dim); text-align:left; font-size:11px; text-transform:uppercase; letter-spacing:.5px; border-bottom:1px solid var(--border); }
.av-table td { padding:10px 14px; border-bottom:1px solid var(--border); color:var(--text-main); vertical-align:middle; }
.av-table tr:last-child td { border-bottom:none; }
.row-crit { background:rgba(198,40,40,0.05); }
.row-warn { background:rgba(230,81,0,0.05); }
.row-resolved { opacity:0.6; }
.sev-badge { padding:3px 8px; border-radius:4px; font-size:11px; font-weight:700; white-space:nowrap; }
.sev-critical { background:var(--red-bg); color:var(--red); }
.sev-warning { background:var(--orange-bg); color:var(--orange); }
.sev-info { background:var(--accent-bg); color:var(--accent); }
.td-time { white-space:nowrap; color:var(--text-dim); font-size:12px; }
.td-device { font-weight:600; }
.dev-link { color:var(--accent); cursor:pointer; text-decoration:none; }
.dev-link:hover { text-decoration:underline; }
.td-ip { font-size:12px; color:var(--text-dim); }
.td-type { font-size:12px; font-family:monospace; color:var(--text-dim); }
.td-msg { max-width:400px; }
.td-resolved { font-size:10px; color:var(--text-dim); margin-top:2px; }
.status-badge { padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600; white-space:nowrap; }
.status-active { background:var(--red-bg); color:var(--red); }
.status-ack { background:var(--accent-bg); color:var(--accent); }
.status-resolved { background:var(--green-bg); color:var(--green); }
.td-actions { white-space:nowrap; }
.btn-ack { background:var(--accent-bg); border:1px solid var(--accent); color:var(--accent); padding:4px 8px; border-radius:4px; cursor:pointer; font-size:13px; margin-right:4px; }
.btn-ack:hover { background:var(--accent); color:#000; }
.btn-resolve { background:var(--green-bg); border:1px solid var(--green); color:var(--green); padding:4px 8px; border-radius:4px; cursor:pointer; font-size:13px; }
.btn-resolve:hover { background:var(--green); color:#000; }
.mono { font-family:monospace; }
</style>

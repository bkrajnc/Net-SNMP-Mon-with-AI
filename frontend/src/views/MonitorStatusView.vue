<template>
  <div class="monitor-view-root">
    <div class="monitor-header">
      <span class="monitor-title">🔍 Monitor Status</span>
      <span class="last-update">Updated: {{ lastUpdate }}</span>
    </div>

    <!-- PING -->
    <div class="section-title">📡 ICMP Ping Monitor</div>
    <div class="monitor-grid">
      <template v-if="loading">
        <div v-for="i in 2" :key="i" class="monitor-card mc-skeleton">
          <div class="skel-title"></div>
          <div class="skel-badge"></div>
          <div class="skel-metrics"></div>
        </div>
      </template>
      <template v-else>
        <div v-for="d in pingDevices" :key="d.id" class="monitor-card" :class="cardClass(d, 'ping')" @click="openDetail(d, 'ping')" @contextmenu.prevent="openCtx($event, d, 'ping')">
          <div class="mc-header">
            <span class="mc-name">{{ d.name }}</span>
            <span class="mc-badge" :class="badgeClass(d, 'ping')">
              {{ badgeLabel(d, 'ping') }}
            </span>
          </div>
          <div class="mc-ip">{{ d.ip_address }}</div>
          <div class="mc-metrics">
            <div class="mc-metric">
              <span class="mc-lbl">RTT avg</span>
              <span class="mc-val">{{ fmt(d.metrics?.ping_rtt_avg, 'ms') }}</span>
            </div>
            <div class="mc-metric">
              <span class="mc-lbl">RTT min</span>
              <span class="mc-val">{{ fmt(d.metrics?.ping_rtt_min, 'ms') }}</span>
            </div>
            <div class="mc-metric">
              <span class="mc-lbl">RTT max</span>
              <span class="mc-val">{{ fmt(d.metrics?.ping_rtt_max, 'ms') }}</span>
            </div>
            <div class="mc-metric">
              <span class="mc-lbl">Loss</span>
              <span class="mc-val" :class="d.metrics?.ping_loss_pct > 0 ? 'val-warn' : ''">
                {{ fmt(d.metrics?.ping_loss_pct, '%') }}
              </span>
            </div>
          </div>
          <div class="mc-sparkline">
            <svg viewBox="0 0 200 40" width="100%" height="40" preserveAspectRatio="none">
              <polyline v-if="d.history?.length > 1"
                :points="sparkPoints(d.history)"
                fill="none"
                :stroke="d.metrics?.ping_reachable === 1 ? '#4caf50' : '#f44336'"
                stroke-width="1.5"/>
            </svg>
          </div>
        </div>
        <div v-if="pingDevices.length === 0" class="no-devices">
          No ping devices — add a device with monitor_type='ping'
        </div>
      </template>
    </div>

    <!-- HTTP -->
    <div class="section-title" style="margin-top:24px">🌐 HTTP Monitor</div>
    <div class="monitor-grid">
      <template v-if="loading">
        <div v-for="i in 1" :key="i" class="monitor-card mc-skeleton">
          <div class="skel-title"></div>
          <div class="skel-badge"></div>
          <div class="skel-metrics"></div>
        </div>
      </template>
      <template v-else>
        <div v-for="d in httpDevices" :key="d.id" class="monitor-card" :class="cardClass(d, 'http')" @click="openDetail(d, 'http')" @contextmenu.prevent="openCtx($event, d, 'http')">
          <div class="mc-header">
            <span class="mc-name">{{ d.name }}</span>
            <span class="mc-badge" :class="badgeClass(d, 'http')">
              {{ badgeLabel(d, 'http') }}
            </span>
          </div>
          <div class="mc-ip">{{ d.url || d.ip_address }}</div>
          <div class="mc-metrics">
            <div class="mc-metric">
              <span class="mc-lbl">HTTP status</span>
              <span class="mc-val" :class="d.metrics?.http_status_code === 200 ? 'val-ok' : 'val-err'">
                {{ d.metrics?.http_status_code || '—' }}
              </span>
            </div>
            <div class="mc-metric">
              <span class="mc-lbl">Response</span>
              <span class="mc-val" :class="d.metrics?.http_response_ms > 2000 ? 'val-warn' : ''">
                {{ fmt(d.metrics?.http_response_ms, 'ms') }}
              </span>
            </div>
          </div>
          <div class="mc-sparkline">
            <svg viewBox="0 0 200 40" width="100%" height="40" preserveAspectRatio="none">
              <polyline v-if="d.history?.length > 1"
                :points="sparkPoints(d.history)"
                fill="none"
                :stroke="d.metrics?.http_reachable === 1 ? '#4caf50' : '#f44336'"
                stroke-width="1.5"/>
            </svg>
          </div>
        </div>
        <div v-if="httpDevices.length === 0" class="no-devices">
          No HTTP devices — add a device with monitor_type='http'
        </div>
      </template>
    </div>
    <!-- HOME DASH CONTEXT MENU -->
    <HomeDashContextMenu ref="ctxMenu" :title="ctxWidget?.label||'Monitor widget'" :widget="ctxWidget"/>

    <!-- MONITOR DETAIL MODAL -->
    <MonitorDetailModal
      v-if="detailDevice"
      :device="detailDevice"
      :monitor-type="detailType"
      :devices="detailType === 'ping' ? pingDevices : httpDevices"
      @close="detailDevice = null"
    />
  </div>
</template>

<script setup>
// HomeDashContextMenu
import HomeDashContextMenu from '../components/HomeDashContextMenu.vue'
import MonitorDetailModal from '../components/MonitorDetailModal.vue'
import { ref, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

const pingDevices = ref([])
const httpDevices = ref([])
const lastUpdate  = ref('—')
const loading     = ref(true)
let timer = null

const fmt = (v, unit) => {
  if (v === null || v === undefined) return '—'
  if (unit === 'ms') return v.toFixed(1) + ' ms'
  if (unit === '%')  return v.toFixed(0) + ' %'
  return String(v)
}

const sparkPoints = (history) => {
  if (!history || history.length < 2) return ''
  const vals = history.map(h => h.value)
  const min = Math.min(...vals), max = Math.max(...vals)
  const range = max - min || 1
  return history.map((h, i) => {
    const x = (i / (history.length - 1)) * 200
    const y = 38 - ((h.value - min) / range) * 34
    return x + ',' + y
  }).join(' ')
}

const cardClass = (d, type) => {
  const r = type === 'ping' ? d.metrics?.ping_reachable : d.metrics?.http_reachable
  if (r === undefined || r === null) return 'mc-unknown'
  return r === 1 ? 'mc-ok' : 'mc-fail'
}

const badgeClass = (d, type) => {
  const r = type === 'ping' ? d.metrics?.ping_reachable : d.metrics?.http_reachable
  if (r === undefined || r === null) return 'badge-unknown'
  return r === 1 ? 'badge-ok' : 'badge-fail'
}

const badgeLabel = (d, type) => {
  const r = type === 'ping' ? d.metrics?.ping_reachable : d.metrics?.http_reachable
  if (r === undefined || r === null) return '● UNKNOWN'
  return r === 1 ? '● OK' : '● FAILED'
}

const load = async () => {
  try {
    const r = await axios.get('/api/monitor/status')
    pingDevices.value = r.data.ping
    httpDevices.value = r.data.http
    lastUpdate.value = new Date().toLocaleTimeString('en-GB')
  } catch(e) {
    console.error('Monitor load error:', e)
  } finally {
    loading.value = false
  }
}


const ctxMenu = ref(null)
const ctxWidget = ref(null)
const detailDevice = ref(null)
const detailType = ref('ping')

const openDetail = (device, type) => {
  detailDevice.value = device
  detailType.value = type
}

const addToQueue = (widget) => {
  const QUEUE_KEY = 'hdash_queue'
  const current = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]')
  const exists = current.some(w => w.device_id===widget.device_id && w.metric_name===widget.metric_name)
  if (!exists) {
    current.push({ ...widget, qid: 'q_' + Date.now() })
    localStorage.setItem(QUEUE_KEY, JSON.stringify(current))
  }
  window.dispatchEvent(new CustomEvent('home-dashboard-add', { detail: widget }))
}

const openCtx = (event, device, type) => {
  // Shrani CEL device objekt - za clone kartice na Home
  ctxWidget.value = {
    source: 'monitor',
    monitor_type: type,
    device_id: device.id,
    label: device.name,
    widget_type: 'monitor_card',
    // Snapshot trenutnih podatkov
    device_snapshot: {
      id: device.id,
      name: device.name,
      ip_address: device.ip_address,
      url: device.url
    }
  }
  ctxMenu.value?.open(event)
}

onMounted(() => {
  load()
  timer = setInterval(load, 30000)
})
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
.monitor-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:20px; }
.monitor-title  { font-size:18px; font-weight:700; color:var(--text-main); }
.last-update    { font-size:11px; color:var(--text-dim); }
.section-title  { font-size:11px; text-transform:uppercase; letter-spacing:1px; color:var(--text-dim); margin-bottom:12px; }
.monitor-grid   { display:grid; grid-template-columns:repeat(auto-fill, minmax(260px,1fr)); gap:16px; }
.monitor-card   { background:var(--bg-card); border:1px solid var(--border); border-radius:12px; padding:18px; display:flex; flex-direction:column; gap:10px; transition:border-color .3s; cursor:pointer; }
.mc-ok      { border-color:#2e7d32; box-shadow:0 0 0 1px #2e7d3240; }
.mc-fail    { border-color:#c62828; box-shadow:0 0 0 1px #c6282840; }
.mc-unknown { border-color:var(--border); }
.mc-header  { display:flex; justify-content:space-between; align-items:center; }
.mc-name    { font-size:14px; font-weight:600; color:var(--text-main); }
.mc-badge   { font-size:11px; font-weight:700; padding:3px 10px; border-radius:20px; letter-spacing:0.5px; }
.badge-ok      { background:#1b5e20; color:#69f0ae; }
.badge-fail    { background:#b71c1c; color:#ff8a80; }
.badge-unknown { background:#1a1a1a; color:#666; }
.mc-ip      { font-size:11px; color:var(--text-dim); font-family:monospace; }
.mc-metrics { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
.mc-metric  { background:#12151f; border-radius:6px; padding:8px 10px; }
.mc-lbl     { font-size:10px; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.5px; display:block; margin-bottom:2px; }
.mc-val     { font-size:16px; font-weight:600; color:var(--accent); }
.val-ok     { color:#69f0ae; }
.val-err    { color:#ff8a80; }
.val-warn   { color:#ffb74d; }
.mc-sparkline { opacity:0.8; }
.no-devices { color:var(--text-dim); font-size:13px; grid-column:1/-1; text-align:center; padding:40px; border:2px dashed var(--border); border-radius:10px; }
.mc-skeleton { opacity:0.4; animation:pulse 1.5s ease-in-out infinite; }
.skel-title  { height:16px; background:#2a2d3a; border-radius:4px; width:60%; margin-bottom:8px; }
.skel-badge  { height:22px; background:#2a2d3a; border-radius:20px; width:30%; margin-left:auto; }
.skel-metrics { height:80px; background:#2a2d3a; border-radius:6px; margin-top:8px; }
@keyframes pulse { 0%,100%{opacity:0.4} 50%{opacity:0.7} }
</style>
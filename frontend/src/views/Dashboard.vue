<template>
  <div class="home-dash">
    <FirstTimeWizard v-if="showWizard" @done="showWizard=false; window.location.reload()" @skip="showWizard=false" />

    <!-- Stats -->
    <div class="stats-row">
      <div class="stat-card stat-link" @click="router.push('/devices')">
        <div class="stat-icon">🖥️</div>
        <div class="stat-body">
          <div class="stat-num">{{ devices.length }}</div>
          <div class="stat-label">Total devices</div>
        </div>
      </div>
      <div class="stat-card stat-link" :class="{ warn: alerts.length > 0 }" @click="router.push('/alerts')">
        <div class="stat-icon">🔔</div>
        <div class="stat-body">
          <div class="stat-num" :class="{ 'num-warn': alerts.length > 0 }">{{ alerts.length }}</div>
          <div class="stat-label">Active alerts</div>
        </div>
      </div>
      <div class="stat-card stat-link" @click="router.push('/syslog')">
        <div class="stat-icon">📋</div>
        <div class="stat-body">
          <div class="stat-num">{{ syslogCount }}</div>
          <div class="stat-label">Syslog (24h)</div>
        </div>
      </div>
      <div class="stat-card stat-actions">
        <button v-if="isAdmin" :class="['btn-edit', editMode ? 'btn-edit-on' : '']" @click="toggleEdit">
          {{ editMode ? '💾 Save' : '✏️ Edit' }}
        </button>
        <button v-if="editMode" class="btn-cancel" @click="cancelEdit">Cancel</button>
      </div>
    </div>

    <!-- EDIT MODE -->
    <div v-if="editMode" class="edit-panel">
      <div class="edit-header">
        <span class="edit-title">✏️ Grid editor</span>
        <button class="btn-sm" @click="addRow(1)">+ 1×</button>
        <button class="btn-sm" @click="addRow(2)">+ 2×</button>
        <button class="btn-sm" @click="addRow(3)">+ 3×</button>
        <button class="btn-sm" @click="addRow(4)">+ 4×</button>
      </div>
      <div class="edit-body">
        <!-- Sidebar -->
        <div class="widget-sidebar">
          <div class="sidebar-title">Widget queue</div>
          <div class="sidebar-hint">Drag widget into cell →</div>
          <div class="queue-list">
            <div v-if="!widgetQueue.length" class="queue-empty">
              No widgets.<br>Right-click a card<br>in Devices / Monitor<br>to add it here.
            </div>
            <div v-for="w in widgetQueue" :key="w.qid" class="queue-item"
                 draggable="true" @dragstart="dragWidget=w">
              <div class="qi-src" :class="'qi-'+(w.source||'device')">
                {{ w.source==='monitor' ? '📡 '+w.monitor_type?.toUpperCase() : '📊 '+deviceName(w.device_id) }}
              </div>
              <div class="qi-label">{{ w.label }}</div>
              <div class="qi-type">{{ w.widget_type }}</div>
              <button class="qi-del" @click="removeFromQueue(w)">✕</button>
            </div>
          </div>
        </div>

        <!-- Grid editor -->
        <div class="grid-editor">
          <div v-for="(row, ri) in editLayout" :key="row.id" class="row-editor">
            <div class="row-controls">
              <input v-model="row.label" placeholder="Row name..." class="row-label-inp"/>
              <label>Columns:
                <select @change="resizeCells(row, parseInt($event.target.value))" class="ctrl-sel">
                  <option v-for="n in [1,2,3,4]" :key="n" :value="n"
                    :selected="row.cells.length===n">{{ n }}×</option>
                </select>
              </label>
              <div class="width-inputs">
                <span class="wi-label">Widths (%):</span>
                <template v-for="(w,wi) in row.widths" :key="wi">
                  <input type="number" min="5" max="95" step="5" :value="w"
                    @change="updateWidth(row,wi,parseInt($event.target.value))"
                    class="ctrl-num wi-inp"/>
                  <span v-if="wi<row.widths.length-1" class="wi-sep">|</span>
                </template>
                <span class="wi-total" :class="widthsTotal(row)===100?'wi-ok':'wi-err'">
                  ={{ widthsTotal(row) }}%
                </span>
              </div>
              <label>Height:
                <input type="number" v-model.number="row.height" min="100" max="800" step="50" class="ctrl-num"/>px
              </label>
              <button class="btn-row-del" @click="editLayout.splice(ri,1)">🗑</button>
              <button class="btn-row-up" @click="moveRow(ri,-1)" :disabled="ri===0">↑</button>
              <button class="btn-row-dn" @click="moveRow(ri,1)" :disabled="ri===editLayout.length-1">↓</button>
            </div>
            <div class="row-cells"
              :style="{gridTemplateColumns:row.widths.map(w=>w+'fr').join(' '),minHeight:row.height+'px'}">
              <div v-for="cell in row.cells" :key="cell.id" class="cell-drop"
                :class="{occupied:cell.widget,'drag-over':dragOverCell===cell.id}"
                @dragover.prevent="dragOverCell=cell.id"
                @dragleave="dragOverCell=null"
                @drop="onDrop(cell)">
                <div v-if="cell.widget" class="cell-content">
                  <div class="cell-hdr">
                    <span class="cell-src">{{ cell.widget.source==='monitor'?'📡':'📊' }}</span>
                    <span class="cell-lbl">{{ cell.widget.label }}</span>
                    <button class="cell-del" @click="cell.widget=null">✕</button>
                  </div>
                  <div class="cell-dev">
                    {{ cell.widget.source==='monitor'
                      ? cell.widget.monitor_type?.toUpperCase()+' monitor'
                      : deviceName(cell.widget.device_id) }}
                  </div>
                  <div class="cell-wtype">Type: {{ cell.widget.widget_type }}</div>
                </div>
                <div v-else class="cell-empty">Drop widget here</div>
              </div>
            </div>
          </div>
          <div v-if="!editLayout.length" class="no-rows">Add a row using the buttons above</div>
        </div>
      </div>
    </div>

    <!-- PRIKAZ -->
    <div v-if="!editMode">
      <div v-if="!layout.length" class="empty-dash">
        <div class="empty-icon">📊</div>
        <div class="empty-text">Dashboard is empty</div>
        <div class="empty-sub">
          Click <strong>✏️ Edit</strong> to open the grid editor.<br>
          <strong>Right-click</strong> a card in Devices or Monitor to add it to the queue.
        </div>
        <button v-if="isAdmin" class="btn-edit" @click="toggleEdit">✏️ Edit dashboard</button>
      </div>

      <div v-for="row in layout" :key="row.id" class="dash-row-wrap">
        <div v-if="row.label" class="row-tab">{{ row.label }}</div>
      <div class="dash-row"
        :style="{gridTemplateColumns:row.widths.map(w=>w+'fr').join(' '),minHeight:row.height+'px'}">
          <div v-for="cell in row.cells" :key="cell.id" class="dash-cell">
          <div v-if="cell.widget" class="widget-card" :style="{height:row.height+'px'}">

            <!-- MONITOR CARD - clone Monitor strani -->
            <template v-if="cell.widget.widget_type==='monitor_card'">
              <div class="mc-wrap" :class="monitorCardClass(cell.widget)">
                <div class="mc-header">
                  <span class="mc-name">{{ cell.widget.label }}</span>
                  <span class="mc-badge" :class="monitorBadgeClass(cell.widget)">
                    {{ monitorBadgeLabel(cell.widget) }}
                  </span>
                </div>
                <div class="mc-ip">{{ getMonitorDevice(cell.widget)?.url || getMonitorDevice(cell.widget)?.ip_address }}</div>
                <!-- PING metrics -->
                <template v-if="cell.widget.monitor_type==='ping'">
                  <div class="mc-metrics">
                    <div class="mc-metric">
                      <span class="mc-lbl">RTT avg</span>
                      <span class="mc-val">{{ fmtMs(getMonitorDevice(cell.widget)?.metrics?.ping_rtt_avg) }}</span>
                    </div>
                    <div class="mc-metric">
                      <span class="mc-lbl">RTT min</span>
                      <span class="mc-val">{{ fmtMs(getMonitorDevice(cell.widget)?.metrics?.ping_rtt_min) }}</span>
                    </div>
                    <div class="mc-metric">
                      <span class="mc-lbl">RTT max</span>
                      <span class="mc-val">{{ fmtMs(getMonitorDevice(cell.widget)?.metrics?.ping_rtt_max) }}</span>
                    </div>
                    <div class="mc-metric">
                      <span class="mc-lbl">Loss</span>
                      <span class="mc-val" :class="getMonitorDevice(cell.widget)?.metrics?.ping_loss_pct > 0 ? 'val-warn':''">
                        {{ fmtPct(getMonitorDevice(cell.widget)?.metrics?.ping_loss_pct) }}
                      </span>
                    </div>
                  </div>
                </template>
                <!-- HTTP metrics -->
                <template v-else-if="cell.widget.monitor_type==='http'">
                  <div class="mc-metrics">
                    <div class="mc-metric">
                      <span class="mc-lbl">HTTP status</span>
                      <span class="mc-val" :class="getMonitorDevice(cell.widget)?.metrics?.http_status_code===200?'val-ok':'val-err'">
                        {{ getMonitorDevice(cell.widget)?.metrics?.http_status_code || '—' }}
                      </span>
                    </div>
                    <div class="mc-metric">
                      <span class="mc-lbl">Response</span>
                      <span class="mc-val" :class="getMonitorDevice(cell.widget)?.metrics?.http_response_ms > 2000 ? 'val-warn':''">
                        {{ fmtMs(getMonitorDevice(cell.widget)?.metrics?.http_response_ms) }}
                      </span>
                    </div>
                  </div>
                </template>
                <!-- Sparkline -->
                <div class="mc-sparkline">
                  <svg viewBox="0 0 200 40" width="100%" height="40" preserveAspectRatio="none">
                    <polyline v-if="getMonitorDevice(cell.widget)?.history?.length > 1"
                      :points="sparkPts(getMonitorDevice(cell.widget)?.history)"
                      fill="none"
                      :stroke="isMonitorOk(cell.widget) ? '#4caf50' : '#f44336'"
                      stroke-width="1.5"/>
                  </svg>
                </div>
              </div>
            </template>

            <!-- VALUE widget -->
            <template v-else-if="cell.widget.widget_type==='value'">
              <div class="w-title-bar">{{ cell.widget.label }}</div>
              <div class="w-dev">{{ deviceName(cell.widget.device_id) }}</div>
              <div class="w-bigval">{{ fmtLive(cell.widget) }}</div>
              <div class="w-time">{{ fmtTime(liveTime[cell.widget.device_id]) }}</div>
            </template>

            <!-- GAUGE widget - identičen kot Device strani -->
            <template v-else-if="cell.widget.widget_type==='gauge'">
              <div class="w-title-bar">{{ cell.widget.label }}</div>
              <div class="w-dev">{{ deviceName(cell.widget.device_id) }}</div>
              <svg viewBox="0 0 120 72" class="w-gauge">
                <path d="M10 66 A50 50 0 0 1 110 66" fill="none" stroke="var(--border)" stroke-width="12" stroke-linecap="round"/>
                <path d="M10 66 A50 50 0 0 1 110 66" fill="none"
                  :stroke="gaugeColor(getLive(cell.widget), cell.widget.settings?.max||100)"
                  stroke-width="12" stroke-linecap="round"
                  :stroke-dasharray="gaugeArc(getLive(cell.widget), cell.widget.settings?.max||100)"/>
                <text x="60" y="58" text-anchor="middle" fill="#e0e0e0" font-size="11" font-weight="700" font-family="monospace">
                  {{ fmtLive(cell.widget) }}
                </text>
              </svg>
              <div class="w-time">{{ fmtTime(liveTime[cell.widget.device_id]) }}</div>
            </template>

            <!-- TEMP widget -->
            <template v-else-if="cell.widget.widget_type==='temp'">
              <div class="w-title-bar">{{ cell.widget.label }}</div>
              <div class="w-dev">{{ deviceName(cell.widget.device_id) }}</div>
              <div :class="['w-temp', tempClass(getLive(cell.widget))]">
                {{ getLive(cell.widget)?.toFixed(0) ?? '—' }}°C
              </div>
              <div class="thermo-bar">
                <div class="thermo-fill" :style="{width:Math.min(100,getLive(cell.widget)||0)+'%', background:tempColor(getLive(cell.widget))}"></div>
              </div>
              <div class="w-time">{{ fmtTime(liveTime[cell.widget.device_id]) }}</div>
            </template>

            <!-- LINE widget - pravi ECharts graf z zvončki -->
            <template v-else-if="cell.widget.widget_type==='line'||cell.widget.widget_type==='bar'">
              <div class="w-chart-wrap" @click="modalWidget=cell.widget">
                <ChartWidget
                  :title="cell.widget.label + ' · ' + deviceName(cell.widget.device_id)"
                  :series="getChartSeries(cell.widget)"
                  :thresholdHi="cell.widget.threshold_hi"
                  :thresholdLo="cell.widget.threshold_lo"
                  :height="row.height - 20"
                  @expand="() => {}"
                />
              </div>
            </template>

            <!-- STATUS widget -->
            <template v-else-if="cell.widget.widget_type==='status'">
              <div class="w-title-bar">{{ cell.widget.label }}</div>
              <div class="w-dev">{{ deviceName(cell.widget.device_id) }}</div>
              <div :class="['w-status', resolveStatusClass(getLive(cell.widget))]">
                {{ resolveStatusLabel(cell.widget.metric_name, getLive(cell.widget)) }}
              </div>
              <div class="w-time">{{ fmtTime(liveTime[cell.widget.device_id]) }}</div>
            </template>

            <!-- GAUGE PSU/Watt widget -->
            <template v-else-if="cell.widget.widget_type==='gauge'&&(cell.widget.unit==='W'||cell.widget.metric_name?.toLowerCase().includes('capacity'))">
              <div class="w-title-bar">{{ cell.widget.label }}</div>
              <div class="w-dev">{{ deviceName(cell.widget.device_id) }}</div>
              <svg viewBox="0 0 120 72" class="w-gauge">
                <path d="M10 66 A50 50 0 0 1 110 66" fill="none" stroke="var(--border)" stroke-width="12" stroke-linecap="round"/>
                <path d="M10 66 A50 50 0 0 1 110 66" fill="none"
                  :stroke="gaugeColor(getLive(cell.widget), cell.widget.settings?.max||500)"
                  stroke-width="12" stroke-linecap="round"
                  :stroke-dasharray="gaugeArc(getLive(cell.widget), cell.widget.settings?.max||500)"/>
                <text x="60" y="55" text-anchor="middle" fill="#e0e0e0" font-size="10" font-weight="700" font-family="monospace">
                  ⚡ {{ getLive(cell.widget)?.toFixed(0) ?? '—' }} W
                </text>
              </svg>
              <div class="w-time">{{ fmtTime(liveTime[cell.widget.device_id]) }}</div>
            </template>

          </div>
          <div v-else class="cell-empty-view"></div>
        </div>
      </div><!-- /dash-row -->
      </div><!-- /dash-row-wrap -->
    </div>

  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, onActivated } from 'vue'
import { useRouter } from 'vue-router'
const router = useRouter()
import ChartWidget from '../components/ChartWidget.vue'
import FirstTimeWizard from '../components/FirstTimeWizard.vue'
import ChartModal from '../components/ChartModal.vue'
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


const devices      = ref([])
const showWizard   = ref(false)
const alerts       = ref([])
const syslogCount  = ref(0)
const layout       = ref([])
const editLayout   = ref([])
const editMode     = ref(false)
const widgetQueue  = ref([])
const liveData     = ref({})
const liveTime     = ref({})  // device_id -> zadnji timestamp
const chartData    = ref({})
const monitorData  = ref({ ping: [], http: [] })  // live monitor podatki
const dragWidget   = ref(null)
const dragOverCell = ref(null)
const modalWidget  = ref(null)
let pollTimer = null

const QUEUE_KEY = 'hdash_queue'

// ── Helpers ───────────────────────────────────────────────────────────────────
const deviceName = (id) => devices.value.find(d=>d.id===id)?.name || ('#'+id)

const getLive = (w) => {
  const d = liveData.value[w.device_id]
  if (!d) return null
  // Poskusi z metric_name direktno
  const firstMetric = w.metrics?.[0] || w.metric_name?.split(',')?.[0]?.trim() || w.metric_name
  const entry = d[firstMetric]
  if (entry && typeof entry === 'object' && 'value' in entry) {
    if (entry.time) liveTime.value[w.device_id] = entry.time
    return entry.value
  }
  return entry ?? null
}

const fmtLive = (w) => {
  const v = getLive(w)
  if (v==null) return '—'
  const u = (w.unit||'').toLowerCase()
  const n = (w.metric_name||'').toLowerCase()
  if (u==='ms') return v.toFixed(1)+' ms'
  if (u==='%'||n.includes('cpu')||n.includes('util')) return v.toFixed(1)+' %'
  if (u==='bps'||n.includes('bps')) {
    if (v>1e9) return (v/1e9).toFixed(2)+' Gbps'
    if (v>1e6) return (v/1e6).toFixed(2)+' Mbps'
    if (v>1e3) return (v/1e3).toFixed(1)+' kbps'
    return v.toFixed(0)+' bps'
  }
  if (u==='w'||n.includes('capacity')||n.includes('watt')) {
    if (v>=1000) return '⚡ '+(v/1000).toFixed(2)+' kW'
    return '⚡ '+v.toFixed(0)+' W'
  }
  if (u==='°c'||n.includes('temp')) return v.toFixed(1)+' °C'
  if (typeof v==='number') return v%1===0?String(v):v.toFixed(2)
  return String(v)
}

const fmtMs  = (v) => v==null ? '—' : v.toFixed(1)+' ms'
const fmtTime = (t) => t ? new Date(t).toLocaleString('en-GB',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}) : '—'
const tempClass = (v) => !v?'':v>=80?'temp-crit':v>=60?'temp-warn':v>=45?'temp-notice':'temp-ok'
const tempColor = (v) => !v?'var(--border)':v>=80?'#f44336':v>=60?'#ff9800':v>=45?'#4fc3f7':'#4caf50'
const VALUE_MAPS = { health:{1:'Other',2:'OK',3:'Degraded',4:'Failed',5:'Not Present'} }
const resolveStatusClass = (v) => {
  if (v==null) return 'ws-unk'
  const r=Math.round(v)
  return r===2?'ws-ok':r===3?'ws-warn':r>=4?'ws-fail':'ws-unk'
}
const resolveStatusLabel = (name, v) => {
  if (v==null) return '—'
  const n=(name||'').toLowerCase(), r=Math.round(v)
  if (n.includes('health')||n.includes('status')||n.includes('fan'))
    return VALUE_MAPS.health[r]||String(v)
  return String(v)
}
const fmtPct = (v) => v==null ? '—' : v.toFixed(0)+' %'

const getChart = (w) => chartData.value[w.device_id+'_'+w.metric_name] || []

const getChartSeries = (w) => {
  const metrics = w.metrics || (w.metric_name ? w.metric_name.split(',').map(m=>m.trim()) : [])
  return metrics.map(metric => ({
    name: metric,
    data: chartData.value[w.device_id+'_'+metric] || [],
    unit: w.unit || ''
  })).filter(s => s.data.length > 0)
}

const gaugeColor = (v,max) => {
  const p=(v||0)/max
  return p>0.8?'#f44336':p>0.6?'#ff9800':'#4fc3f7'
}
const gaugeArc = (v,max) => (Math.min(1,Math.max(0,(v||0)/max))*157)+' 157'

const sparkPts = (data) => {
  if (!data||data.length<2) return ''
  const vals=data.map(d=>d.value??d)
  const min=Math.min(...vals),max=Math.max(...vals),range=max-min||1
  return data.map((d,i)=>{
    const v=d.value??d
    const x=(i/(data.length-1))*200
    const y=38-((v-min)/range)*34
    return x+','+y
  }).join(' ')
}

// ── Monitor card helpers ──────────────────────────────────────────────────────
const getMonitorDevice = (widget) => {
  const type = widget.monitor_type
  const arr = type==='ping' ? monitorData.value.ping : monitorData.value.http
  return arr.find(d=>d.id===widget.device_id) || null
}

const isMonitorOk = (widget) => {
  const d = getMonitorDevice(widget)
  if (!d) return null
  const type = widget.monitor_type
  return type==='ping' ? d.metrics?.ping_reachable===1 : d.metrics?.http_reachable===1
}

const monitorCardClass = (widget) => {
  const ok = isMonitorOk(widget)
  if (ok===null) return 'mc-unknown'
  return ok ? 'mc-ok' : 'mc-fail'
}

const monitorBadgeClass = (widget) => {
  const ok = isMonitorOk(widget)
  if (ok===null) return 'badge-unknown'
  return ok ? 'badge-ok' : 'badge-fail'
}

const monitorBadgeLabel = (widget) => {
  const ok = isMonitorOk(widget)
  if (ok===null) return '● UNKNOWN'
  return ok ? '● OK' : '● FAILED'
}

// ── Grid ops ──────────────────────────────────────────────────────────────────
const addRow = (cols) => {
  const id='row_'+Date.now()
  const equal=Math.floor(100/cols),rest=100-equal*(cols-1)
  editLayout.value.push({
    id, height:220, label:'', cols,
    widths:Array.from({length:cols},(_,i)=>i===cols-1?rest:equal),
    cells:Array.from({length:cols},(_,i)=>({id:`${id}_c${i}`,widget:null}))
  })
}

const resizeCells = (row,target) => {
  while(row.cells.length<target) row.cells.push({id:`${row.id}_c${Date.now()}`,widget:null})
  row.cells=row.cells.slice(0,target)
  const equal=Math.floor(100/target),rest=100-equal*(target-1)
  row.widths=Array.from({length:target},(_,i)=>i===target-1?rest:equal)
  row.cols=target
}

const updateWidth = (row,idx,val) => {
  if(isNaN(val)||val<5) return
  row.widths[idx]=val
  const li=row.widths.length-1
  if(idx!==li) row.widths[li]=Math.max(5,100-row.widths.slice(0,li).reduce((a,b)=>a+b,0))
}

const widthsTotal = (row) => row.widths.reduce((a,b)=>a+b,0)

const moveRow = (i,dir) => {
  const arr=[...editLayout.value];const [item]=arr.splice(i,1);arr.splice(i+dir,0,item);editLayout.value=arr
}

const onDrop = (cell) => {
  if(!dragWidget.value) return
  cell.widget={...dragWidget.value}
  dragWidget.value=null;dragOverCell.value=null
}

// ── Queue ─────────────────────────────────────────────────────────────────────
const loadQueue = () => {
  try { widgetQueue.value=JSON.parse(localStorage.getItem(QUEUE_KEY)||'[]') } catch { widgetQueue.value=[] }
}
const saveQueue = () => localStorage.setItem(QUEUE_KEY,JSON.stringify(widgetQueue.value))
const removeFromQueue = (w) => { widgetQueue.value=widgetQueue.value.filter(q=>q.qid!==w.qid);saveQueue() }

const onAddToQueue = (e) => {
  const w=e.detail
  const exists=widgetQueue.value.some(q=>q.device_id===w.device_id&&q.label===w.label)
  if(!exists){widgetQueue.value.push({...w,qid:'q_'+Date.now()});saveQueue()}
}

// ── Edit ──────────────────────────────────────────────────────────────────────
const toggleEdit = async () => {
  if(editMode.value){
    await saveLayout()
    editMode.value=false
    await loadLiveData()
  } else {
    loadQueue()  // Vedno osveži iz localStorage
    editLayout.value=JSON.parse(JSON.stringify(layout.value))
    editMode.value=true
  }
}
const cancelEdit = () => { editLayout.value=[];editMode.value=false }

// ── API ───────────────────────────────────────────────────────────────────────
const loadDashboard = async () => {
  try {
    const r=await axios.get('/api/home-dashboard')
    const raw=r.data.layout||[]
    layout.value=raw.map(row=>{
      if(Array.isArray(row.cells)){
        const cols=row.cells.length||1
        const equal=Math.floor(100/cols),rest=100-equal*(cols-1)
        return {
          ...row,
          id:row.id||('row_'+Date.now()+Math.random()),
          widths:Array.isArray(row.widths)&&row.widths.length===cols?row.widths:Array.from({length:cols},(_,i)=>i===cols-1?rest:equal),
          cells:row.cells.map((c,i)=>({id:c.id||('c_'+i),widget:c.widget||null}))
        }
      }
      // Stari format migracija
      const cols=parseInt(row.cols)||1
      const equal=Math.floor(100/cols),rest=100-equal*(cols-1)
      return {
        id:'row_'+Date.now()+Math.random(),
        height:parseInt(row.height)||220,cols,
        widths:Array.from({length:cols},(_,i)=>i===cols-1?rest:equal),
        cells:Array.from({length:cols},(_,i)=>({id:'c_'+i,widget:null}))
      }
    })
  } catch(e){console.error('loadDashboard:',e);layout.value=[]}
}

const saveLayout = async () => {
  try{await axios.put('/api/home-dashboard',{layout:editLayout.value});layout.value=JSON.parse(JSON.stringify(editLayout.value))}
  catch(e){alert('Error: '+e.message)}
}

const loadAlerts = async () => {
  try {
    const r = await axios.get('/api/alerts')
    alerts.value = r.data
  } catch {}
}

const loadLiveData = async () => {
  // Monitor podatki (za monitor_card widgete)
  const hasMonitor=layout.value.flatMap(r=>r.cells).some(c=>c.widget?.widget_type==='monitor_card')
  if(hasMonitor){
    try{
      const r=await axios.get('/api/monitor/status')
      monitorData.value=r.data
    }catch{}
  }
  // Device live data
  const cells=layout.value.flatMap(r=>r.cells).filter(c=>c.widget&&c.widget.widget_type!=='monitor_card')
  const ids=[...new Set(cells.map(c=>c.widget.device_id).filter(Boolean))]
  for(const id of ids){
    try{const r=await axios.get(`/api/metrics/${id}/latest`);liveData.value[id]=r.data}catch{}
  }
  // Chart data - naloži VSE metrike (tudi multi-series)
  for(const cell of cells){
    const w=cell.widget
    if(w.widget_type!=='line') continue
    const metrics = w.metrics || (w.metric_name ? w.metric_name.split(',').map(m=>m.trim()) : [])
    for(const metric of metrics){
      const key=w.device_id+'_'+metric
      if(chartData.value[key]) continue
      try{
        const r=await axios.get(`/api/metrics/${w.device_id}`,{params:{metric:metric,hours:6}})
        chartData.value[key]=r.data.reverse()
      }catch{}
    }
  }
}

// Osveži queue ko se vrneš na Home (Vue Router keepAlive)
onActivated(() => {
  loadQueue()
})

onMounted(async()=>{
  loadQueue()
  window.addEventListener('home-dashboard-add',onAddToQueue)
  const [devRes,alertRes,sysRes]=await Promise.all([
    axios.get('/api/devices'),
    axios.get('/api/alerts').catch(()=>({data:[]})),
    axios.get('/api/syslog/stats').catch(()=>({data:[]})),
  ])
  devices.value=devRes.data
  if (devices.value.length === 0) showWizard.value = true
  alerts.value=alertRes.data
  try{syslogCount.value=Array.isArray(sysRes.data)?sysRes.data.reduce((s,r)=>s+Number(r.count||0),0):0}catch{syslogCount.value=0}
  await loadDashboard()
  await loadLiveData()
  pollTimer=setInterval(async()=>{ await loadLiveData(); await loadAlerts() },30000)
})
onUnmounted(()=>{window.removeEventListener('home-dashboard-add',onAddToQueue);clearInterval(pollTimer)})
</script>

<style scoped>
.home-dash{padding:16px;max-width:1600px;margin:0 auto}
.stats-row{display:flex;gap:12px;margin-bottom:20px;flex-wrap:wrap}
.stat-card{flex:1;min-width:140px;background:var(--bg-card);border:1px solid var(--border);border-radius:10px;padding:16px 20px;display:flex;align-items:center;gap:14px}
.stat-card.warn{border-color:#ff9800}
.stat-actions{flex-direction:column;align-items:stretch;gap:8px;justify-content:center;min-width:160px}
.stat-icon{font-size:24px;opacity:.8}
.stat-num{font-size:36px;font-weight:700;color:var(--accent);line-height:1}
.stat-num.num-warn{color:#ff9800}
.stat-label{color:var(--text-dim);font-size:11px;margin-top:3px;text-transform:uppercase;letter-spacing:.5px}
.stat-link{cursor:pointer;transition:all .2s}
.stat-link:hover{border-color:var(--accent)!important;transform:translateY(-2px);box-shadow:0 4px 12px rgba(0,0,0,0.2)}
.btn-edit{background:var(--bg-input);border:1px solid var(--border);color:var(--accent);padding:8px 16px;border-radius:7px;cursor:pointer;font-size:13px;font-weight:600;transition:all .2s;width:100%}
.btn-edit:hover,.btn-edit-on{background:var(--accent)!important;color:#000!important;border-color:var(--accent)!important}
.btn-cancel{background:none;border:1px solid var(--border);color:var(--text-dim);padding:6px;border-radius:7px;cursor:pointer;font-size:12px;width:100%}
.edit-panel{background:var(--bg-card);border:1px solid var(--border);border-radius:10px;margin-bottom:16px;overflow:hidden}
.edit-header{display:flex;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--border);background:var(--bg-input);flex-wrap:wrap}
.edit-title{font-weight:700;font-size:13px;margin-right:8px;color:var(--text-main)}
.btn-sm{padding:5px 12px;border-radius:6px;cursor:pointer;border:1px solid var(--border);background:var(--bg-input);color:var(--text-main);font-size:12px}
.btn-sm:hover{background:var(--accent);color:#000;border-color:var(--accent)}
.edit-body{display:flex;min-height:300px}
.widget-sidebar{width:210px;min-width:210px;border-right:1px solid var(--border);display:flex;flex-direction:column}
.sidebar-title{padding:10px 12px 2px;font-size:11px;font-weight:700;color:var(--text-dim);text-transform:uppercase;letter-spacing:.5px}
.sidebar-hint{padding:0 12px 8px;font-size:10px;color:var(--text-dim);opacity:.7;border-bottom:1px solid var(--border)}
.queue-list{overflow-y:auto;flex:1;padding:6px;display:flex;flex-direction:column;gap:4px}
.queue-empty{padding:16px 8px;text-align:center;color:var(--text-dim);font-size:11px;line-height:1.7}
.queue-item{background:var(--bg-input);border:1px solid var(--border);border-radius:7px;padding:7px 10px;cursor:grab;display:flex;flex-direction:column;gap:2px;position:relative}
.queue-item:hover{border-color:var(--accent)}
.queue-item:active{cursor:grabbing}
.qi-src{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.5px}
.qi-device,.qi-monitor{color:#81c784}
.qi-monitor{color:#4fc3f7}
.qi-label{font-size:12px;color:var(--text-main);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding-right:18px}
.qi-type{font-size:10px;color:var(--text-dim)}
.qi-del{position:absolute;top:6px;right:6px;background:none;border:none;color:var(--text-dim);cursor:pointer;font-size:12px;padding:0}
.qi-del:hover{color:#f44336}
.grid-editor{flex:1;padding:12px;display:flex;flex-direction:column;gap:10px}
.no-rows{color:var(--text-dim);text-align:center;padding:40px;font-size:13px}
.row-label-inp{background:var(--bg-input);border:1px solid var(--border);color:var(--text-main);border-radius:6px;padding:4px 10px;font-size:13px;font-weight:600;width:180px}
.row-label-inp::placeholder{color:var(--text-dim);font-weight:400}
.dash-row-wrap{position:relative;margin-bottom:12px;margin-top:28px}
.row-tab{position:absolute;top:-22px;left:0;background:var(--accent);color:#000;font-size:11px;font-weight:700;padding:3px 12px;border-radius:6px 6px 0 0;letter-spacing:.5px;z-index:1}
.row-editor{border:1px solid var(--border);border-radius:8px;overflow:hidden}
.row-controls{display:flex;align-items:center;gap:10px;padding:7px 10px;background:var(--bg-input);font-size:12px;flex-wrap:wrap;color:var(--text-main)}
.row-label{font-weight:600;color:var(--text-dim)}
.ctrl-sel{background:var(--bg-card);border:1px solid var(--border);color:var(--text-main);border-radius:4px;padding:3px 6px;font-size:12px}
.ctrl-num{width:58px;background:var(--bg-card);border:1px solid var(--border);color:var(--text-main);border-radius:4px;padding:3px 6px;font-size:12px}
.width-inputs{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
.wi-label{font-size:11px;color:var(--text-dim)}
.wi-inp{width:50px!important}
.wi-sep{color:var(--text-dim)}
.wi-total{font-size:11px;font-weight:600;padding:2px 6px;border-radius:4px}
.wi-ok{color:#4caf50;background:rgba(76,175,80,.1)}
.wi-err{color:#f44336;background:rgba(244,67,54,.1)}
.btn-row-del{margin-left:auto;background:none;border:none;cursor:pointer;color:#f44336;font-size:14px}
.btn-row-up,.btn-row-dn{background:none;border:none;cursor:pointer;color:var(--text-dim);font-size:14px}
.btn-row-up:disabled,.btn-row-dn:disabled{opacity:.3;cursor:not-allowed}
.row-cells{display:grid;gap:2px;padding:2px;background:var(--border)}
.cell-drop{background:var(--bg-card);display:flex;flex-direction:column;min-height:80px;transition:background .15s}
.cell-drop.drag-over{background:rgba(79,195,247,.1);outline:2px dashed var(--accent)}
.cell-empty{display:flex;align-items:center;justify-content:center;height:100%;color:var(--text-dim);font-size:12px;opacity:.5}
.cell-content{padding:8px;display:flex;flex-direction:column;gap:5px;flex:1}
.cell-hdr{display:flex;align-items:center;gap:6px}
.cell-src{font-size:14px;flex-shrink:0}
.cell-lbl{font-size:11px;font-family:monospace;color:var(--text-main);flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cell-del{background:none;border:none;cursor:pointer;color:var(--text-dim);font-size:12px;margin-left:auto}
.cell-del:hover{color:#f44336}
.cell-dev,.cell-wtype{font-size:10px;color:var(--text-dim)}
.empty-dash{background:var(--bg-card);border:2px dashed var(--border);border-radius:12px;padding:60px 20px;text-align:center;color:var(--text-dim);display:flex;flex-direction:column;gap:14px;align-items:center;margin-bottom:16px}
.empty-icon{font-size:48px}
.empty-text{font-size:18px;color:var(--text-main);font-weight:600}
.empty-sub{font-size:13px;line-height:1.7}
.dash-row{display:grid;gap:12px;margin-bottom:12px}
.dash-cell{min-height:80px}
.widget-card{background:var(--bg-card);border:1px solid var(--border);border-radius:10px;overflow:hidden;box-sizing:border-box;display:flex;flex-direction:column}
.cell-empty-view{background:transparent}
.w-chart-wrap{flex:1;height:100%;padding:4px;box-sizing:border-box;display:flex;flex-direction:column}
/* Monitor card clone */
.mc-wrap{padding:14px;display:flex;flex-direction:column;gap:8px;height:100%;box-sizing:border-box;border-radius:10px;border:1px solid var(--border);transition:border-color .3s}
.mc-ok{border-color:#2e7d32!important;box-shadow:0 0 0 1px #2e7d3240}
.mc-fail{border-color:#c62828!important;box-shadow:0 0 0 1px #c6282840}
.mc-unknown{border-color:var(--border)}
.mc-header{display:flex;justify-content:space-between;align-items:center}
.mc-name{font-size:14px;font-weight:600;color:var(--text-main)}
.mc-badge{font-size:11px;font-weight:700;padding:3px 10px;border-radius:20px;letter-spacing:.5px}
.badge-ok{background:#1b5e20;color:#69f0ae}
.badge-fail{background:#b71c1c;color:#ff8a80}
.badge-unknown{background:#1a1a1a;color:#666}
.mc-ip{font-size:11px;color:var(--text-dim);font-family:monospace}
.mc-metrics{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.mc-metric{background:var(--bg-input);border-radius:6px;padding:8px 10px}
.mc-lbl{font-size:10px;color:var(--text-dim);text-transform:uppercase;letter-spacing:.5px;display:block;margin-bottom:2px}
.mc-val{font-size:16px;font-weight:600;color:var(--accent)}
.val-ok{color:#69f0ae}
.val-err{color:#ff8a80}
.val-warn{color:#ffb74d}
.mc-sparkline{flex:1;min-height:30px}
/* Device widgets */
.w-hdr{display:flex;align-items:center;gap:6px;padding:14px 14px 0}
.w-src{font-size:14px}
.w-title{font-size:12px;color:var(--text-dim);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}
.w-dev{font-size:10px;color:var(--text-dim);opacity:.7;padding:0 14px}
.w-bigval{font-size:28px;font-weight:700;color:var(--accent);flex:1;display:flex;align-items:center;justify-content:center}
.w-gauge{width:100%;max-width:130px;margin:0 auto;display:block;flex:1}
.w-status{font-size:18px;font-weight:700;flex:1;display:flex;align-items:center;justify-content:center;border-radius:8px;margin:8px;padding:8px}
.ws-ok{color:#4caf50;background:rgba(76,175,80,.1)}
.ws-fail{color:#f44336;background:rgba(244,67,54,.1)}
.ws-unk{color:var(--text-dim);background:var(--bg-input)}
.w-spark{display:block;flex:1;min-height:40px;padding:0 14px}
.w-spark-val{font-size:15px;font-weight:600;color:var(--accent);text-align:right;padding:0 14px 8px}
.w-title-bar{font-size:12px;color:var(--text-dim);padding:12px 14px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.w-time{font-size:10px;color:var(--text-dim);text-align:right;padding:0 10px 8px;margin-top:auto}
.w-temp{font-size:26px;font-weight:700;text-align:center;padding:8px}
.temp-ok{color:#4caf50}.temp-notice{color:#4fc3f7}.temp-warn{color:#ff9800}.temp-crit{color:#f44336}
.thermo-bar{height:6px;background:var(--bg-input);border-radius:3px;overflow:hidden;margin:0 14px 8px}
.thermo-fill{height:100%;border-radius:3px;transition:width .3s}
.ws-warn{color:#ff9800;background:rgba(255,152,0,.1)}
</style>

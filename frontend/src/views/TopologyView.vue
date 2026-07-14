<template>
  <div class="topo-page">

    <!-- TOOLBAR -->
    <div class="toolbar">
      <span class="topo-title">🗺️ Network topology</span>
      <div class="toolbar-actions">
        <button class="btn" @click="runLldpScan" :disabled="scanning">
          <span v-if="scanning" class="spinner"></span>
          {{ scanning ? 'LLDP...' : '🔍 LLDP Scan' }}
        </button>
        <button class="btn btn-sec" @click="autoLayout">⚡ Auto layout</button>
        <button class="btn btn-sec" @click="toggleAddLink" :class="{ active: addingLink }">
          🔗 {{ addingLink ? 'Click 2nd device...' : 'Add link' }}
        </button>
        <button class="btn btn-sec" @click="savePositions">💾 Save</button>
        <button class="btn btn-danger" v-if="selectedEdgeId" @click="deleteEdge">🗑️ Delete link</button>
      </div>
      <div class="legend">
        <span class="leg-item"><span class="leg-line green"></span>UP</span>
        <span class="leg-item"><span class="leg-line red"></span>DOWN</span>
        <span class="leg-item"><span class="leg-line orange"></span>Manual</span>
        <span class="leg-item"><span class="leg-line gray"></span>Unknown</span>
      </div>
    </div>

    <div class="status-bar" v-if="statusMsg">{{ statusMsg }}</div>

    <!-- CANVAS -->
    <div class="topo-wrap">
      <div ref="topoEl" class="topo-canvas"></div>

      <!-- CONTEXT MENU (desni klik) -->
      <div class="ctx-menu" v-if="ctxMenu.show"
           :style="{ left: ctxMenu.x + 'px', top: ctxMenu.y + 'px' }">
        <div class="ctx-item" @click="openIconPicker">🖼️ Change icon</div>
        <div class="ctx-item" @click="openIfaceModal(ctxMenu.nodeId, null); ctxMenu.show=false">🔗 Add link</div>
        <div class="ctx-sep"></div>
        <div class="ctx-item" @click="goToDashboard">📊 Device dashboard</div>
        <div class="ctx-item ctx-close" @click="ctxMenu.show=false">✕ Close</div>
      </div>

      <!-- ICON PICKER -->
      <div class="modal-bg" v-if="iconPicker.show" @click.self="iconPicker.show=false">
        <div class="modal icon-modal">
          <div class="modal-header">
            <span>🖼️ Select icon for {{ iconPicker.nodeName }}</span>
            <button @click="iconPicker.show=false">✕</button>
          </div>
          <div class="icon-search">
            <input v-model="iconPicker.search" placeholder="Search icon..." />
          </div>
          <div class="icon-grid">
            <div
              v-for="icon in filteredIcons"
              :key="icon.file"
              class="icon-item"
              :class="{ selected: iconPicker.selected === icon.file }"
              @click="iconPicker.selected = icon.file"
              @dblclick="applyIcon"
              :title="icon.label"
            >
              <img :src="'/icons/Network-Icons-SVG-master/' + icon.file" :alt="icon.label" />
              <span>{{ icon.label }}</span>
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn" @click="applyIcon" :disabled="!iconPicker.selected">✅ Apply</button>
            <button class="btn btn-sec" @click="resetIcon">↺ Default icon</button>
            <button class="btn btn-sec" @click="iconPicker.show=false">Cancel</button>
          </div>
        </div>
      </div>

      <!-- NODE INFO PANEL -->
      <div class="info-panel" v-if="selectedNode && !selectedEdgeId">
        <div class="info-header">
          <span class="info-title">{{ selectedNode.label }}</span>
          <button class="info-close" @click="selectedNode=null">✕</button>
        </div>
        <div class="info-row"><span class="info-key">IP</span><code>{{ selectedNode.ip }}</code></div>
        <div class="info-row"><span class="info-key">Tip</span>{{ selectedNode.device_type || '—' }}</div>
        <div class="info-row">
          <span class="info-key">Status</span>
          <span :class="selectedNode.reachable ? 'st-up' : 'st-down'">
            {{ selectedNode.reachable ? '● UP' : '○ DOWN' }}
          </span>
        </div>
        <div class="info-actions">
          <router-link :to="'/devices/'+selectedNode.id+'/dashboard'" class="btn btn-sm">📊 Dashboard</router-link>
          <button class="btn btn-sm btn-sec" @click="openIconPickerForNode(selectedNode)">🖼️ Ikona</button>
        </div>
      </div>

      <!-- EDGE STATS PANEL -->
      <div class="edge-panel" v-if="edgeStats">
        <div class="edge-header">
          <span class="edge-title">🔗 Connection</span>
          <span :class="edgeStats.link_up ? 'st-up' : 'st-down'">
            {{ edgeStats.link_up ? '● UP' : '○ DOWN' }}
          </span>
          <button class="info-close" @click="edgeStats=null; selectedEdgeId=null">✕</button>
        </div>
        <div class="edge-side">
          <div class="edge-dev">{{ edgeStats.from.device_name }}</div>
          <div class="edge-iface"><code>{{ edgeStats.from.if_name }}</code>
            <span :class="edgeStats.from.status_label==='up' ? 'st-up':'st-down'" style="margin-left:6px;font-size:10px">{{ edgeStats.from.status_label }}</span>
          </div>
          <div class="bps-row">
            <span class="bps-in">↓ {{ edgeStats.from.bps_in || '—' }}</span>
            <span class="bps-out">↑ {{ edgeStats.from.bps_out || '—' }}</span>
          </div>
        </div>
        <div class="edge-arrow">⟷</div>
        <div class="edge-side">
          <div class="edge-dev">{{ edgeStats.to.device_name }}</div>
          <div class="edge-iface"><code>{{ edgeStats.to.if_name }}</code>
            <span :class="edgeStats.to.status_label==='up' ? 'st-up':'st-down'" style="margin-left:6px;font-size:10px">{{ edgeStats.to.status_label }}</span>
          </div>
          <div class="bps-row">
            <span class="bps-in">↓ {{ edgeStats.to.bps_in || '—' }}</span>
            <span class="bps-out">↑ {{ edgeStats.to.bps_out || '—' }}</span>
          </div>
        </div>
        <div class="mini-chart-wrap" v-if="edgeHistory">
          <canvas ref="miniChart" height="80"></canvas>
        </div>
        <button class="btn btn-sm" style="margin-top:8px;width:100%" @click="loadEdgeHistory">
          📈 {{ edgeHistory ? 'Refresh chart' : 'Show chart' }}
        </button>
      </div>
    </div>

    <!-- INTERFACE SELEKTOR MODAL -->
    <div class="modal-bg" v-if="ifaceModal.show" @click.self="ifaceModal.show=false">
      <div class="modal">
        <div class="modal-header">
          <span>🔗 Select interfaces for link</span>
          <button @click="ifaceModal.show=false" style="margin-left:auto">✕</button>
        </div>
        <div class="iface-selector">
          <div class="iface-col">
            <div class="iface-dev-title">{{ ifaceModal.fromName }}</div>
            <input class="iface-search" v-model="ifaceModal.fromSearch" placeholder="Search..."/>
            <div class="iface-list">
              <div v-if="ifaceModal.fromLoading" class="iface-empty">Loading...</div>
              <div v-for="iface in filteredFromIfaces" :key="iface.if_index"
                class="iface-item" :class="{ selected: ifaceModal.fromIf===iface.if_index }"
                @click="ifaceModal.fromIf=iface.if_index; ifaceModal.fromIfName=iface.if_name||iface.if_index">
                <span class="iface-dot" :class="iface.status_label"></span>
                <span class="iface-name">{{ iface.if_name || iface.if_index }}</span>
                <span class="iface-descr">{{ iface.if_alias || iface.if_descr }}</span>
                <span class="iface-bps" v-if="iface.bps_in||iface.bps_out">↓{{fmtBps(iface.bps_in)}} ↑{{fmtBps(iface.bps_out)}}</span>
              </div>
              <div v-if="!ifaceModal.fromLoading && !filteredFromIfaces.length" class="iface-empty">No interfaces</div>
            </div>
          </div>
          <div class="iface-arrow-mid">⟷</div>
          <div class="iface-col">
            <div class="iface-dev-title">{{ ifaceModal.toName }}</div>
            <input class="iface-search" v-model="ifaceModal.toSearch" placeholder="Search..."/>
            <div class="iface-list">
              <div v-if="ifaceModal.toLoading" class="iface-empty">Loading...</div>
              <div v-for="iface in filteredToIfaces" :key="iface.if_index"
                class="iface-item" :class="{ selected: ifaceModal.toIf===iface.if_index }"
                @click="ifaceModal.toIf=iface.if_index; ifaceModal.toIfName=iface.if_name||iface.if_index">
                <span class="iface-dot" :class="iface.status_label"></span>
                <span class="iface-name">{{ iface.if_name || iface.if_index }}</span>
                <span class="iface-descr">{{ iface.if_alias || iface.if_descr }}</span>
                <span class="iface-bps" v-if="iface.bps_in||iface.bps_out">↓{{fmtBps(iface.bps_in)}} ↑{{fmtBps(iface.bps_out)}}</span>
              </div>
              <div v-if="!ifaceModal.toLoading && !filteredToIfaces.length" class="iface-empty">No interfaces</div>
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <span class="modal-summary" v-if="ifaceModal.fromIf && ifaceModal.toIf">✅ {{ ifaceModal.fromIfName }} ⟷ {{ ifaceModal.toIfName }}</span>
          <button class="btn" :disabled="!ifaceModal.fromIf||!ifaceModal.toIf" @click="confirmAddEdge">Confirm</button>
          <button class="btn btn-sec" @click="ifaceModal.show=false">Cancel</button>
        </div>
      </div>
    </div>

    <!-- LLDP MODAL -->
    <div class="modal-bg" v-if="lldpResults.length" @click.self="lldpResults=[]">
      <div class="modal">
        <div class="modal-header">
          <span>🔍 LLDP links ({{ lldpResults.length }})</span>
          <button class="btn-confirm" @click="applyLldp">✅ Import all</button>
          <button @click="lldpResults=[]">✕</button>
        </div>
        <table class="modal-table">
          <thead><tr><th>Device</th><th>Port</th><th>Neighbor</th><th>Port</th><th>IP</th></tr></thead>
          <tbody>
            <tr v-for="r in lldpResults" :key="r.local_device+r.local_port">
              <td>{{ r.local_device }}</td><td><code>{{ r.local_port }}</code></td>
              <td><strong>{{ r.neighbor_name }}</strong></td><td><code>{{ r.neighbor_port }}</code></td>
              <td><code>{{ r.neighbor_ip||'—' }}</code></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import axios from 'axios'

let Network, DataSet, Chart
const topoEl    = ref(null)
const miniChart = ref(null)
const scanning  = ref(false)
const addingLink = ref(false)
const statusMsg  = ref('')
const selectedNode   = ref(null)
const selectedEdgeId = ref(null)
const edgeStats   = ref(null)
const edgeHistory = ref(null)
const lldpResults = ref([])

let network = null, nodes = null, edges = null
let linkSource = null, chartInstance = null

// ── IKONE ─────────────────────────────────────────────────────────────────────
const ICON_BASE = '/icons/Network-Icons-SVG-master/'

const ALL_ICONS = [
  { file: 'cisco-router.svg',                      label: 'Cisco Router' },
  { file: 'cisco-router-firewall.svg',             label: 'Cisco Router Firewall' },
  { file: 'cisco-switch-l2.svg',                   label: 'Cisco Switch L2' },
  { file: 'cisco-switch-l3.svg',                   label: 'Cisco Switch L3' },
  { file: 'cisco-switch-l3-with-rp.svg',           label: 'Cisco Switch L3 RP' },
  { file: 'cisco-switch-vss.svg',                  label: 'Cisco Switch VSS' },
  { file: 'cisco-nexus.svg',                       label: 'Cisco Nexus' },
  { file: 'cisco-asa.svg',                         label: 'Cisco ASA' },
  { file: 'generic-router-colour.svg',             label: 'Router' },
  { file: 'generic-router-square-colour.svg',      label: 'Router Square' },
  { file: 'generic-router-flat-label-colour.svg',  label: 'Router Flat' },
  { file: 'generic-switch-l2-v1-colour.svg',       label: 'Switch L2' },
  { file: 'generic-switch-l2-v2-colour.svg',       label: 'Switch L2 v2' },
  { file: 'generic-switch-l3-colour.svg',          label: 'Switch L3' },
  { file: 'generic-firewall-v1-colour.svg',        label: 'Firewall' },
  { file: 'generic-firewall-v2-colour.svg',        label: 'Firewall v2' },
  { file: 'generic-firewall-v1-colour-3d.svg',     label: 'Firewall 3D' },
  { file: 'generic-server-1.svg',                  label: 'Server 1' },
  { file: 'generic-server-2.svg',                  label: 'Server 2' },
  { file: 'generic-server-3.svg',                  label: 'Server 3' },
  { file: 'generic-adc-colour.svg',                label: 'ADC / Load Balancer' },
  { file: 'cloud-v1.svg',                          label: 'Cloud' },
  { file: 'cloud-v2.svg',                          label: 'Cloud v2' },
  { file: 'juniper-router.svg',                    label: 'Juniper Router' },
  { file: 'juniper-switch-l2.svg',                 label: 'Juniper Switch L2' },
  { file: 'juniper-switch-l3.svg',                 label: 'Juniper Switch L3' },
  { file: 'juniper-firewall-router.svg',           label: 'Juniper Firewall' },
  { file: 'arista-switch.svg',                     label: 'Arista Switch' },
  { file: 'f5-ltm.svg',                            label: 'F5 LTM' },
  { file: 'f5-gtm.svg',                            label: 'F5 GTM' },
  { file: 'vmware-compute.svg',                    label: 'VMware Compute' },
  { file: 'viptela-vedge.svg',                     label: 'Viptela vEdge' },
  { file: 'cumulus-router-v2.svg',                 label: 'Cumulus Router' },
  { file: 'cumulus-switch-v2.svg',                 label: 'Cumulus Switch' },
]

// Privzete ikone glede na device_type
function defaultIcon(deviceType) {
  const t = (deviceType || '').toLowerCase()
  if (t.includes('firewall') || t.includes('usg') || t.includes('asa')) return 'generic-firewall-v1-colour.svg'
  if (t.includes('router'))   return 'cisco-router.svg'
  if (t.includes('switch'))   return 'cisco-switch-l2.svg'
  if (t.includes('ap') || t.includes('wireless')) return 'generic-router-flat-label-colour.svg'
  if (t.includes('server'))   return 'generic-server-1.svg'
  if (t.includes('cloud'))    return 'cloud-v1.svg'
  return 'generic-router-colour.svg'
}

// ── ICON PICKER STATE ─────────────────────────────────────────────────────────
const iconPicker = ref({ show: false, nodeId: null, nodeName: '', selected: '', search: '' })
const filteredIcons = computed(() => {
  const s = iconPicker.value.search.toLowerCase()
  return ALL_ICONS.filter(i => !s || i.label.toLowerCase().includes(s))
})

function openIconPicker() {
  ctxMenu.value.show = false
  const node = nodes.get(ctxMenu.value.nodeId)
  if (!node) return
  iconPicker.value = {
    show: true,
    nodeId: node.id,
    nodeName: node.label,
    selected: node.iconFile || defaultIcon(node.device_type),
    search: '',
  }
}

function openIconPickerForNode(node) {
  iconPicker.value = {
    show: true,
    nodeId: node.id,
    nodeName: node.label,
    selected: node.iconFile || defaultIcon(node.device_type),
    search: '',
  }
}

async function applyIcon() {
  const file = iconPicker.value.selected
  const nodeId = iconPicker.value.nodeId
  if (!file || !nodeId) return
  nodes.update({
    id: nodeId,
    image: ICON_BASE + file,
    iconFile: file,
  })
  iconPicker.value.show = false
  await savePositions()
  setStatus(`Icon changed ✓`)
}

async function resetIcon() {
  const nodeId = iconPicker.value.nodeId
  const node = nodes.get(nodeId)
  if (!node) return
  const file = defaultIcon(node.device_type)
  nodes.update({ id: nodeId, image: ICON_BASE + file, iconFile: file })
  iconPicker.value.show = false
  await savePositions()
}

// ── CONTEXT MENU ──────────────────────────────────────────────────────────────
const ctxMenu = ref({ show: false, x: 0, y: 0, nodeId: null })

function goToDashboard() {
  if (ctxMenu.value.nodeId) {
    window.location.href = `/devices/${ctxMenu.value.nodeId}/dashboard`
  }
  ctxMenu.value.show = false
}

// ── INTERFACE MODAL ───────────────────────────────────────────────────────────
const ifaceModal = ref({
  show:false,
  fromId:null, fromName:'', fromIf:null, fromIfName:'', fromSearch:'', fromIfaces:[], fromLoading:false,
  toId:null,   toName:'',   toIf:null,   toIfName:'',   toSearch:'',   toIfaces:[],   toLoading:false,
})
const filteredFromIfaces = computed(() => {
  const s = ifaceModal.value.fromSearch.toLowerCase()
  return ifaceModal.value.fromIfaces.filter(i => !s||(i.if_name||'').toLowerCase().includes(s)||(i.if_alias||'').toLowerCase().includes(s))
})
const filteredToIfaces = computed(() => {
  const s = ifaceModal.value.toSearch.toLowerCase()
  return ifaceModal.value.toIfaces.filter(i => !s||(i.if_name||'').toLowerCase().includes(s)||(i.if_alias||'').toLowerCase().includes(s))
})

// ── INIT ──────────────────────────────────────────────────────────────────────
onMounted(async () => {
  await loadVisNetwork()
  await loadChart()
  await initTopology()
  document.addEventListener('click', hideCtxMenu)
})
onUnmounted(() => {
  if (network) network.destroy()
  document.removeEventListener('click', hideCtxMenu)
})

function hideCtxMenu(e) {
  if (!e.target.closest('.ctx-menu')) ctxMenu.value.show = false
}

async function loadVisNetwork() {
  if (window.vis) { Network=window.vis.Network; DataSet=window.vis.DataSet; return }
  await new Promise((res,rej) => {
    const css=document.createElement('link'); css.rel='stylesheet'
    css.href='https://cdnjs.cloudflare.com/ajax/libs/vis-network/9.1.9/dist/dist/vis-network.min.css'
    document.head.appendChild(css)
    const s=document.createElement('script')
    s.src='https://cdnjs.cloudflare.com/ajax/libs/vis-network/9.1.9/dist/vis-network.min.js'
    s.onload=()=>{ Network=window.vis.Network; DataSet=window.vis.DataSet; res() }
    s.onerror=rej; document.head.appendChild(s)
  })
}
async function loadChart() {
  if (window.Chart) { Chart=window.Chart; return }
  await new Promise((res,rej) => {
    const s=document.createElement('script')
    s.src='https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js'
    s.onload=()=>{ Chart=window.Chart; res() }; s.onerror=rej; document.head.appendChild(s)
  })
}

async function initTopology() {
  await nextTick()
  const [devRes, topoRes] = await Promise.all([
    axios.get('/api/devices'),
    axios.get('/api/topology').catch(()=>({data:{nodes:[],edges:[]}}))
  ])
  const devices   = devRes.data
  const savedTopo = topoRes.data

  const nodeData = devices.map(d => {
    const saved = savedTopo.nodes.find(n => n.id === d.id)
    const iconFile = saved?.icon_url || defaultIcon(d.device_type)
    const up = d.reachable !== false
    return {
      id: d.id, label: d.name,
      ip: (d.ip_address||'').replace('/32',''),
      device_type: d.device_type, reachable: up,
      iconFile,
      image: ICON_BASE + iconFile,
      shape: 'image', size: 40,
      x: saved?.x, y: saved?.y,
      font: { color: up ? '#e0e0e0' : '#f44336', size:12, face:'monospace', background:'rgba(0,0,0,0.5)', strokeWidth:0 },
      borderWidth: 2,
      color: {
        border: up ? '#4fc3f7' : '#f44336',
        background: 'transparent',
        highlight: { border:'#81d4fa', background:'transparent' },
        hover:     { border:'#81d4fa', background:'transparent' },
      },
    }
  })

  const edgeData = (savedTopo.edges||[]).map(e => ({ ...e, from:e.from, to:e.to, ...edgeStyle(e) }))
  nodes = new DataSet(nodeData)
  edges = new DataSet(edgeData)

  network = new Network(topoEl.value, { nodes, edges }, {
    physics: { enabled:true, stabilization:{iterations:150}, barnesHut:{gravitationalConstant:-8000,springLength:180} },
    interaction: { dragNodes:true, hover:true, selectConnectedEdges:false },
    nodes: { borderWidth:2 },
    edges: {
      font: { color:'#aaa', size:10, align:'middle', background:'rgba(0,0,0,0.4)' },
      smooth: { type:'curvedCW', roundness:0.08 },
      width:2, selectionWidth:4,
    },
  })

  network.on('click', onNetworkClick)
  network.on('oncontext', onRightClick)
  topoEl.value.addEventListener('contextmenu', (e) => e.preventDefault())
  network.on('selectEdge', onEdgeSelect)
  network.on('deselectEdge', () => { selectedEdgeId.value=null; edgeStats.value=null })
  network.on('dragEnd', p => { if(p.nodes.length) savePositions() })
  network.once('stabilizationIterationsDone', () => {
    network.setOptions({physics:{enabled:false}}); setStatus('Shema naložena ✓')
  })
  setInterval(updateEdgeColors, 60000)
}

function edgeStyle(e) {
  const known  = e.from_if_idx != null
  const isUp   = e.link_up
  const manual = (e.link_type||'manual') === 'manual'
  let color = known ? (isUp ? '#4caf50' : '#f44336') : (manual ? '#ff9800' : '#555')
  return { color:{color,highlight:color,hover:color}, dashes: manual&&!known ? [5,4]:false, width:2 }
}

async function updateEdgeColors() {
  for (const e of edges.get()) {
    if (!e.from_if_idx) continue
    try {
      const r = await axios.get(`/api/topology/edge/${e.id}/stats`)
      edges.update({ id:e.id, ...edgeStyle({...e, link_up:r.data.link_up}) })
    } catch {}
  }
}

// ── KLIK HANDLING ─────────────────────────────────────────────────────────────
function onNetworkClick(params) {
  ctxMenu.value.show = false
  if (params.nodes.length > 0) {
    const nid = params.nodes[0]
    if (addingLink.value) {
      if (!linkSource) { linkSource=nid; setStatus(`Izbrana: ${nodes.get(nid).label} — klikni ciljno`) }
      else if (linkSource !== nid) { openIfaceModal(linkSource, nid); addingLink.value=false; linkSource=null }
      return
    }
    selectedNode.value = nodes.get(nid); edgeStats.value=null; selectedEdgeId.value=null
  } else if (!params.edges.length) {
    selectedNode.value=null
  }
}

function onRightClick(params) {
  if (params.event) params.event.preventDefault()
  if (params.nodes.length > 0) {
    const event = params.event || params.pointer?.DOM
    const rect = topoEl.value.getBoundingClientRect()
    const x = (event?.clientX || 0) - rect.left
    const y = (event?.clientY || 0) - rect.top
    ctxMenu.value = {
      show: true,
      x: Math.min(x, rect.width - 200),
      y: Math.min(y, rect.height - 180),
      nodeId: params.nodes[0],
    }
  }
}

async function onEdgeSelect(params) {
  if (!params.edges.length) return
  const eid = params.edges[0]
  selectedEdgeId.value=eid; selectedNode.value=null; edgeStats.value=null; edgeHistory.value=null
  try {
    const r = await axios.get(`/api/topology/edge/${eid}/stats`)
    edgeStats.value = r.data
  } catch(e) { setStatus('Stats error: '+e.message) }
}

async function loadEdgeHistory() {
  if (!selectedEdgeId.value) return
  try {
    const r = await axios.get(`/api/topology/edge/${selectedEdgeId.value}/history`)
    edgeHistory.value = r.data
    await nextTick(); renderMiniChart(r.data)
  } catch {}
}

function renderMiniChart(data) {
  if (!miniChart.value) return
  if (chartInstance) chartInstance.destroy()
  const labels = (data.from_in||[]).map(p=>p.t.slice(11,16))
  chartInstance = new Chart(miniChart.value, {
    type:'line',
    data: { labels, datasets: [
      { label:'In',  data:(data.from_in||[]).map(p=>p.v),  borderColor:'#4caf50', tension:0.3, fill:false, pointRadius:0 },
      { label:'Out', data:(data.from_out||[]).map(p=>p.v), borderColor:'#2196f3', tension:0.3, fill:false, pointRadius:0 },
    ]},
    options: {
      responsive:true, animation:false,
      plugins:{ legend:{ labels:{ color:'#aaa', boxWidth:10, font:{size:10} } } },
      scales: {
        x:{ ticks:{color:'#555',font:{size:9}}, grid:{color:'#1e2235'} },
        y:{ ticks:{color:'#555',font:{size:9}}, grid:{color:'#1e2235'} },
      }
    }
  })
}

async function openIfaceModal(fromId, toId) {
  if (!toId) {
    // Če kličemo iz context menuja, počakamo na drugi klik
    addingLink.value = true
    linkSource = fromId
    ctxMenu.value.show = false
    setStatus(`Izbrana: ${nodes.get(fromId).label} — klikni ciljno napravo`)
    return
  }
  const fn=nodes.get(fromId), tn=nodes.get(toId)
  ifaceModal.value = {
    show:true,
    fromId, fromName:fn.label, fromIf:null, fromIfName:'', fromSearch:'', fromIfaces:[], fromLoading:true,
    toId,   toName:tn.label,   toIf:null,   toIfName:'',   toSearch:'',   toIfaces:[],   toLoading:true,
  }
  const [fRes, tRes] = await Promise.all([
    axios.get(`/api/devices/${fromId}/interfaces`).catch(()=>({data:[]})),
    axios.get(`/api/devices/${toId}/interfaces`).catch(()=>({data:[]})),
  ])
  ifaceModal.value.fromIfaces=fRes.data; ifaceModal.value.fromLoading=false
  ifaceModal.value.toIfaces=tRes.data;   ifaceModal.value.toLoading=false
}

function confirmAddEdge() {
  const { fromId, toId, fromIf, toIf, fromIfName, toIfName } = ifaceModal.value
  const eid = `manual-${fromId}-${toId}`
  const fromIface = ifaceModal.value.fromIfaces.find(i=>i.if_index===fromIf)
  const toIface   = ifaceModal.value.toIfaces.find(i=>i.if_index===toIf)
  const linkUp = fromIface?.status_label==='up' && toIface?.status_label==='up'
  const edge = {
    id:eid, from:fromId, to:toId,
    label:`${fromIfName} ↔ ${toIfName}`,
    link_type:'manual', from_if_idx:fromIf, to_if_idx:toIf,
    from_if_name:fromIfName, to_if_name:toIfName, link_up:linkUp,
    ...edgeStyle({link_type:'manual', from_if_idx:fromIf, link_up:linkUp}),
  }
  if (edges.get(eid)) edges.remove(eid)
  edges.add(edge)
  ifaceModal.value.show=false
  savePositions()
  setStatus(`✓ ${fromIfName} ↔ ${toIfName}`)
}

async function runLldpScan() {
  scanning.value=true; setStatus('LLDP skeniranje...')
  try {
    const r = await axios.post('/api/topology/lldp-scan')
    lldpResults.value = r.data.links||[]
    setStatus(`LLDP: ${lldpResults.value.length} povezav`)
  } catch(e) { setStatus('❌ LLDP: '+(e.response?.data?.detail||e.message)) }
  finally { scanning.value=false }
}

function applyLldp() {
  for (const link of lldpResults.value) {
    const fNode = nodes.getIds().find(id=>{ const n=nodes.get(id); return n.label===link.local_device||n.ip===link.local_ip })
    const tNode = nodes.getIds().find(id=>{ const n=nodes.get(id); return n.label===link.neighbor_name||n.ip===link.neighbor_ip })
    if (fNode && tNode) {
      const eid=`lldp-${fNode}-${tNode}`
      if (!edges.get(eid)) {
        edges.add({ id:eid, from:fNode, to:tNode,
          label:`${link.local_port} ↔ ${link.neighbor_port}`,
          link_type:'lldp', from_if_name:link.local_port, to_if_name:link.neighbor_port,
          link_up:null, ...edgeStyle({link_type:'lldp', from_if_idx:null, link_up:null})
        })
      }
    }
  }
  lldpResults.value=[]; savePositions(); updateEdgeColors()
}

function toggleAddLink() {
  addingLink.value=!addingLink.value; linkSource=null
  setStatus(addingLink.value ? 'Click first device' : '')
}
function deleteEdge() {
  if (selectedEdgeId.value) { edges.remove(selectedEdgeId.value); selectedEdgeId.value=null; edgeStats.value=null; savePositions() }
}
function autoLayout() {
  network.setOptions({physics:{enabled:true}})
  setTimeout(()=>network.setOptions({physics:{enabled:false}}),3000)
}
async function savePositions() {
  const pos = network.getPositions()
  const nodePos = Object.entries(pos).map(([id,p])=>({
    id:parseInt(id), x:Math.round(p.x), y:Math.round(p.y),
    icon_url: nodes.get(parseInt(id))?.iconFile || null,
  }))
  const edgeList = edges.get().map(e=>({
    id:e.id, from:e.from, to:e.to, label:e.label,
    link_type:e.link_type||'manual',
    from_if_idx:e.from_if_idx||null, to_if_idx:e.to_if_idx||null,
    from_if_name:e.from_if_name||null, to_if_name:e.to_if_name||null,
  }))
  try { await axios.post('/api/topology/save',{nodes:nodePos,edges:edgeList}); setStatus('Saved ✓') }
  catch { setStatus('❌ Save error') }
}
function fmtBps(v) {
  if (!v) return '0'
  if (v>=1e9) return (v/1e9).toFixed(1)+'G'
  if (v>=1e6) return (v/1e6).toFixed(1)+'M'
  if (v>=1e3) return (v/1e3).toFixed(0)+'K'
  return Math.round(v)+''
}
function setStatus(msg) {
  statusMsg.value=msg
  if (msg) setTimeout(()=>{ if(statusMsg.value===msg) statusMsg.value='' },4000)
}
</script>

<style scoped>
.topo-page { display:flex; flex-direction:column; height:calc(100vh - 76px); }

.toolbar { background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:10px 16px; display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:8px; }
.topo-title { font-weight:700; color:var(--accent); font-size:14px; }
.toolbar-actions { display:flex; gap:8px; }
.btn { background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); padding:6px 12px; border-radius:6px; cursor:pointer; font-size:12px; display:flex; align-items:center; gap:5px; transition:all .15s; }
.btn:hover { border-color:var(--accent); }
.btn:disabled { opacity:.5; cursor:not-allowed; }
.btn.btn-sec { color:var(--text-sub); }
.btn.active { background:var(--accent-bg); border-color:var(--accent); color:var(--accent); }
.btn.btn-danger { border-color:var(--red); color:var(--red); }
.btn.btn-sm { padding:4px 9px; font-size:11px; }
.btn-confirm { background:var(--green-bg); border:1px solid var(--green); color:var(--green); padding:5px 12px; border-radius:6px; cursor:pointer; font-size:12px; }
.legend { margin-left:auto; display:flex; gap:10px; font-size:11px; color:var(--text-sub); align-items:center; }
.leg-item { display:flex; align-items:center; gap:5px; }
.leg-line { width:16px; height:3px; border-radius:2px; }
.leg-line.green{background:#4caf50} .leg-line.red{background:#f44336} .leg-line.orange{background:#ff9800} .leg-line.gray{background:#555}
.status-bar { background:var(--bg-input); border:1px solid var(--border); border-radius:6px; padding:5px 14px; font-size:12px; color:var(--accent); margin-bottom:6px; }
.topo-wrap { flex:1; position:relative; background:var(--bg-main); border:1px solid var(--border); border-radius:10px; overflow:hidden; }
.topo-canvas { width:100%; height:100%; }

/* CONTEXT MENU */
.ctx-menu {
  position:absolute; background:var(--bg-card); border:1px solid var(--border);
  border-radius:8px; padding:4px 0; min-width:180px; z-index:100;
  box-shadow: 0 4px 16px rgba(0,0,0,0.3);
}
.ctx-item { padding:8px 16px; font-size:13px; cursor:pointer; color:var(--text-main); }
.ctx-item:hover { background:var(--bg-hover); }
.ctx-sep { height:1px; background:var(--border); margin:4px 0; }
.ctx-close { color:var(--text-dim); }

/* INFO PANEL */
.info-panel { position:absolute; top:14px; right:14px; width:220px; background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:14px; }
.info-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; }
.info-title { font-weight:700; color:var(--accent); font-size:13px; }
.info-close { background:none; border:none; color:var(--text-dim); cursor:pointer; font-size:14px; }
.info-row { display:flex; align-items:center; gap:8px; padding:4px 0; border-bottom:1px solid var(--border); font-size:12px; }
.info-key { color:var(--text-dim); min-width:50px; font-size:10px; text-transform:uppercase; }
.info-actions { margin-top:10px; display:flex; gap:6px; }
.st-up{color:#4caf50;font-weight:600} .st-down{color:#f44336;font-weight:600}
code { color:var(--accent); font-family:monospace; font-size:11px; }

/* EDGE PANEL */
.edge-panel { position:absolute; top:14px; right:14px; width:300px; background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:14px; }
.edge-header { display:flex; align-items:center; gap:8px; margin-bottom:10px; }
.edge-title { font-weight:700; color:var(--accent); font-size:13px; flex:1; }
.edge-side { background:var(--bg-input); border-radius:7px; padding:9px; margin-bottom:5px; }
.edge-dev { font-weight:700; font-size:12px; color:var(--text-main); margin-bottom:3px; }
.edge-iface { font-size:11px; color:var(--text-sub); display:flex; align-items:center; flex-wrap:wrap; gap:3px; margin-bottom:3px; }
.bps-row { display:flex; gap:12px; font-size:11px; }
.bps-in{color:#4caf50} .bps-out{color:#2196f3}
.edge-arrow { text-align:center; color:var(--accent); font-size:16px; margin:3px 0; }
.mini-chart-wrap { background:var(--bg-input); border-radius:6px; padding:6px; margin-top:6px; }

/* ICON PICKER MODAL */
.modal-bg { position:fixed; inset:0; background:#00000099; display:flex; align-items:center; justify-content:center; z-index:200; }
.modal { background:var(--bg-card); border:1px solid var(--border); border-radius:12px; padding:18px; width:92%; max-width:820px; max-height:80vh; display:flex; flex-direction:column; gap:10px; overflow:hidden; }
.icon-modal { max-width:700px; }
.modal-header { display:flex; align-items:center; gap:10px; font-weight:700; color:var(--accent); font-size:13px; }
.modal-header button { background:var(--bg-input); border:1px solid var(--border); color:var(--text-sub); padding:4px 10px; border-radius:5px; cursor:pointer; font-size:12px; margin-left:auto; }
.icon-search input { width:100%; background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); padding:7px 12px; border-radius:6px; font-size:13px; }
.icon-grid { display:grid; grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); gap:8px; overflow-y:auto; flex:1; padding:4px; }
.icon-item { display:flex; flex-direction:column; align-items:center; gap:6px; padding:10px 6px; border:1px solid var(--border); border-radius:8px; cursor:pointer; transition:all .15s; background:var(--bg-input); }
.icon-item:hover { border-color:var(--accent); background:var(--bg-hover); }
.icon-item.selected { border-color:var(--accent); background:var(--accent-bg); }
.icon-item img { width:48px; height:48px; object-fit:contain; }
.icon-item span { font-size:10px; color:var(--text-sub); text-align:center; line-height:1.2; }
.modal-footer { display:flex; align-items:center; gap:10px; padding-top:10px; border-top:1px solid var(--border); }
.modal-summary { flex:1; font-size:12px; color:var(--green); }

/* IFACE MODAL */
.iface-selector { display:flex; gap:10px; flex:1; overflow:hidden; min-height:0; }
.iface-col { flex:1; display:flex; flex-direction:column; gap:6px; min-height:0; }
.iface-dev-title { font-weight:700; color:var(--accent); font-size:12px; padding-bottom:5px; border-bottom:1px solid var(--border); }
.iface-search { background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); padding:5px 9px; border-radius:5px; font-size:12px; width:100%; }
.iface-list { flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:2px; }
.iface-item { display:flex; align-items:center; gap:7px; padding:6px 9px; border-radius:5px; border:1px solid transparent; cursor:pointer; background:var(--bg-input); font-size:11px; transition:all .1s; }
.iface-item:hover { background:var(--bg-hover); border-color:var(--border); }
.iface-item.selected { background:var(--accent-bg); border-color:var(--accent); }
.iface-dot { width:7px; height:7px; border-radius:50%; flex-shrink:0; background:var(--text-dim); }
.iface-dot.up{background:#4caf50} .iface-dot.down{background:#f44336}
.iface-name { font-weight:600; color:var(--text-main); min-width:70px; }
.iface-descr { color:var(--text-dim); font-size:10px; flex:1; }
.iface-bps { color:var(--accent); font-size:10px; font-family:monospace; }
.iface-empty { color:var(--text-dim); font-size:12px; padding:12px; text-align:center; }
.iface-arrow-mid { display:flex; align-items:center; color:var(--accent); font-size:20px; }

.modal-table { width:100%; border-collapse:collapse; font-size:12px; }
.modal-table th { text-align:left; padding:7px 10px; color:var(--text-dim); border-bottom:1px solid var(--border); }
.modal-table td { padding:6px 10px; border-bottom:1px solid var(--border-sub); }
.modal-table tr:hover td { background:var(--bg-hover); }
.spinner { display:inline-block; width:11px; height:11px; border:2px solid var(--accent); border-top-color:transparent; border-radius:50%; animation:spin .7s linear infinite; }
@keyframes spin { to{transform:rotate(360deg)} }
</style>

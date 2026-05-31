<template>
  <teleport to="body">
    <div class="modal-overlay" @click.self="$emit('close')">
      <div class="modal-box">
        <div class="modal-header">
          <span class="modal-title">{{ title }}</span>
          <div class="modal-actions">
            <select v-model="hours" @change="fetchData" class="modal-range">
              <option value="1">1 hour</option>
              <option value="6">6 hours</option>
              <option value="24">24 hours</option>
              <option value="72">3 days</option>
              <option value="168">7 days</option>
              <option value="720">30 days</option>
            </select>
            <button class="modal-close" @click="$emit('close')">✕</button>
          </div>
        </div>
        <div class="modal-series-sel" v-if="extraMetrics?.length">
          <span class="ms-label">Add metric:</span>
          <select v-model="selectedExtra" class="modal-range">
            <option value="">— izberi —</option>
            <option v-for="m in extraMetrics" :key="m" :value="m">{{ m }}</option>
          </select>
          <button class="btn-add-series" @click="addSeries">+ Add</button>
          <span v-for="(s,i) in activeSeries" :key="s" class="series-tag">
            {{ s }} <button @click="removeSeries(i)">✕</button>
          </span>
        </div>
        <div ref="chartEl" class="modal-chart"></div>
      </div>
    </div>
  </teleport>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'
import axios from 'axios'

const props = defineProps({
  title: String,
  deviceId: Number,
  metrics: Array,      // primarne metrike
  extraMetrics: Array, // vse razpoložljive metrike za dodajanje
  unit: String
})
const emit = defineEmits(['close'])

const chartEl = ref(null)
const hours = ref(24)
const activeSeries = ref([...( props.metrics || [])])
const selectedExtra = ref('')
const seriesData = ref({})
let chart = null

const colors = ['#4fc3f7','#81c784','#ffb74d','#f06292','#ce93d8','#80cbc4','#fff176']

const formatVal = (v, unit) => {
  if (v==null) return '—'
  const u=(unit||'').toLowerCase()
  if (u.includes('°c')||u.includes('temp')) return v.toFixed(1)+' °C'
  if (u==='w'||u==='watt') return v>=1000?(v/1000).toFixed(2)+' kW':v.toFixed(0)+' W'
  if (u==='bps') {
    if (v>1e9) return (v/1e9).toFixed(2)+' Gbps'
    if (v>1e6) return (v/1e6).toFixed(2)+' Mbps'
    if (v>1e3) return (v/1e3).toFixed(1)+' kbps'
    return v.toFixed(0)+' bps'
  }
  if (v>1e9) return (v/1e9).toFixed(2)+'G'
  if (v>1e6) return (v/1e6).toFixed(2)+'M'
  return v%1===0?String(v):v.toFixed(2)
}

const fetchData = async () => {
  for (const metric of activeSeries.value) {
    try {
      const r = await axios.get(`/api/metrics/${props.deviceId}`, {
        params: { metric, hours: hours.value }
      })
      seriesData.value[metric] = r.data.reverse()
    } catch {}
  }
  updateChart()
}

const buildOption = () => ({
  backgroundColor: '#1e1e2e',
  animation: false,
  grid: { top: 40, right: 24, bottom: 60, left: 70 },
  tooltip: {
    trigger: 'axis',
    backgroundColor: '#181825',
    borderColor: '#444',
    textStyle: { color: '#cdd6f4', fontSize: 12 },
    formatter: (params) => {
      const t = new Date(params[0].value[0]).toLocaleString('en-GB')
      let s = `<div style="margin-bottom:4px;color:#888;font-size:11px">${t}</div>`
      params.forEach((p,i) => {
        s += `<div><span style="color:${p.color}">●</span> ${p.seriesName}: <b>${formatVal(p.value[1], props.unit)}</b></div>`
      })
      return s
    }
  },
  legend: {
    top: 8, textStyle: { color: '#888', fontSize: 12 },
    itemWidth: 14, itemHeight: 14
  },
  toolbox: {
    right: 60, top: 4,
    feature: {
      dataZoom: { yAxisIndex: 'none', title: { zoom:'Zoom', back:'Back' } },
      restore: { title: 'Reset' },
      saveAsImage: { title: 'Save' }
    },
    iconStyle: { borderColor: '#666' }
  },
  dataZoom: [
    { type: 'inside', xAxisIndex: 0 },
    { type: 'slider', xAxisIndex: 0, height: 24, bottom: 8,
      borderColor: '#333', fillerColor: 'rgba(79,195,247,0.15)',
      handleStyle: { color: '#4fc3f7' },
      textStyle: { color: '#666', fontSize: 10 } }
  ],
  xAxis: {
    type: 'time',
    axisLine: { lineStyle: { color: '#444' } },
    axisLabel: { color: '#888', fontSize: 11 },
    splitLine: { lineStyle: { color: '#2a2a3e' } }
  },
  yAxis: {
    type: 'value',
    axisLine: { show: false },
    axisLabel: { color: '#888', fontSize: 11,
      formatter: v => formatVal(v, props.unit) },
    splitLine: { lineStyle: { color: '#2a2a3e' } }
  },
  series: activeSeries.value.map((metric, i) => ({
    name: metric,
    type: 'line',
    smooth: 0.3,
    symbol: 'none',
    lineStyle: { color: colors[i%colors.length], width: 2 },
    areaStyle: { color: new echarts.graphic.LinearGradient(0,0,0,1,[
      { offset:0, color: colors[i%colors.length]+'44' },
      { offset:1, color: 'rgba(0,0,0,0)' }
    ])},
    data: (seriesData.value[metric]||[]).map(d=>[new Date(d.time).getTime(), d.value])
  }))
})

const updateChart = () => {
  if (chart) chart.setOption(buildOption(), { notMerge: true })
}

const addSeries = async () => {
  if (!selectedExtra.value || activeSeries.value.includes(selectedExtra.value)) return
  activeSeries.value.push(selectedExtra.value)
  selectedExtra.value = ''
  const metric = activeSeries.value[activeSeries.value.length-1]
  const r = await axios.get(`/api/metrics/${props.deviceId}`, {
    params: { metric, hours: hours.value }
  })
  seriesData.value[metric] = r.data.reverse()
  updateChart()
}

const removeSeries = (i) => {
  const m = activeSeries.value.splice(i, 1)[0]
  delete seriesData.value[m]
  updateChart()
}

watch(activeSeries, updateChart, { deep: true })

onMounted(async () => {
  await fetchData()
  chart = echarts.init(chartEl.value, 'dark')
  chart.setOption(buildOption())
  window.addEventListener('resize', () => chart?.resize())
})

onUnmounted(() => {
  chart?.dispose()
  window.removeEventListener('resize', () => chart?.resize())
})
</script>

<style scoped>
.modal-overlay{position:fixed;inset:0;background:rgba(0,0,0,0.7);z-index:1000;display:flex;align-items:center;justify-content:center;backdrop-filter:blur(4px)}
.modal-box{background:#1e1e2e;border:1px solid #333;border-radius:14px;width:90vw;max-width:1200px;height:75vh;display:flex;flex-direction:column;overflow:hidden}
.modal-header{display:flex;align-items:center;justify-content:space-between;padding:14px 20px;border-bottom:1px solid #333}
.modal-title{font-size:16px;font-weight:600;color:#cdd6f4}
.modal-actions{display:flex;align-items:center;gap:10px}
.modal-range{background:#2a2a3e;border:1px solid #444;color:#cdd6f4;border-radius:6px;padding:5px 10px;font-size:13px}
.modal-close{background:none;border:none;color:#888;font-size:18px;cursor:pointer;padding:4px 8px;border-radius:4px}
.modal-close:hover{color:#f44336}
.modal-series-sel{display:flex;align-items:center;gap:8px;padding:10px 20px;border-bottom:1px solid #2a2a3e;flex-wrap:wrap}
.ms-label{font-size:12px;color:#888}
.btn-add-series{background:#4fc3f7;color:#000;border:none;border-radius:4px;padding:4px 10px;cursor:pointer;font-size:12px;font-weight:600}
.series-tag{background:#2a2a3e;border:1px solid #444;border-radius:12px;padding:2px 8px;font-size:11px;color:#cdd6f4;display:flex;align-items:center;gap:4px}
.series-tag button{background:none;border:none;color:#888;cursor:pointer;font-size:11px;padding:0}
.modal-chart{flex:1;padding:8px}
</style>

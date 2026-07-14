<template>
  <teleport to="body">
    <div class="modal-overlay" @click.self="$emit('close')">
      <div class="modal-box">
        <div class="modal-header">
          <div class="modal-title-group">
            <span class="modal-title">{{ device.name }}</span>
            <span class="mc-badge" :class="badgeClass">{{ badgeLabel }}</span>
          </div>
          <div class="modal-actions">
            <select v-model="range" @change="onRangeChange" class="modal-range">
              <option value="1">1 hour</option>
              <option value="6">6 hours</option>
              <option value="24">24 hours</option>
              <option value="168">7 days</option>
              <option value="720">30 days</option>
              <option value="custom">Custom range</option>
            </select>
            <button class="modal-close" @click="$emit('close')">✕</button>
          </div>
        </div>

        <div class="modal-subrow" v-if="range === 'custom'">
          <span class="ms-label">From</span>
          <input type="datetime-local" v-model="dateFrom" class="modal-date" />
          <span class="ms-label">To</span>
          <input type="datetime-local" v-model="dateTo" class="modal-date" />
          <button class="btn-add-series" @click="fetchData" :disabled="!dateFrom || !dateTo">Apply</button>
        </div>

        <div class="modal-subrow" v-if="devices?.length > 1">
          <span class="ms-label">Compare with:</span>
          <select v-model="selectedCompareId" class="modal-range">
            <option value="">— none —</option>
            <option v-for="d in compareOptions" :key="d.id" :value="d.id">{{ d.name }}</option>
          </select>
          <button class="btn-add-series" @click="addCompare" :disabled="!selectedCompareId">+ Add</button>
          <span v-if="activeCompare" class="series-tag">
            {{ activeCompare.name }} <button @click="removeCompare">✕</button>
          </span>
        </div>

        <div ref="chartEl" class="modal-chart"></div>
      </div>
    </div>
  </teleport>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'
import axios from 'axios'

const props = defineProps({
  device: { type: Object, required: true },
  monitorType: { type: String, required: true }, // 'ping' | 'http'
  devices: { type: Array, default: () => [] }     // sibling devices of the same monitor_type, for compare
})
const emit = defineEmits(['close'])

const metric = props.monitorType === 'ping' ? 'ping_rtt_avg' : 'http_response_ms'
const unit = 'ms'

const chartEl = ref(null)
const range = ref('24')
const dateFrom = ref('')
const dateTo = ref('')
const selectedCompareId = ref('')
const activeCompare = ref(null)
const seriesData = ref({}) // keyed by device id
let chart = null

const colors = ['#4fc3f7', '#f06292']

const reachableKey = props.monitorType + '_reachable'
const reachable = computed(() => props.device.metrics?.[reachableKey])
const badgeClass = computed(() => {
  if (reachable.value === undefined || reachable.value === null) return 'badge-unknown'
  return reachable.value === 1 ? 'badge-ok' : 'badge-fail'
})
const badgeLabel = computed(() => {
  if (reachable.value === undefined || reachable.value === null) return '● UNKNOWN'
  return reachable.value === 1 ? '● OK' : '● FAILED'
})

const compareOptions = computed(() =>
  (props.devices || []).filter(d => d.id !== props.device.id && d.id !== activeCompare.value?.id)
)

const formatVal = (v) => (v == null ? '—' : v.toFixed(1) + ' ' + unit)

const fetchSeries = async (deviceId) => {
  const params = range.value === 'custom'
    ? { metric, from: new Date(dateFrom.value).toISOString(), to: new Date(dateTo.value).toISOString() }
    : { metric, hours: range.value }
  try {
    const r = await axios.get(`/api/metrics/${deviceId}`, { params })
    return r.data.reverse()
  } catch {
    return []
  }
}

const fetchData = async () => {
  if (range.value === 'custom' && (!dateFrom.value || !dateTo.value)) return
  seriesData.value[props.device.id] = await fetchSeries(props.device.id)
  if (activeCompare.value) {
    seriesData.value[activeCompare.value.id] = await fetchSeries(activeCompare.value.id)
  }
  updateChart()
}

const onRangeChange = () => {
  if (range.value !== 'custom') fetchData()
}

const buildOption = () => {
  const series = [{ id: props.device.id, name: props.device.name }]
  if (activeCompare.value) series.push({ id: activeCompare.value.id, name: activeCompare.value.name })

  return {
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
        params.forEach(p => {
          s += `<div><span style="color:${p.color}">●</span> ${p.seriesName}: <b>${formatVal(p.value[1])}</b></div>`
        })
        return s
      }
    },
    legend: { top: 8, textStyle: { color: '#888', fontSize: 12 }, itemWidth: 14, itemHeight: 14 },
    toolbox: {
      right: 60, top: 4,
      feature: {
        dataZoom: { yAxisIndex: 'none', title: { zoom: 'Zoom', back: 'Back' } },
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
      axisLabel: { color: '#888', fontSize: 11, formatter: v => formatVal(v) },
      splitLine: { lineStyle: { color: '#2a2a3e' } }
    },
    series: series.map((s, i) => ({
      name: s.name,
      type: 'line',
      smooth: 0.3,
      symbol: 'none',
      lineStyle: { color: colors[i % colors.length], width: 2 },
      areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
        { offset: 0, color: colors[i % colors.length] + '44' },
        { offset: 1, color: 'rgba(0,0,0,0)' }
      ])},
      data: (seriesData.value[s.id] || []).map(d => [new Date(d.time).getTime(), d.value])
    }))
  }
}

const updateChart = () => {
  if (chart) chart.setOption(buildOption(), { notMerge: true })
}

const addCompare = async () => {
  const d = (props.devices || []).find(x => x.id === Number(selectedCompareId.value))
  if (!d) return
  activeCompare.value = d
  selectedCompareId.value = ''
  seriesData.value[d.id] = await fetchSeries(d.id)
  updateChart()
}

const removeCompare = () => {
  if (!activeCompare.value) return
  delete seriesData.value[activeCompare.value.id]
  activeCompare.value = null
  updateChart()
}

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
.modal-title-group{display:flex;align-items:center;gap:10px}
.modal-title{font-size:16px;font-weight:600;color:#cdd6f4}
.mc-badge{font-size:11px;font-weight:700;padding:3px 10px;border-radius:20px;letter-spacing:0.5px}
.badge-ok{background:#1b5e20;color:#69f0ae}
.badge-fail{background:#b71c1c;color:#ff8a80}
.badge-unknown{background:#1a1a1a;color:#666}
.modal-actions{display:flex;align-items:center;gap:10px}
.modal-range{background:#2a2a3e;border:1px solid #444;color:#cdd6f4;border-radius:6px;padding:5px 10px;font-size:13px}
.modal-date{background:#2a2a3e;border:1px solid #444;color:#cdd6f4;border-radius:6px;padding:5px 8px;font-size:12px}
.modal-close{background:none;border:none;color:#888;font-size:18px;cursor:pointer;padding:4px 8px;border-radius:4px}
.modal-close:hover{color:#f44336}
.modal-subrow{display:flex;align-items:center;gap:8px;padding:10px 20px;border-bottom:1px solid #2a2a3e;flex-wrap:wrap}
.ms-label{font-size:12px;color:#888}
.btn-add-series{background:#4fc3f7;color:#000;border:none;border-radius:4px;padding:4px 10px;cursor:pointer;font-size:12px;font-weight:600}
.btn-add-series:disabled{opacity:0.4;cursor:not-allowed}
.series-tag{background:#2a2a3e;border:1px solid #444;border-radius:12px;padding:2px 8px;font-size:11px;color:#cdd6f4;display:flex;align-items:center;gap:4px}
.series-tag button{background:none;border:none;color:#888;cursor:pointer;font-size:11px;padding:0}
.modal-chart{flex:1;padding:8px}
</style>

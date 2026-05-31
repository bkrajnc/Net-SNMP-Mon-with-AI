<template>
  <div class="chart-widget-wrap" @click="$emit('expand')">
    <div class="cw-title">
      <span class="cw-title-text">{{ title }}</span>
      <div class="cw-title-right">
        <span
          v-if="hasThreshold"
          class="cw-bell"
          :class="bellClass"
          :title="bellTitle"
          @click.stop
        >🔔</span>
        <span class="cw-expand-hint">🔍</span>
      </div>
    </div>
    <div ref="chartEl" class="cw-chart"></div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  title: String,
  series: Array,
  height: { type: Number, default: 200 },
  darkMode: { type: Boolean, default: true },
  thresholdHi: { type: Number, default: null },
  thresholdLo: { type: Number, default: null }
})

const emit = defineEmits(['expand'])
const chartEl = ref(null)
let chart = null

const hasThreshold = computed(() =>
  props.thresholdHi != null || props.thresholdLo != null
)

const lastValue = computed(() => {
  const data = props.series?.[0]?.data
  if (!data?.length) return null
  return data[data.length - 1]?.value ?? null
})

const isAlarming = computed(() => {
  const v = lastValue.value
  if (v == null) return false
  if (props.thresholdHi != null && v > props.thresholdHi) return true
  if (props.thresholdLo != null && v < props.thresholdLo) return true
  return false
})

const bellClass = computed(() => isAlarming.value ? 'bell-alarm' : 'bell-set')

const bellTitle = computed(() => {
  const parts = []
  if (props.thresholdHi != null) parts.push('▲ Zgornji prag: ' + props.thresholdHi)
  if (props.thresholdLo != null) parts.push('▼ Spodnji prag: ' + props.thresholdLo)
  if (isAlarming.value) parts.push('⚠️ ALARM!')
  return parts.join(' | ')
})

const buildOption = () => {
  const colors = ['#4fc3f7','#81c784','#ffb74d','#f06292','#ce93d8','#80cbc4']
  return {
    backgroundColor: 'transparent',
    animation: false,
    grid: { top: 8, right: 16, bottom: 40, left: 56 },
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1e1e2e',
      borderColor: '#333',
      textStyle: { color: '#cdd6f4', fontSize: 12 },
      formatter: (params) => {
        const t = new Date(params[0].value[0]).toLocaleString('sl-SI')
        let s = '<div style="margin-bottom:4px;color:#888">' + t + '</div>'
        params.forEach((p, i) => {
          const unit = props.series[i]?.unit || ''
          s += '<div><span style="color:' + p.color + '">●</span> ' + p.seriesName + ': <b>' + formatVal(p.value[1], unit) + '</b></div>'
        })
        return s
      }
    },
    legend: props.series?.length > 1 ? {
      top: 0, textStyle: { color: '#888', fontSize: 11 },
      itemWidth: 12, itemHeight: 12
    } : { show: false },
    dataZoom: [
      { type: 'inside', xAxisIndex: 0, filterMode: 'filter' },
      { type: 'slider', xAxisIndex: 0, height: 18, bottom: 4,
        borderColor: '#333', fillerColor: 'rgba(79,195,247,0.1)',
        handleStyle: { color: '#4fc3f7' },
        textStyle: { color: '#666', fontSize: 10 } }
    ],
    xAxis: {
      type: 'time',
      axisLine: { lineStyle: { color: '#333' } },
      axisLabel: { color: '#666', fontSize: 10 },
      splitLine: { lineStyle: { color: '#222' } }
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLine: { show: false },
      axisLabel: { color: '#666', fontSize: 10,
        formatter: (v) => formatVal(v, props.series?.[0]?.unit||'') },
      splitLine: { lineStyle: { color: '#222' } }
    },
    series: [
      ...(props.series || []).map((s, i) => ({
        name: s.name,
        type: 'line',
        smooth: 0.3,
        symbol: 'none',
        lineStyle: { color: colors[i % colors.length], width: 2 },
        areaStyle: { color: new echarts.graphic.LinearGradient(0,0,0,1, [
          { offset: 0, color: colors[i%colors.length].replace(')', ',0.3)').replace('rgb','rgba') },
          { offset: 1, color: 'rgba(0,0,0,0)' }
        ])},
        data: (s.data || []).map(d => [new Date(d.time).getTime(), d.value]),
        emphasis: { disabled: true },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { type: 'dashed', width: 1.5 },
          data: [
            ...(props.thresholdHi != null ? [{
              yAxis: props.thresholdHi,
              lineStyle: { color: '#f44336' },
              label: { formatter: '▲ ' + props.thresholdHi, color: '#f44336', fontSize: 10 }
            }] : []),
            ...(props.thresholdLo != null ? [{
              yAxis: props.thresholdLo,
              lineStyle: { color: '#2196f3' },
              label: { formatter: '▼ ' + props.thresholdLo, color: '#2196f3', fontSize: 10 }
            }] : [])
          ]
        }
      }))
    ]
  }
}

const formatVal = (v, unit) => {
  if (v == null) return '—'
  const u = (unit||'').toLowerCase()
  if (u==='°c'||u==='celsius') return v.toFixed(1)+' °C'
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

const initChart = async () => {
  await nextTick()
  if (!chartEl.value) return
  if (chart) chart.dispose()
  chart = echarts.init(chartEl.value, 'dark')
  chart.setOption(buildOption())
}

watch(() => props.series, () => {
  if (chart) chart.setOption(buildOption(), { notMerge: true })
}, { deep: true })

watch(() => [props.thresholdHi, props.thresholdLo], () => {
  if (chart) chart.setOption(buildOption(), { notMerge: true })
})

watch(() => props.height, async () => {
  await nextTick()
  chart?.resize()
})

onMounted(initChart)
onUnmounted(() => chart?.dispose())

defineExpose({ resize: () => chart?.resize(), getChart: () => chart })
</script>

<style scoped>
.chart-widget-wrap{height:100%;display:flex;flex-direction:column;cursor:pointer;position:relative}
.chart-widget-wrap:hover .cw-expand-hint{opacity:1}
.cw-title{font-size:12px;color:var(--text-dim);margin-bottom:4px;display:flex;justify-content:space-between;align-items:center;gap:4px;min-height:20px}
.cw-title-text{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}
.cw-title-right{display:flex;align-items:center;gap:4px;flex-shrink:0}
.cw-expand-hint{opacity:0;transition:opacity .2s;font-size:14px}
.cw-bell{font-size:13px;line-height:1;border-radius:5px;padding:1px 4px;transition:all 0.2s;cursor:default}
.cw-bell.bell-set{opacity:0.55;background:rgba(240,165,0,0.1);border:1px solid rgba(240,165,0,0.25)}
.cw-bell.bell-alarm{opacity:1;background:rgba(244,67,54,0.18);border:1px solid rgba(244,67,54,0.5);animation:bell-pulse 1.2s ease-in-out infinite}
@keyframes bell-pulse{0%,100%{box-shadow:0 0 0 0 rgba(244,67,54,0.4)}50%{box-shadow:0 0 0 4px rgba(244,67,54,0)}}
.cw-chart{flex:1;min-height:60px}
</style>

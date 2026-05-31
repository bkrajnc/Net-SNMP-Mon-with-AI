<template>
  <Teleport to="body">
    <div v-if="visible" class="ctx-overlay" @click="close" @contextmenu.prevent="close"></div>
    <div v-if="visible" class="ctx-menu" :style="{ top: y + 'px', left: x + 'px' }">
      <div class="ctx-header">{{ title }}</div>
      <div class="ctx-item" @click="addToHome">🏠 Add to Home Dashboard</div>
      <div class="ctx-divider"></div>
      <div class="ctx-item ctx-cancel" @click="close">✕ Close</div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  title:  { type: String, default: 'Widget' },
  widget: { type: Object, default: null }
})
const emit = defineEmits(['close', 'added'])
const visible = ref(false)
const x = ref(0)
const y = ref(0)

const QUEUE_KEY = 'hdash_queue'

const open = (event) => {
  x.value = Math.min(event.clientX, window.innerWidth - 220)
  y.value = Math.min(event.clientY, window.innerHeight - 120)
  visible.value = true
}

const close = () => { visible.value = false; emit('close') }

const addToHome = () => {
  console.log('addToHome widget:', JSON.stringify(props.widget))
  if (!props.widget) { alert('ERROR: widget je null!'); return }
  // Direktno v localStorage - deluje tudi če Dashboard ni mountan
  const current = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]')
  const exists = current.some(w =>
    w.device_id === props.widget.device_id &&
    w.metric_name === props.widget.metric_name &&
    w.widget_type === props.widget.widget_type
  )
  if (!exists) {
    current.push({ ...props.widget, qid: 'q_' + Date.now() })
    localStorage.setItem(QUEUE_KEY, JSON.stringify(current))
  }
  // Tudi CustomEvent če je Dashboard aktiven
  window.dispatchEvent(new CustomEvent('home-dashboard-add', { detail: props.widget }))
  emit('added', props.widget)
  alert('✅ Dodano v čakalno vrsto!\nPojdi na Home → Uredi dashboard.')
  close()
}

defineExpose({ open, close })
</script>

<style scoped>
.ctx-overlay{position:fixed;inset:0;z-index:9998}
.ctx-menu{position:fixed;z-index:9999;background:#1a1d27;border:1px solid #2a2d3a;border-radius:9px;padding:4px;min-width:210px;box-shadow:0 8px 32px rgba(0,0,0,.6);animation:ctx-in .12s ease}
@keyframes ctx-in{from{opacity:0;transform:scale(.95)}to{opacity:1;transform:scale(1)}}
.ctx-header{padding:8px 12px 6px;font-size:11px;font-weight:700;color:#6a8090;text-transform:uppercase;letter-spacing:.5px;border-bottom:1px solid #2a2d3a;margin-bottom:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ctx-item{padding:8px 14px;font-size:13px;color:#c8d8e8;cursor:pointer;border-radius:6px;transition:background .12s}
.ctx-item:hover{background:rgba(79,195,247,.12);color:#4fc3f7}
.ctx-divider{height:1px;background:#2a2d3a;margin:4px 8px}
.ctx-cancel{color:#6a8090}
.ctx-cancel:hover{background:rgba(244,67,54,.1);color:#f44336}
</style>

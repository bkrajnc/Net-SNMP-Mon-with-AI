<template>
  <div class="fp-wrap" :class="'fp-'+deviceTypeNorm">

    <!-- SWITCH / ROUTER / FIREWALL — horizontal rack -->
    <template v-if="isRackDevice">
      <div class="fp-rack" :class="'fp-vendor-'+vendor.toLowerCase()">
        <div class="fp-ear left">
          <div class="fp-hole"></div><div class="fp-hole"></div>
        </div>
        <div class="fp-chassis">
          <div class="fp-topbar">
            <span class="fp-vlogo">{{ vendorShort }}</span>
            <span class="fp-model">{{ model }}</span>
            <div class="fp-sysleds">
              <span class="fp-sled">
                <span class="led green"></span><span class="fp-ledlbl">PWR</span>
              </span>
              <span class="fp-sled">
                <span class="led" :class="sysLed"></span><span class="fp-ledlbl">SYS</span>
              </span>
            </div>
          </div>
          <div class="fp-ports-area">
            <div class="fp-rj45-group">
              <!-- Top row — odd ports -->
              <div class="fp-row">
                <div v-for="port in topRow" :key="port.idx"
                     class="fp-port"
                     :class="portCls(port)"
                     :title="portTitle(port)"
                     @click="$emit('port-click', port)">
                  <div class="fp-rj45">
                    <div class="fp-rj45-inner">
                      <span v-for="i in 8" :key="i" class="fp-pin"></span>
                    </div>
                  </div>
                  <div class="fp-pledrow">
                    <span class="led xs" :class="linkLed(port)"></span>
                    <span class="led xs" :class="actLed(port)"></span>
                  </div>
                  <div class="fp-pnum">{{ shortNum(port) }}</div>
                </div>
              </div>
              <!-- Bottom row — even ports -->
              <div class="fp-row">
                <div v-for="port in bottomRow" :key="port.idx"
                     class="fp-port"
                     :class="portCls(port)"
                     :title="portTitle(port)"
                     @click="$emit('port-click', port)">
                  <div class="fp-rj45">
                    <div class="fp-rj45-inner">
                      <span v-for="i in 8" :key="i" class="fp-pin"></span>
                    </div>
                  </div>
                  <div class="fp-pledrow">
                    <span class="led xs" :class="linkLed(port)"></span>
                    <span class="led xs" :class="actLed(port)"></span>
                  </div>
                  <div class="fp-pnum">{{ shortNum(port) }}</div>
                </div>
              </div>
            </div>
            <!-- SFP -->
            <div class="fp-sfp-group" v-if="sfpPorts.length">
              <div v-for="port in sfpPorts" :key="port.idx"
                   class="fp-sfp"
                   :class="portCls(port)"
                   :title="portTitle(port)"
                   @click="$emit('port-click', port)">
                <div class="fp-sfp-slot"></div>
                <span class="led xs" :class="linkLed(port)"></span>
              </div>
            </div>
            <!-- Console -->
            <div class="fp-con">
              <div class="fp-con-port"></div>
              <div class="fp-pnum">CON</div>
            </div>
          </div>
        </div>
        <div class="fp-ear right">
          <div class="fp-hole"></div><div class="fp-hole"></div>
        </div>
      </div>
    </template>

    <!-- ACCESS POINT — okrogel prikaz -->
    <template v-else-if="isAP">
      <div class="fp-ap" :class="'fp-vendor-'+vendor.toLowerCase()">
        <div class="fp-ap-body">
          <div class="fp-ap-ring outer"></div>
          <div class="fp-ap-ring middle"></div>
          <div class="fp-ap-ring inner"></div>
          <div class="fp-ap-center">
            <span class="led" :class="sysLed"></span>
          </div>
        </div>
        <div class="fp-ap-info">
          <div class="fp-ap-name">{{ vendorShort }}</div>
          <div class="fp-ap-model">{{ model }}</div>
          <div class="fp-ap-ports">
            <div v-for="port in physPorts" :key="port.idx"
                 class="fp-ap-port"
                 :class="portCls(port)"
                 :title="portTitle(port)"
                 @click="$emit('port-click', port)">
              <div class="fp-rj45 small">
                <div class="fp-rj45-inner">
                  <span v-for="i in 8" :key="i" class="fp-pin"></span>
                </div>
              </div>
              <span class="led xs" :class="linkLed(port)"></span>
              <div class="fp-pnum">{{ port.if_name||port.if_descr }}</div>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- SERVER / OTHER -->
    <template v-else>
      <div class="fp-rack fp-server" :class="'fp-vendor-'+vendor.toLowerCase()">
        <div class="fp-ear left"><div class="fp-hole"></div><div class="fp-hole"></div></div>
        <div class="fp-chassis">
          <div class="fp-topbar">
            <span class="fp-vlogo">{{ vendorShort }}</span>
            <span class="fp-model">{{ model }}</span>
            <div class="fp-sysleds">
              <span class="fp-sled"><span class="led green"></span><span class="fp-ledlbl">PWR</span></span>
              <span class="fp-sled"><span class="led" :class="sysLed"></span><span class="fp-ledlbl">SYS</span></span>
            </div>
          </div>
          <div class="fp-ports-area">
            <div class="fp-rj45-group">
              <div class="fp-row">
                <div v-for="port in physPorts.slice(0,12)" :key="port.idx"
                     class="fp-port" :class="portCls(port)"
                     :title="portTitle(port)" @click="$emit('port-click', port)">
                  <div class="fp-rj45"><div class="fp-rj45-inner">
                    <span v-for="i in 8" :key="i" class="fp-pin"></span>
                  </div></div>
                  <div class="fp-pledrow">
                    <span class="led xs" :class="linkLed(port)"></span>
                  </div>
                  <div class="fp-pnum">{{ port.if_name||port.idx }}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
        <div class="fp-ear right"><div class="fp-hole"></div><div class="fp-hole"></div></div>
      </div>
    </template>

    <!-- Tooltip -->
    <Teleport to="body">
      <div v-if="hovered" class="fp-tooltip" :style="ttPos">
        <div class="ftt-name">{{ hovered.friendly_name||hovered.if_descr||'Port '+hovered.idx }}</div>
        <div :class="hovered.status===1?'ftt-up':'ftt-dn'">{{ hovered.status===1?'▲ UP':'▼ DOWN' }}</div>
        <div class="ftt-bps">↓ {{ fmt(hovered.in_bps) }} &nbsp; ↑ {{ fmt(hovered.out_bps) }}</div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'

const props = defineProps({
  vendor:     { type: String, default: 'generic' },
  model:      { type: String, default: '' },
  deviceType: { type: String, default: 'switch' },
  interfaces: { type: Array,  default: () => [] },
})
defineEmits(['port-click'])

const hovered = ref(null)
const ttPos   = ref({ top:'0px', left:'0px' })

const onMove = (e) => { ttPos.value = { top:(e.clientY+14)+'px', left:(e.clientX+14)+'px' } }
onMounted(() => window.addEventListener('mousemove', onMove))
onUnmounted(()=> window.removeEventListener('mousemove', onMove))

// Vendor short
const vendorShort = computed(()=>({
  cisco:'CISCO', extreme:'EXTREME', mikrotik:'MikroTik',
  ubiquiti:'UBIQUITI', hp:'HP', juniper:'JUNIPER'
}[props.vendor.toLowerCase()] || props.vendor.toUpperCase()))

// Device type normalization
const deviceTypeNorm = computed(()=>props.deviceType?.toLowerCase()||'switch')
const isRackDevice = computed(()=> ['switch','router','firewall','gateway'].some(t=>deviceTypeNorm.value.includes(t)))
const isAP = computed(()=> ['ap','access point','wireless'].some(t=>deviceTypeNorm.value.includes(t)))

// Filter samo fizične vmesnike
const SKIP = [/^lo$/i,/^loop/i,/^imq/i,/^npi/i,/^teql/i,/\.\d+$/,/^vlan/i,/^br\d/i,/^docker/i,/^sit/i]
const isPhys = (i) => !SKIP.some(p=>p.test(i.if_descr||'')||p.test(i.if_name||''))
const isSfp  = (i) => /sfp|fiber|xe-/i.test(i.if_descr||'')

const physPorts = computed(()=>
  props.interfaces.filter(i=>isPhys(i)).sort((a,b)=>parseInt(a.idx)-parseInt(b.idx))
)
const rj45Ports = computed(()=>physPorts.value.filter(i=>!isSfp(i)))
const sfpPorts  = computed(()=>physPorts.value.filter(i=>isSfp(i)))

// Dve vrsti — izmenično (1,3,5... / 2,4,6...)
const topRow    = computed(()=>rj45Ports.value.filter((_,i)=>i%2===0))
const bottomRow = computed(()=>rj45Ports.value.filter((_,i)=>i%2===1))

// SYS LED
const sysLed = computed(()=>{
  const up = props.interfaces.filter(i=>i.status===1).length
  return up===0?'red':'vendor-led'
})

// Port helpers
const shortNum = (port) => {
  const n = port.friendly_name||port.if_name||port.if_descr||''
  const m = n.match(/(\d+)$/)
  return m?m[1]:port.idx
}
const portCls = (port) => ({
  'p-up':     port.status===1,
  'p-down':   port.status!==1,
  'p-active': port.status===1&&(port.in_bps>1000||port.out_bps>1000),
})
const linkLed = (port) => port.status===1?'green':'off'
const actLed  = (port) => {
  if(port.status!==1) return 'off'
  if(port.in_bps>100000||port.out_bps>100000) return 'green blink'
  if(port.in_bps>0||port.out_bps>0) return 'amber'
  return 'off'
}
const portTitle = (port) => {
  const n = port.friendly_name||port.if_descr||'Port '+port.idx
  return `${n} | ${port.status===1?'UP':'DOWN'} | ↓${fmt(port.in_bps)} ↑${fmt(port.out_bps)}`
}
const fmt = (v)=>{
  if(!v||v<1) return '0'
  if(v>=1e9) return (v/1e9).toFixed(1)+'G'
  if(v>=1e6) return (v/1e6).toFixed(1)+'M'
  if(v>=1e3) return (v/1e3).toFixed(0)+'K'
  return v.toFixed(0)
}
</script>

<style scoped>
/* ── Vendor colors ── */
.fp-vendor-cisco    { --vc:#1a9fd4; }
.fp-vendor-extreme  { --vc:#aa55ff; }
.fp-vendor-mikrotik { --vc:#e05555; }
.fp-vendor-ubiquiti { --vc:#ff7722; }
.fp-vendor-hp       { --vc:#55aaff; }
.fp-vendor-juniper  { --vc:#4caf50; }
.fp-vendor-generic  { --vc:#4fc3f7; }

/* ── LED dots ── */
.led { display:inline-block; width:7px; height:7px; border-radius:50%; background:#1a1a2a; flex-shrink:0; }
.led.xs { width:4px; height:4px; }
.led.green  { background:#00e676; box-shadow:0 0 4px #00e676; }
.led.amber  { background:#ffab00; box-shadow:0 0 4px #ffab00; }
.led.red    { background:#f44336; box-shadow:0 0 4px #f44336; }
.led.vendor-led { background:var(--vc,#4fc3f7); box-shadow:0 0 4px var(--vc,#4fc3f7); }
.led.off    { background:#1a1a2a; }
.led.blink  { animation:blink 0.5s ease-in-out infinite alternate; }
@keyframes blink { from{opacity:1} to{opacity:0.2} }

/* ═══════════════════════════════════════
   RACK DEVICE (switch/router/firewall)
═══════════════════════════════════════ */
.fp-rack {
  display:flex; align-items:stretch;
  height:90px; width:100%;
  font-family:'Courier New',monospace;
}

/* Rack ears */
.fp-ear {
  width:20px; flex-shrink:0;
  background:#1a1d27;
  border:1px solid #333;
  display:flex; flex-direction:column;
  justify-content:space-evenly; align-items:center;
}
.fp-ear.left  { border-radius:4px 0 0 4px; }
.fp-ear.right { border-radius:0 4px 4px 0; }
.fp-hole { width:9px; height:9px; border-radius:50%;
           background:#0a0d14; border:1px solid #555;
           box-shadow:inset 0 1px 2px rgba(0,0,0,0.8); }

/* Chassis */
.fp-chassis {
  flex:1;
  background:linear-gradient(180deg,#1e2235 0%,#151828 55%,#1e2235 100%);
  border:1px solid var(--vc,#333);
  border-left:none; border-right:none;
  display:flex; flex-direction:column;
  overflow:hidden;
}

/* Top label bar */
.fp-topbar {
  display:flex; align-items:center; gap:10px;
  padding:3px 10px; height:20px;
  background:rgba(0,0,0,0.5);
  border-bottom:1px solid rgba(255,255,255,0.05);
  flex-shrink:0;
}
.fp-vlogo { font-size:8px; font-weight:700; color:var(--vc,#4fc3f7); letter-spacing:1.5px; }
.fp-model { font-size:7px; color:#555; }
.fp-sysleds { display:flex; gap:8px; margin-left:auto; }
.fp-sled { display:flex; align-items:center; gap:3px; }
.fp-ledlbl { font-size:6px; color:#444; letter-spacing:0.5px; }

/* Ports area */
.fp-ports-area {
  display:flex; align-items:center;
  padding:4px 8px; gap:6px; flex:1;
}
.fp-rj45-group { display:flex; flex-direction:column; gap:3px; flex:1; }
.fp-row { display:flex; gap:3px; }

/* Individual port */
.fp-port {
  display:flex; flex-direction:column; align-items:center; gap:1px;
  cursor:pointer; transition:transform 0.15s;
  position:relative;
}
.fp-port:hover { transform:scale(1.2); z-index:20; }

/* RJ45 connector */
.fp-rj45 {
  width:20px; height:15px;
  background:#0a0d14;
  border:1px solid #2a2d3a;
  border-radius:2px;
  display:flex; align-items:center; justify-content:center;
  transition:border-color 0.2s, box-shadow 0.2s;
}
.fp-rj45.small { width:18px; height:13px; }
.fp-rj45-inner {
  width:16px; height:11px;
  background:#0f1117;
  border-radius:1px;
  display:flex; align-items:flex-end; justify-content:center;
  padding-bottom:1px;
}
.fp-pin { display:inline-block; width:1px; height:5px; background:#c8a84b; opacity:0.8; }

/* Port state styles */
.p-up .fp-rj45    { border-color:#1a3a1a; }
.p-active .fp-rj45 { border-color:#2a5a2a; box-shadow:0 0 5px rgba(0,200,80,0.25); }
.p-down .fp-rj45  { border-color:#1a1a1a; opacity:0.45; }

.fp-pledrow { display:flex; gap:2px; }
.fp-pnum { font-size:5px; color:#444; line-height:1; }

/* SFP ports */
.fp-sfp-group { display:flex; gap:3px; border-left:1px solid #252838; padding-left:6px; flex-direction:column; }
.fp-sfp {
  width:18px; height:26px;
  background:#0a0d14; border:1px solid #2a2d3a;
  border-radius:2px 2px 0 0;
  display:flex; flex-direction:column; align-items:center;
  justify-content:space-between; padding:2px;
  cursor:pointer; transition:transform 0.15s;
}
.fp-sfp:hover { transform:scale(1.15); }
.fp-sfp-slot { width:12px; height:8px; background:#050710; border:1px solid #222; border-radius:1px; }
.p-up.fp-sfp    { border-color:#1a3a1a; }
.p-down.fp-sfp  { opacity:0.4; }

/* Console */
.fp-con { display:flex; flex-direction:column; align-items:center; gap:2px;
          border-left:1px solid #252838; padding-left:6px; }
.fp-con-port { width:14px; height:9px; background:#0a0d14; border:1px solid #555; border-radius:1px; }

/* ═══════════════════════════════════════
   ACCESS POINT — circular design
═══════════════════════════════════════ */
.fp-ap {
  display:flex; align-items:center; gap:24px;
  padding:8px 16px; height:90px;
  background:linear-gradient(135deg, #1e2235, #151828);
  border:1px solid var(--vc,#4fc3f7);
  border-radius:8px;
}
.fp-ap-body {
  position:relative; flex-shrink:0;
  width:72px; height:72px;
  display:flex; align-items:center; justify-content:center;
}
.fp-ap-ring {
  position:absolute; border-radius:50%;
  border:2px solid var(--vc,#4fc3f7);
}
.fp-ap-ring.outer  { width:70px; height:70px; opacity:0.3; }
.fp-ap-ring.middle { width:52px; height:52px; opacity:0.5; }
.fp-ap-ring.inner  { width:36px; height:36px; opacity:0.8;
                      background:rgba(255,255,255,0.05); }
.fp-ap-center {
  z-index:2; width:20px; height:20px; border-radius:50%;
  background:var(--vc,#4fc3f7);
  display:flex; align-items:center; justify-content:center;
  box-shadow:0 0 10px var(--vc,#4fc3f7);
}
.fp-ap-center .led { width:8px; height:8px; background:white; box-shadow:none; }
.fp-ap-info { display:flex; flex-direction:column; gap:6px; }
.fp-ap-name  { font-size:12px; font-weight:700; color:var(--vc,#4fc3f7); letter-spacing:1px; }
.fp-ap-model { font-size:10px; color:#555; }
.fp-ap-ports { display:flex; gap:8px; }
.fp-ap-port  { display:flex; flex-direction:column; align-items:center; gap:2px;
               cursor:pointer; }
.fp-ap-port:hover { transform:scale(1.1); }

/* ── Tooltip ── */
.fp-tooltip {
  position:fixed; z-index:9999; pointer-events:none;
  background:#1a1d27; border:1px solid var(--vc,#4fc3f7);
  border-radius:8px; padding:10px 14px; min-width:130px;
  box-shadow:0 4px 20px rgba(0,0,0,0.5); font-size:12px;
}
.ftt-name { font-weight:700; color:#e0e0e0; margin-bottom:4px; }
.ftt-up   { color:#4caf50; margin-bottom:4px; }
.ftt-dn   { color:#f44336; margin-bottom:4px; }
.ftt-bps  { color:#4fc3f7; font-family:monospace; font-size:11px; }
</style>

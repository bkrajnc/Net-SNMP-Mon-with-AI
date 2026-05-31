<template>
  <div>
    <div class="card">
      <div class="devices-header">
        <h2>Devices ({{ filteredDevices.length }}<span v-if="filteredDevices.length !== devices.length"> / {{ devices.length }}</span>)</h2>
        <button v-if="isAdmin" class="btn-add" @click="openAdd">+ Add device</button>
      </div>

      <!-- FILTER BAR -->
      <div class="filter-bar">
        <div class="filter-search">
          <span class="filter-icon">🔍</span>
          <input v-model="search" placeholder="Search (IP, name, type, vendor, location...)" class="filter-inp" />
          <button v-if="search" class="filter-clear" @click="search=''" title="Počisti">✕</button>
        </div>
        <select v-model="filterMonitor" class="filter-sel" title="Monitor type">
          <option value="">All types</option>
          <option value="snmp">📡 SNMP</option>
          <option value="ping">🏓 Ping</option>
          <option value="http">🌐 HTTP</option>
        </select>
        <select v-model="filterSnmpVer" class="filter-sel" title="SNMP version">
          <option value="">All versions</option>
          <option value="1">SNMPv1</option>
          <option value="2c">SNMPv2c</option>
          <option value="3">SNMPv3</option>
        </select>
        <select v-model="filterStatus" class="filter-sel" title="Status">
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
          <option value="online">● Online</option>
          <option value="offline">○ Offline</option>
        </select>
        <select v-model="filterVendor" class="filter-sel" title="Vendor">
          <option value="">All vendors</option>
          <option v-for="v in availableVendors" :key="v" :value="v">{{ v }}</option>
        </select>
        <select v-model="filterDiscovery" class="filter-sel" title="Discovery status">
          <option value="">All discovery</option>
          <option value="profile_found">✓ Profile found</option>
          <option value="wizard_needed">⚠ Wizard needed</option>
          <option value="pending">— Pending</option>
          <option value="unreachable">✗ Unreachable</option>
        </select>
        <button v-if="hasActiveFilters" class="btn-reset-filters" @click="resetFilters">
          ✕ Clear filters
        </button>
      </div>

      <!-- AKTIVNI FILTRI BADGES -->
      <div v-if="hasActiveFilters" class="active-filters">
        <span class="af-label">Active filters:</span>
        <span v-if="search" class="af-badge" @click="search=''">🔍 "{{ search }}" ✕</span>
        <span v-if="filterMonitor" class="af-badge" @click="filterMonitor=''">Tip: {{ filterMonitor }} ✕</span>
        <span v-if="filterSnmpVer" class="af-badge" @click="filterSnmpVer=''">SNMP: v{{ filterSnmpVer }} ✕</span>
        <span v-if="filterStatus" class="af-badge" @click="filterStatus=''">Status: {{ filterStatus }} ✕</span>
        <span v-if="filterVendor" class="af-badge" @click="filterVendor=''">Vendor: {{ filterVendor }} ✕</span>
        <span v-if="filterDiscovery" class="af-badge" @click="filterDiscovery=''">Discovery: {{ filterDiscovery }} ✕</span>
      </div>

      <table>
        <thead>
          <tr>
            <th class="th-sort" @click="setSort('ip_address')">IP Address <span class="sort-icon">{{ sortIcon('ip_address') }}</span></th>
            <th class="th-sort" @click="setSort('name')">Name <span class="sort-icon">{{ sortIcon('name') }}</span></th>
            <th class="th-sort" @click="setSort('device_type')">Type <span class="sort-icon">{{ sortIcon('device_type') }}</span></th>
            <th class="th-sort" @click="setSort('vendor')">Vendor / Profile <span class="sort-icon">{{ sortIcon('vendor') }}</span></th>
            <th>OID</th>
            <th class="th-sort" @click="setSort('credential_name')">Credential <span class="sort-icon">{{ sortIcon('credential_name') }}</span></th>
            <th class="th-sort" @click="setSort('discovery_status')">Discovery <span class="sort-icon">{{ sortIcon('discovery_status') }}</span></th>
            <th class="th-sort" @click="setSort('enabled')">Status <span class="sort-icon">{{ sortIcon('enabled') }}</span></th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="filteredDevices.length === 0">
            <td colspan="9" class="empty-row">
              <span v-if="hasActiveFilters">No devices match the filters — <a href="#" @click.prevent="resetFilters" style="color:var(--accent)">clear filters</a></span>
              <span v-else>No devices</span>
            </td>
          </tr>
          <tr v-for="d in filteredDevices" :key="d.id">
            <td><code>{{ d.ip_address?.replace('/32','') }}</code></td>
            <td>{{ d.name }}</td>
            <td>{{ d.device_type || '—' }}</td>
            <td>
              <span v-if="d.vendor" :class="'vendor vendor-'+d.vendor.toLowerCase()">{{ d.vendor }}</span>
              <span v-if="d.vendor_profile" class="profile-badge">{{ d.vendor_profile }}</span>
              <span v-if="!d.vendor && !d.vendor_profile" class="dim">—</span>
            </td>
            <td>
              <span v-if="d.sys_object_id" class="oid-val" :title="d.sys_object_id">{{ d.sys_object_id }}</span>
              <span v-else class="dim">—</span>
            </td>
            <td>
              <template v-if="d.monitor_type === 'snmp'">
                <span v-if="d.credential_name" class="cred-badge">{{ d.credential_name }}</span>
                <span v-else class="dim">{{ d.snmp_version }}</span>
              </template>
              <span v-else class="dim">—</span>
            </td>
            <td>
              <template v-if="d.monitor_type === 'snmp'">
                <span :class="'disc-badge disc-'+d.discovery_status">{{ discLabel(d.discovery_status) }}</span>
                <div v-if="d.last_discovered" class="disc-time">{{ fmtDate(d.last_discovered) }}</div>
              </template>
              <span v-else class="dim">—</span>
            </td>
            <td>
              <span :class="d.enabled ? 'badge-up' : 'badge-down'">{{ d.enabled ? 'Active' : 'Inactive' }}</span>
              <span v-if="d.reachable" class="badge-reach">● online</span>
              <div style="margin-top:4px">
                <span class="monitor-type-badge" :class="'mt-'+d.monitor_type">
                  {{ {snmp:'📡 SNMP', ping:'🏓 Ping', http:'🌐 HTTP'}[d.monitor_type] || d.monitor_type }}
                </span>
              </div>
            </td>
            <td class="actions">
              <button class="btn-dash" @click="$router.push('/devices/'+d.id+'/dashboard')" title="Dashboard">📊</button>
              <template v-if="isAdmin">
                <button v-if="d.monitor_type==='snmp' && d.discovery_status==='wizard_needed'"
                  class="btn-wizard" @click="wizardDeviceId=d.id" title="Wizard — device not recognized">🧙 Configure</button>
                <button class="btn-edit" @click="openEdit(d)" title="Edit">✏️</button>
                <button v-if="!['ping','http'].includes(d.monitor_type)"
                  class="btn-disc" @click="runDiscover(d)" :disabled="discovering===d.id" title="Discovery">
                  <span v-if="discovering===d.id" class="spin">↻</span><span v-else>🔍</span>
                </button>
                <button v-else class="btn-test-now-sm" @click="runTestNow(d)" :disabled="discovering===d.id" title="Test Now">
                  <span v-if="discovering===d.id" class="spin">↻</span><span v-else>🔄</span>
                </button>
                <button class="btn-oids" @click="$router.push('/devices/'+d.id+'/oids')" title="OID-i">⚙</button>
                <button class="btn-del" @click="confirmDelete(d)" title="Remove">🗑</button>
              </template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- DISCOVERY PROGRESS -->
    <div v-if="discoveryInProgress" class="overlay">
      <div class="dialog">
        <div class="dialog-icon">🔍</div>
        <div class="dialog-title">Discovery in progress...</div>
        <div class="dialog-msg">
          System is analyzing the device and searching for suitable monitoring OIDs.<br>
          <span class="spin" style="font-size:1.5rem">↻</span>
        </div>
      </div>
    </div>

    <!-- WIZARD -->
    <WizardView v-if="wizardDeviceId" :deviceId="wizardDeviceId"
      @close="wizardDeviceId=null" @done="wizardDeviceId=null; load()"/>

    <!-- EDIT/ADD MODAL -->
    <div class="overlay" v-if="editDevice" @click.self="editDevice=null">
      <div class="dialog edit-dialog">
        <div class="dialog-title">{{ editDevice.id ? '✏️ Edit device' : '➕ Add device' }}</div>
        <div class="edit-form">
          <div class="ef-row"><label>Name</label><input v-model="editDevice.name" class="ef-inp"/></div>
          <div class="ef-row" v-if="editDevice.monitor_type !== 'http'"><label>IP Address</label><input v-model="editDevice.ip_address" class="ef-inp" placeholder="192.168.1.1"/></div>
          <div class="ef-row"><label>Port</label><input v-model.number="editDevice.snmp_port" class="ef-inp" type="number" placeholder="161"/></div>
          <div class="ef-row"><label>Location</label><input v-model="editDevice.location" class="ef-inp"/></div>
          <div class="ef-row"><label>Type</label><input v-model="editDevice.device_type" class="ef-inp" placeholder="switch/router/server..."/></div>
          <div class="ef-row">
            <label>Monitor type</label>
            <select v-model="editDevice.monitor_type" class="ef-inp">
              <option value="snmp">SNMP</option>
              <option value="ping">ICMP Ping</option>
              <option value="http">HTTP/HTTPS</option>
            </select>
          </div>
          <div class="ef-hint" v-if="!editDevice.id">
            💡 The same device (IP) can be added multiple times with different monitor types (SNMP + Ping + HTTP)
          </div>
          <div class="ef-row" v-if="editDevice.monitor_type === 'http'">
            <label>URL</label><input v-model="editDevice.url" class="ef-inp" placeholder="https://www.example.com"/>
          </div>
          <div class="ef-row" v-if="editDevice.monitor_type !== 'snmp'">
            <label>Interval (s)</label>
            <select v-model.number="editDevice.check_interval" class="ef-inp">
              <option :value="60">60s</option><option :value="120">120s</option>
              <option :value="300">300s (5 min)</option><option :value="600">600s</option>
              <option :value="1800">1800s (30 min)</option><option :value="3600">3600s (1 hour)</option>
            </select>
          </div>
          <div class="ef-divider" v-if="editDevice.monitor_type === 'snmp'">SNMP Credential</div>
          <div class="ef-row" v-if="editDevice.monitor_type === 'snmp'">
            <label>Credential</label>
            <select v-model="editDevice.credential_id" @change="snmpTestResult=null" class="ef-inp">
              <option value="">— select —</option>
              <option v-for="c in credentials" :key="c.id" :value="c.id">{{ c.name }} ({{ c.snmp_version }})</option>
            </select>
            <button class="btn-add-cred" @click="$router.push('/credentials')">+ New</button>
          </div>
          <div v-if="editDevice.credential_id && editDevice.monitor_type === 'snmp'" class="ef-row">
            <label></label>
            <div class="snmp-test-wrap">
              <button class="btn-test-snmp" @click="testSnmp" :disabled="testingSnmp">
                <span v-if="testingSnmp" class="spin">↻</span><span v-else>🔌 Test SNMP</span>
              </button>
              <span v-if="snmpTestResult==='ok'" class="test-ok">✓ Device responds</span>
              <span v-if="snmpTestResult==='fail'" class="test-fail">✗ No response</span>
            </div>
          </div>
        </div>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="editDevice=null">Cancel</button>
          <button class="btn-save" @click="saveDevice" :disabled="!canSave">💾 Save</button>
        </div>
      </div>
    </div>

    <!-- Discovery dialog -->
    <div class="overlay" v-if="discResult" @click.self="discResult=null">
      <div class="dialog disc-dialog">
        <div class="dialog-icon">{{ discResult.status==='profile_found' ? '✅' : '🧙' }}</div>
        <div class="dialog-title">Discovery complete</div>
        <div class="disc-info">
          <div class="di-row" v-if="discResult.vendor_info?.sysObjectID"><span class="di-lbl">OID</span><code>{{ discResult.vendor_info.sysObjectID }}</code></div>
          <div class="di-row" v-if="discResult.profile_name"><span class="di-lbl">Profil</span><span class="profile-badge">{{ discResult.profile_name }}</span></div>
          <div class="di-row" v-if="discResult.profile?.vendor"><span class="di-lbl">Vendor</span><span>{{ discResult.profile.vendor }} {{ discResult.profile.model }}</span></div>
          <div class="di-row" v-if="discResult.oids_inserted"><span class="di-lbl">OID-i</span><span class="badge-ok">{{ discResult.oids_inserted }} inserted</span></div>
          <div class="di-row" v-if="discResult.status==='wizard_needed'"><span class="di-lbl">Status</span><span class="badge-warn">Wizard needed</span></div>
          <div v-if="discResult.vendor_info" class="sysinfo-block">
            <div v-if="discResult.vendor_info.sysName"><span class="di-lbl">Name</span> {{ discResult.vendor_info.sysName }}</div>
            <div v-if="discResult.vendor_info.sysLocation"><span class="di-lbl">Location</span> {{ discResult.vendor_info.sysLocation }}</div>
            <div v-if="discResult.vendor_info.sysDescr"><span class="di-lbl">Descr</span> {{ discResult.vendor_info.sysDescr }}</div>
          </div>
        </div>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="discResult=null">Close</button>
          <button class="btn-dash" @click="$router.push('/devices/'+discResult.device_id+'/dashboard')">📊 Dashboard</button>
        </div>
      </div>
    </div>

    <!-- Delete dialog -->
    <div class="overlay" v-if="toDelete" @click.self="toDelete=null">
      <div class="dialog">
        <div class="dialog-icon">⚠️</div>
        <div class="dialog-title">Remove device?</div>
        <div class="dialog-msg"><strong>{{ toDelete.name }}</strong><br><code>{{ toDelete.ip_address?.replace('/32','') }}</code></div>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="toDelete=null">Cancel</button>
          <button class="btn-confirm-del" @click="deleteDevice">Remove</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import WizardView from './WizardView.vue'
import axios from 'axios'

const isAdmin = computed(() => {
  const token = localStorage.getItem('token')
  if (!token) return false
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return payload.role === 'admin'
  } catch { return false }
})

const wizardDeviceId = ref(null)
const discoveryInProgress = ref(null)
const devices     = ref([])
const credentials = ref([])
const toDelete    = ref(null)
const discovering = ref(null)
const editDevice  = ref(null)
const discResult  = ref(null)
const testingSnmp = ref(false)
const snmpTestResult = ref(null)

// Filtri
const search          = ref('')
const filterMonitor   = ref('')
const filterSnmpVer   = ref('')
const filterStatus    = ref('')
const filterVendor    = ref('')
const filterDiscovery = ref('')
// Razvrščanje
const sortCol = ref('ip_address')
const sortDir = ref('asc')

const availableVendors = computed(() =>
  [...new Set(devices.value.map(d => d.vendor).filter(Boolean))].sort()
)

const hasActiveFilters = computed(() =>
  search.value || filterMonitor.value || filterSnmpVer.value ||
  filterStatus.value || filterVendor.value || filterDiscovery.value
)

const filteredDevices = computed(() => {
  let list = [...devices.value]

  if (search.value) {
    const q = search.value.toLowerCase()
    list = list.filter(d =>
      (d.ip_address||'').toLowerCase().includes(q) ||
      (d.name||'').toLowerCase().includes(q) ||
      (d.device_type||'').toLowerCase().includes(q) ||
      (d.vendor||'').toLowerCase().includes(q) ||
      (d.vendor_profile||'').toLowerCase().includes(q) ||
      (d.credential_name||'').toLowerCase().includes(q) ||
      (d.location||'').toLowerCase().includes(q)
    )
  }
  if (filterMonitor.value)   list = list.filter(d => d.monitor_type === filterMonitor.value)
  if (filterSnmpVer.value)   list = list.filter(d => d.snmp_version === filterSnmpVer.value)
  if (filterStatus.value === 'active')   list = list.filter(d => d.enabled)
  if (filterStatus.value === 'inactive') list = list.filter(d => !d.enabled)
  if (filterStatus.value === 'online')   list = list.filter(d => d.reachable)
  if (filterStatus.value === 'offline')  list = list.filter(d => !d.reachable)
  if (filterVendor.value)    list = list.filter(d => d.vendor === filterVendor.value)
  if (filterDiscovery.value) list = list.filter(d => d.discovery_status === filterDiscovery.value)

  list.sort((a, b) => {
    let av = a[sortCol.value] ?? ''
    let bv = b[sortCol.value] ?? ''
    if (sortCol.value === 'ip_address') {
      const ipN = ip => ip.replace('/32','').split('.').map(n => parseInt(n).toString().padStart(3,'0')).join('')
      av = ipN(String(av)); bv = ipN(String(bv))
    }
    if (typeof av === 'boolean') { av = av ? 1 : 0; bv = bv ? 1 : 0 }
    av = String(av).toLowerCase(); bv = String(bv).toLowerCase()
    if (av < bv) return sortDir.value === 'asc' ? -1 : 1
    if (av > bv) return sortDir.value === 'asc' ? 1 : -1
    return 0
  })
  return list
})

function setSort(col) {
  if (sortCol.value === col) sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
  else { sortCol.value = col; sortDir.value = 'asc' }
}
function sortIcon(col) {
  if (sortCol.value !== col) return '↕'
  return sortDir.value === 'asc' ? '↑' : '↓'
}
function resetFilters() {
  search.value=''; filterMonitor.value=''; filterSnmpVer.value=''
  filterStatus.value=''; filterVendor.value=''; filterDiscovery.value=''
}

function openAdd() {
  editDevice.value = { id:null, name:'', ip_address:'', snmp_version:'2c', snmp_community:'public', snmp_port:161, location:'', device_type:'', credential_id:'', monitor_type:'snmp', url:'', check_interval:60 }
}
function openEdit(d) {
  editDevice.value = { id:d.id, name:d.name, ip_address:d.ip_address?.replace('/32',''), snmp_version:d.snmp_version||'2c', snmp_community:d.snmp_community||'public', snmp_port:d.snmp_port||161, location:d.location||'', device_type:d.device_type||'', credential_id:d.credential_id||'', monitor_type:d.monitor_type||'snmp', url:d.url||'', check_interval:d.check_interval||60 }
}

const testSnmp = async () => {
  testingSnmp.value = true; snmpTestResult.value = null
  try {
    const r = await axios.post('/api/devices/test-snmp', { ip:editDevice.value.ip_address, credential_id:editDevice.value.credential_id, port:editDevice.value.snmp_port||161 })
    snmpTestResult.value = r.data.ok ? 'ok' : 'fail'
  } catch { snmpTestResult.value = 'fail' }
  testingSnmp.value = false
}

const saveDevice = async () => {
  try {
    if (editDevice.value.id) {
      // Urejanje obstoječe naprave
      await axios.put(`/api/devices/${editDevice.value.id}`, editDevice.value)
      editDevice.value = null
      await load()
    } else {
      // Nova naprava
      const monitorType = editDevice.value.monitor_type
      if (monitorType === 'http' && !editDevice.value.ip_address) editDevice.value.ip_address = '0.0.0.1'
      const r = await axios.post('/api/devices', editDevice.value)
      const newId = r.data?.id
      editDevice.value = null
      await load()

      // Za SNMP naprave: avtomatski discovery + wizard
      if (newId && monitorType === 'snmp') {
        discoveryInProgress.value = newId
        try {
          await axios.post(`/api/devices/${newId}/discover`)
          await load()
          // Preveri status po discovery
          const dev = devices.value.find(d => d.id === newId)
          if (dev?.discovery_status === 'wizard_needed') {
            wizardDeviceId.value = newId
          }
        } catch(e) {
          console.warn('Auto-discovery napaka:', e.message)
        } finally {
          discoveryInProgress.value = null
        }
      }
    }
  } catch(e) { alert('Error: ' + e.message) }
}

const canSave = computed(() => {
  if (!editDevice.value) return false
  if (editDevice.value.monitor_type === 'snmp') return !!editDevice.value.credential_id
  return true
})

const load = async () => {
  const [r, rc] = await Promise.all([axios.get('/api/devices'), axios.get('/api/credentials')])
  devices.value = r.data
  credentials.value = rc.data
}

const discLabel = (s) => ({'pending':'— Pending','profile_found':'✓ profile','wizard_needed':'⚠ wizard','unreachable':'✗ unreachable'}[s] || s || '—')
const fmtDate = (t) => { if (!t) return ''; const d = new Date(t); return d.toLocaleDateString('en-GB')+' '+d.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'}) }

const runTestNow = async (d) => {
  discovering.value = d.id
  try {
    const r = await axios.post(`/api/devices/${d.id}/test_now`)
    const res = r.data.result; const type = r.data.monitor_type
    if (type === 'ping') alert(res.reachable ? `✅ ${d.name} — RTT avg: ${res.rtt_avg?.toFixed(1)} ms, Loss: ${res.loss_pct}%` : `❌ ${d.name} — UNREACHABLE`)
    else alert(res.reachable ? `✅ ${d.name} — HTTP ${res.status_code}, ${res.response_ms} ms` : `❌ ${d.name} — ${res.error||'ERROR'}`)
    await load()
  } catch(e) { alert('Error: '+e.message) }
  finally { discovering.value = null }
}

const runDiscover = async (d) => {
  discovering.value = d.id
  try { const r = await axios.post(`/api/devices/${d.id}/discover`); discResult.value = r.data; await load() }
  catch (e) { alert('Discovery error: '+e.message) }
  finally { discovering.value = null }
}

const confirmDelete = (d) => { toDelete.value = d }
const deleteDevice = async () => {
  try { await axios.delete(`/api/devices/${toDelete.value.id}`); toDelete.value = null; await load() }
  catch (e) { alert('Error: '+e.message) }
}

onMounted(load)
</script>

<style scoped>
code { color:var(--accent); font-size:12px; font-family:monospace; }
.dim { color:var(--text-dim); font-size:12px; }

.devices-header { display:flex; align-items:center; justify-content:space-between; margin-bottom:14px; }
.btn-add { background:var(--accent); color:#000; border:none; border-radius:6px; padding:6px 14px; cursor:pointer; font-size:13px; font-weight:600; }
.btn-wizard { background:#2a1a00; border:1px solid #f0a500; color:#f0a500; padding:4px 8px; border-radius:4px; cursor:pointer; font-size:12px; font-weight:600; }
.btn-wizard:hover { background:#f0a500; color:#000; }

.filter-bar { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-bottom:10px; padding:10px 12px; background:var(--bg-input); border:1px solid var(--border); border-radius:8px; }
.filter-search { display:flex; align-items:center; gap:6px; background:var(--bg-card); border:1px solid var(--border); border-radius:6px; padding:5px 10px; flex:1; min-width:200px; }
.filter-icon { font-size:13px; color:var(--text-dim); }
.filter-inp { border:none; background:none; color:var(--text-main); font-size:13px; outline:none; width:100%; }
.filter-clear { background:none; border:none; color:var(--text-dim); cursor:pointer; font-size:12px; padding:0 2px; }
.filter-clear:hover { color:var(--text-main); }
.filter-sel { background:var(--bg-card); border:1px solid var(--border); color:var(--text-main); padding:6px 10px; border-radius:6px; font-size:12px; cursor:pointer; }
.btn-reset-filters { background:var(--red-bg); border:1px solid var(--red); color:var(--red); padding:6px 12px; border-radius:6px; cursor:pointer; font-size:12px; font-weight:600; white-space:nowrap; }
.btn-reset-filters:hover { background:var(--red); color:#fff; }

.active-filters { display:flex; gap:6px; align-items:center; flex-wrap:wrap; margin-bottom:10px; }
.af-label { font-size:11px; color:var(--text-dim); }
.af-badge { background:var(--accent-bg); color:var(--accent); border:1px solid var(--accent); border-radius:12px; padding:2px 10px; font-size:11px; cursor:pointer; }
.af-badge:hover { background:var(--accent); color:#000; }

.th-sort { cursor:pointer; user-select:none; white-space:nowrap; }
.th-sort:hover { color:var(--accent); }
.sort-icon { font-size:10px; opacity:0.6; margin-left:3px; }
.empty-row { text-align:center; color:var(--text-dim); padding:2rem !important; font-size:13px; }

.actions { display:flex; gap:6px; white-space:nowrap; }
.btn-dash { background:var(--bg-input); border:1px solid var(--accent); color:var(--accent); padding:4px 8px; border-radius:4px; cursor:pointer; }
.btn-test-now-sm { background:var(--bg-input); border:1px solid #2e7d32; color:#4caf50; padding:4px 8px; border-radius:6px; cursor:pointer; font-size:13px; }
.btn-test-now-sm:hover { background:#1b5e20; color:#fff; }
.btn-disc { background:var(--bg-input); border:1px solid #9c6fe0; color:#9c6fe0; padding:4px 8px; border-radius:4px; cursor:pointer; }
.btn-disc:disabled { opacity:0.4; cursor:not-allowed; }
.btn-oids { background:var(--bg-input); border:1px solid #4caf50; color:#4caf50; padding:4px 8px; border-radius:4px; cursor:pointer; }
.btn-edit { background:var(--bg-input); border:1px solid #2196f3; color:#2196f3; padding:4px 8px; border-radius:4px; cursor:pointer; }
.btn-del  { background:var(--bg-input); border:1px solid #c0392b; color:#c0392b; padding:4px 8px; border-radius:4px; cursor:pointer; }
.cred-badge { background:var(--accent-bg); color:var(--accent); padding:2px 8px; border-radius:4px; font-size:11px; }
.profile-badge { background:#1a1040; color:#9c6fe0; padding:2px 8px; border-radius:4px; font-size:11px; margin-left:4px; }
.oid-val { font-family:monospace; font-size:10px; color:var(--text-dim); max-width:160px; display:inline-block; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; vertical-align:middle; }
.disc-badge { font-size:11px; padding:2px 7px; border-radius:4px; display:inline-block; }
.disc-profile_found { background:#0a2a0a; color:#4caf50; }
.disc-pending       { background:#1a1a1a; color:#666; }
.disc-wizard_needed { background:#2a1a00; color:#f0a500; }
.disc-unreachable   { background:#2a0a0a; color:#c0392b; }
.disc-time { font-size:10px; color:var(--text-dim); margin-top:2px; }
tbody tr { border-bottom: 1px solid rgba(79,195,247,0.08); }
.badge-reach { font-size:10px; color:#4caf50; margin-left:6px; }
.monitor-type-badge { font-size:10px; padding:1px 6px; border-radius:3px; }
.mt-snmp { background:#0a1f2e; color:#4fc3f7; }
.mt-ping { background:#0a2a0a; color:#69f0ae; }
.mt-http { background:#1a0a2e; color:#ce93d8; }
.badge-ok   { background:#0a2a0a; color:#4caf50; padding:2px 8px; border-radius:4px; font-size:12px; }
.badge-warn { background:#2a1a00; color:#f0a500; padding:2px 8px; border-radius:4px; font-size:12px; }
.spin { display:inline-block; animation:spin 0.7s linear infinite; }
@keyframes spin { to { transform:rotate(360deg); } }
.vendor { padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600; text-transform:uppercase; }
.vendor-cisco    { background:#0a1f2e; color:#1a9fd4; }
.vendor-mikrotik { background:#2e0a0a; color:#e05555; }
.vendor-extreme  { background:#1a0a2e; color:#aa55ff; }
.vendor-ubiquiti { background:#2e1a0a; color:#ff7722; }
.vendor-hp,.vendor-hpe { background:#0a1a2e; color:#55aaff; }
.vendor-linux    { background:#2e2a0a; color:#ddbb00; }
.vendor-fortinet { background:#2e1500; color:#ff6600; }
.overlay { position:fixed; inset:0; background:rgba(0,0,0,0.7); display:flex; align-items:center; justify-content:center; z-index:100; }
.edit-dialog { min-width:460px; text-align:left; }
.edit-form { display:flex; flex-direction:column; gap:12px; margin-bottom:20px; }
.ef-row { display:flex; align-items:center; gap:12px; }
.ef-row label { min-width:100px; font-size:12px; color:var(--text-dim); text-align:right; }
.ef-inp { flex:1; background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); border-radius:6px; padding:7px 10px; font-size:13px; }
.btn-save { background:#4caf50; border:none; color:#000; padding:9px 24px; border-radius:6px; cursor:pointer; font-weight:600; }
.dialog { background:var(--bg-card); border:1px solid #2a2a3a; border-radius:12px; padding:32px; min-width:340px; text-align:center; }
.disc-dialog { min-width:420px; text-align:left; }
.dialog-icon  { font-size:36px; margin-bottom:12px; text-align:center; }
.dialog-title { font-size:16px; font-weight:700; color:var(--text-main); margin-bottom:20px; text-align:center; }
.dialog-msg   { color:var(--text-sub); font-size:14px; margin-bottom:24px; line-height:1.6; text-align:center; }
.dialog-actions { display:flex; gap:12px; justify-content:center; margin-top:24px; }
.btn-cancel { background:var(--bg-input); border:1px solid var(--border); color:var(--text-sub); padding:9px 24px; border-radius:6px; cursor:pointer; }
.btn-confirm-del { background:#c0392b; border:none; color:white; padding:9px 24px; border-radius:6px; cursor:pointer; font-weight:600; }
.disc-info { display:flex; flex-direction:column; gap:10px; }
.di-row { display:flex; align-items:center; gap:10px; font-size:13px; }
.di-lbl { font-size:10px; text-transform:uppercase; color:var(--text-dim); letter-spacing:0.5px; min-width:60px; }
.sysinfo-block { border-top:1px solid var(--border); padding-top:10px; display:flex; flex-direction:column; gap:6px; font-size:12px; color:var(--text-sub); }
.ef-divider { font-size:10px; text-transform:uppercase; color:var(--text-dim); letter-spacing:1px; padding:8px 0 4px; border-top:1px solid var(--border); margin-top:4px; }
.btn-add-cred { background:var(--accent); color:#000; border:none; border-radius:4px; padding:6px 12px; cursor:pointer; font-size:12px; font-weight:600; white-space:nowrap; }
.snmp-test-wrap { display:flex; align-items:center; gap:10px; }
.btn-test-snmp { background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); border-radius:6px; padding:6px 14px; cursor:pointer; font-size:12px; }
.btn-test-snmp:disabled { opacity:.5; cursor:not-allowed; }
.test-ok { color:#4caf50; font-size:13px; font-weight:600; }
.ef-hint { background:rgba(79,195,247,0.08); border:1px solid rgba(79,195,247,0.2); border-radius:6px; padding:8px 12px; font-size:12px; color:var(--accent); margin:4px 0; }
.test-fail { color:#f44336; font-size:13px; font-weight:600; }
</style>

<style>
/* Modra linija med vrsticami */
.card table tbody tr td {
  border-bottom: 1px solid rgba(79, 195, 247, 0.12) !important;
}
.card table tbody tr:last-child td {
  border-bottom: none !important;
}
[data-theme="light"] .card table tbody tr td {
  border-bottom: 1px solid rgba(2, 136, 209, 0.18) !important;
}
</style>

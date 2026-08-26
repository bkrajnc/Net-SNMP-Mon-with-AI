<template>
  <div class="sys-view">
    <div class="view-header">
      <div>
        <h1 class="view-title">⚙️ System Settings</h1>
        <p class="view-sub">Administrators only — backup, data retention, optimization</p>
      </div>
    </div>

    <!-- ══ 0. LICENSE ══ -->
    <div class="card">
      <div class="card-hdr">
        <span class="card-icon">🔑</span>
        <span class="card-title">License</span>
        <span v-if="license" class="badge" :class="license.status === 'active' ? 'badge-ok' : 'badge-crit'">
          {{ license.status === 'active' ? '✓ Active' : '⚠ Unlicensed' }}
        </span>
        <button class="btn-license" @click="showLicenseModal = true">🔑 Change License</button>
      </div>
      <div v-if="license" class="info-grid">
        <div class="info-stat">
          <div class="is-label">License key</div>
          <div class="is-value mono">{{ maskLicenseKey(license.key) || '—' }}</div>
        </div>
        <div class="info-stat">
          <div class="is-label">Licensed to</div>
          <div class="is-value">{{ license.name || '—' }}</div>
          <div class="dim" v-if="license.email" style="margin-top:2px">{{ license.email }}</div>
        </div>
      </div>
    </div>

    <!-- ══ 1. SYSTEM INFO ══ -->
    <div class="card">
      <div class="card-hdr">
        <span class="card-icon">🖥️</span>
        <span class="card-title">System & Database</span>
        <button class="btn-refresh" @click="loadInfo" :disabled="loadingInfo">
          <span v-if="loadingInfo" class="spin">↻</span><span v-else>↻</span> Refresh
        </button>
      </div>
      <div v-if="info" class="info-grid">
        <div class="info-stat">
          <div class="is-label">Total DB size</div>
          <div class="is-value accent">{{ info.db_size?.total }}</div>
        </div>
        <div class="info-stat" v-for="(count, tbl) in info.row_counts" :key="tbl">
          <div class="is-label">{{ tblLabel(tbl) }}</div>
          <div class="is-value">{{ count.toLocaleString() }} records</div>
        </div>
      </div>
      <div v-if="info" class="tables-wrap">
        <div class="tables-title">Size by table</div>
        <div class="table-bars">
          <div v-for="t in info.tables.slice(0,10)" :key="t.tablename" class="tbl-row">
            <div class="tbl-name">{{ t.tablename }}</div>
            <div class="tbl-bar-wrap"><div class="tbl-bar" :style="{width: barPct(t.size_bytes)+'%'}"></div></div>
            <div class="tbl-size">{{ t.size }}</div>
          </div>
        </div>
      </div>
      <div v-if="info?.containers?.length" class="containers-wrap">
        <div class="tables-title">Docker containers</div>
        <div class="container-list">
          <div v-for="c in info.containers" :key="c.name" class="cont-row">
            <span class="cont-dot" :class="c.status.startsWith('Up') ? 'dot-up' : 'dot-down'">●</span>
            <span class="cont-name">{{ c.name }}</span>
            <span class="cont-status">{{ c.status }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- ══ 2. RETENCIJA ══ -->
    <div class="card">
      <div class="card-hdr">
        <span class="card-icon">📅</span>
        <span class="card-title">Data retention</span>
        <span class="card-sub">How long to keep data</span>
      </div>
      <div class="settings-grid">
        <div class="sf-row"><label>Syslog logs</label>
          <select v-model="settings.syslog_retention_days" class="sf-sel">
            <option value="7">7 days</option><option value="30">30 days</option>
            <option value="60">60 days</option><option value="90">90 days (default)</option>
            <option value="180">180 days</option><option value="365">1 year</option>
          </select>
        </div>
        <div class="sf-row"><label>SNMP metrics</label>
          <select v-model="settings.metrics_retention_days" class="sf-sel">
            <option value="30">30 days</option><option value="90">90 days</option>
            <option value="180">180 days</option><option value="365">1 year (default)</option>
            <option value="730">2 years</option>
          </select>
        </div>
        <div class="sf-row"><label>Alerts (resolved)</label>
          <select v-model="settings.alerts_retention_days" class="sf-sel">
            <option value="30">30 days</option><option value="90">90 days</option>
            <option value="180">180 days (default)</option><option value="365">1 year</option>
          </select>
        </div>
        <div class="sf-row"><label>Notification log</label>
          <select v-model="settings.notify_log_retention_days" class="sf-sel">
            <option value="7">7 days</option><option value="30">30 days</option>
            <option value="90">90 days (default)</option><option value="180">180 days</option>
          </select>
        </div>
        <div class="sf-row"><label>Compress logs after</label>
          <select v-model="settings.log_compress_days" class="sf-sel">
            <option value="7">7 days</option><option value="14">14 days</option>
            <option value="30">30 days (default)</option><option value="60">60 days</option>
          </select>
        </div>
      </div>
      <div class="card-footer">
        <button class="btn-save" @click="saveSettings" :disabled="savingSettings">
          <span v-if="savingSettings" class="spin">↻</span> 💾 Save settings
        </button>
        <span v-if="saveMsg" class="save-msg" :class="saveMsgOk ? 'msg-ok' : 'msg-err'">{{ saveMsg }}</span>
      </div>
    </div>

    <!-- ══ 3. CLEANUP ══ -->
    <div class="card">
      <div class="card-hdr">
        <span class="card-icon">🗑️</span>
        <span class="card-title">Manual cleanup</span>
        <span class="card-sub">Immediately delete old data</span>
      </div>
      <div class="cleanup-grid">
        <div class="cu-item">
          <div class="cu-check"><input type="checkbox" id="cu-syslog" v-model="cleanup.syslog" />
            <label for="cu-syslog">Syslog logs</label></div>
          <div class="cu-detail" v-if="cleanup.syslog">older than <input type="number" v-model.number="cleanup.syslog_days" class="cu-inp" min="1"/> days</div>
        </div>
        <div class="cu-item">
          <div class="cu-check"><input type="checkbox" id="cu-metrics" v-model="cleanup.metrics" />
            <label for="cu-metrics">SNMP metrics</label></div>
          <div class="cu-detail" v-if="cleanup.metrics">older than <input type="number" v-model.number="cleanup.metrics_days" class="cu-inp" min="1"/> days</div>
        </div>
        <div class="cu-item">
          <div class="cu-check"><input type="checkbox" id="cu-alerts" v-model="cleanup.alerts" />
            <label for="cu-alerts">Alerts (resolved only)</label></div>
          <div class="cu-detail" v-if="cleanup.alerts">older than <input type="number" v-model.number="cleanup.alerts_days" class="cu-inp" min="1"/> days</div>
        </div>
        <div class="cu-item">
          <div class="cu-check"><input type="checkbox" id="cu-notify" v-model="cleanup.notify_log" />
            <label for="cu-notify">Notification log</label></div>
          <div class="cu-detail" v-if="cleanup.notify_log">older than <input type="number" v-model.number="cleanup.notify_log_days" class="cu-inp" min="1"/> days</div>
        </div>
        <div class="cu-item">
          <div class="cu-check"><input type="checkbox" id="cu-discovery" v-model="cleanup.discovery" />
            <label for="cu-discovery">Discovery results (older than 30 days)</label></div>
        </div>
      </div>
      <div class="card-footer">
        <button class="btn-danger" @click="confirmCleanup" :disabled="!anyCleanupSelected || cleaningUp">
          <span v-if="cleaningUp" class="spin">↻</span> 🗑️ Run cleanup
        </button>
        <div v-if="cleanupResult" class="cleanup-result">
          <span v-for="(n, tbl) in cleanupResult" :key="tbl" class="cu-badge">{{ tblLabel(tbl) }}: {{ n }} deleted</span>
        </div>
      </div>
    </div>

    <!-- ══ 4. VACUUM ══ -->
    <div class="card">
      <div class="card-hdr">
        <span class="card-icon">⚡</span>
        <span class="card-title">Database optimization</span>
        <span class="card-sub">VACUUM ANALYZE</span>
      </div>
      <p class="vacuum-desc">Runs <code>VACUUM ANALYZE</code> on key tables. Recommended monthly or after a major cleanup.</p>
      <div class="card-footer">
        <button class="btn-vacuum" @click="runVacuum" :disabled="vacuuming">
          <span v-if="vacuuming" class="spin">↻</span> ⚡ Run VACUUM ANALYZE
        </button>
        <span v-if="vacuumMsg" class="save-msg msg-ok">{{ vacuumMsg }}</span>
      </div>
    </div>

    <!-- ══ AI TOKEN ══ -->
    <div class="card">
      <div class="card-hdr">
        <span class="card-icon">🤖</span>
        <span class="card-title">Anthropic AI Token</span>
        <span class="ai-status-badge" :class="aiTokenOk ? 'badge-ok' : 'badge-warn'">
          {{ aiTokenOk ? '✓ Token configured' : '⚠ Token not configured' }}
        </span>
      </div>
      <p class="vacuum-desc">Token is required for AI device analysis and Wizard functionality.
        Get it at <code>console.anthropic.com</code> → API Keys.</p>
      <div class="token-input-row">
        <input v-model="aiToken" :type="showAiToken ? 'text' : 'password'"
               class="sf-sel" style="flex:1;min-width:300px"
               placeholder="sk-ant-api03-..."/>
        <button class="btn-eye-ai" @click="showAiToken=!showAiToken">{{ showAiToken ? '🙈' : '👁' }}</button>
        <button class="btn-save" @click="saveAiToken" :disabled="!aiToken || savingAiToken">
          <span v-if="savingAiToken" class="spin">↻</span> 💾 Save token
        </button>
        <button v-if="aiTokenOk" class="btn-vacuum" @click="testAiToken" :disabled="testingAi">
          <span v-if="testingAi" class="spin">↻</span> 🧪 Test
        </button>
      </div>
      <span v-if="aiTokenMsg" class="save-msg" :class="aiTokenOk ? 'msg-ok' : 'msg-err'">{{ aiTokenMsg }}</span>

      <div class="ai-model-row" v-if="aiModels.length">
        <label>Default model</label>
        <select v-model="aiModel" class="sf-sel">
          <option v-for="m in aiModels" :key="m.id" :value="m.id">{{ m.label }} — {{ m.tier }}</option>
        </select>
        <button class="btn-save" @click="saveAiModel" :disabled="savingAiModel">
          <span v-if="savingAiModel" class="spin">↻</span> 💾 Save
        </button>
        <span class="ai-model-desc">{{ aiModels.find(m => m.id === aiModel)?.description }}</span>
      </div>
      <span v-if="aiModelMsg" class="save-msg" :class="aiModelMsg.startsWith('✅') ? 'msg-ok' : 'msg-err'">{{ aiModelMsg }}</span>
    </div>

    <!-- ══ 5. BACKUP ══ -->
    <div class="card">
      <div class="card-hdr">
        <span class="card-icon">💾</span>
        <span class="card-title">Database backup</span>
        <span class="card-sub">Backup is prepared in the background — you will be notified via Telegram and Email</span>
      </div>

      <!-- Izbira skupin -->
      <div class="backup-groups">
        <div v-for="(grp, key) in backupSizes" :key="key"
             class="bg-item" :class="{ 'bg-selected': backupSelected[key] }"
             @click="toggleBackup(key)">
          <div class="bg-check">
            <input type="checkbox" :checked="backupSelected[key]" @click.stop="toggleBackup(key)" />
          </div>
          <div class="bg-info">
            <div class="bg-label">{{ grp.label }}</div>
            <div class="bg-size" :class="grp.size_bytes > 1e9 ? 'size-big' : grp.size_bytes > 1e6 ? 'size-med' : 'size-small'">
              {{ grp.size_pretty }}
            </div>
          </div>
          <div class="bg-bar-wrap">
            <div class="bg-bar" :style="{width: backupBarPct(grp.size_bytes)+'%',
              background: grp.size_bytes > 1e9 ? '#f44336' : grp.size_bytes > 1e6 ? '#ff9800' : '#4caf50'}"></div>
          </div>
        </div>
      </div>

      <div class="backup-total" v-if="backupTotalSize > 0">
        <span class="bt-label">Estimated size:</span>
        <span class="bt-size" :class="backupTotalSize > 1e9 ? 'size-big' : 'size-med'">{{ formatBytes(backupTotalSize) }}</span>
        <span v-if="backupTotalSize > 500e6" class="bt-warn">⚠️ Large backup — preparation may take a few minutes</span>
      </div>

      <!-- Progress (med pripravo) -->
      <div v-if="backupJob" class="backup-progress-wrap">
        <div class="bp-header">
          <span class="bp-status-icon">
            {{ backupJob.status === 'done' ? '✅' : backupJob.status === 'error' ? '❌' : '⏳' }}
          </span>
          <span class="bp-filename">{{ backupJob.filename }}</span>
          <span class="bp-pct">{{ backupJob.progress_pct }}%</span>
        </div>
        <div class="bp-bar-wrap">
          <div class="bp-bar" :class="backupJob.status === 'error' ? 'bp-error' : backupJob.status === 'done' ? 'bp-done' : 'bp-running'"
               :style="{width: backupJob.progress_pct + '%'}"></div>
        </div>
        <div class="bp-details">
          <span>{{ formatBytes(backupJob.size) }} transferred</span>
          <span v-if="backupJob.status === 'running'">of estimated {{ formatBytes(backupJob.expected_bytes) }}</span>
          <span v-if="backupJob.status === 'done'" class="bp-expires">
            ⏰ Available for {{ expiresIn }} more minutes
          </span>
          <span v-if="backupJob.status === 'error'" class="bp-err-msg">{{ backupJob.error }}</span>
        </div>

        <!-- Akcije ko je done -->
        <div v-if="backupJob.status === 'done'" class="bp-actions">
          <button class="btn-backup" @click="downloadJob">
            ⬇️ Download backup
          </button>

        </div>
      </div>

      <div class="card-footer">
        <button class="btn-backup-start" @click="startBackup"
                :disabled="backupStarting || !anyBackupSelected || (backupJob && backupJob.status === 'running')">
          <span v-if="backupStarting" class="spin">↻</span>
          💾 Prepare backup in background
        </button>
      </div>
    </div>

    <!-- Confirm dialog -->
    <div class="overlay" v-if="showConfirm" @click.self="showConfirm=false">
      <div class="dialog">
        <div class="dialog-icon">⚠️</div>
        <div class="dialog-title">Confirm cleanup</div>
        <div class="dialog-msg">This action will permanently delete data.<br><strong>This cannot be undone!</strong></div>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="showConfirm=false">Cancel</button>
          <button class="btn-confirm-del" @click="runCleanup">Confirm delete</button>
        </div>
      </div>
    </div>

    <transition name="toast-fade">
      <div v-if="toast.show" class="action-toast" :class="'toast-'+toast.type">{{ toast.message }}</div>
    </transition>

    <LicenseModal v-if="showLicenseModal" :token="authToken" closable
                  @licensed="onLicenseChanged" @close="showLicenseModal = false" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'
import LicenseModal from '../components/LicenseModal.vue'

const license = ref(null)
const showLicenseModal = ref(false)
const authToken = ref(localStorage.getItem('token') || '')
const info = ref(null)
const loadingInfo = ref(false)
const settings = ref({ syslog_retention_days:'90', metrics_retention_days:'365', alerts_retention_days:'180', notify_log_retention_days:'90', log_compress_days:'30' })
const savingSettings = ref(false)
const saveMsg = ref('')
const saveMsgOk = ref(true)
const vacuuming = ref(false)
const vacuumMsg = ref('')
const cleaningUp = ref(false)
const cleanupResult = ref(null)
const showConfirm = ref(false)
const toast = ref({ show: false, type: 'success', message: '' })
const backupSizes     = ref({})
const aiToken         = ref('')
const aiTokenOk       = ref(false)
const showAiToken     = ref(false)
const savingAiToken   = ref(false)
const testingAi       = ref(false)
const aiTokenMsg      = ref('')
const aiModels        = ref([])
const aiModel         = ref('')
const savingAiModel   = ref(false)
const aiModelMsg      = ref('')
const backupSelected = ref({ config:true, users:true, topology:false, alerts:false, syslog:false, metrics:false })
const backupJob = ref(null)
const backupStarting = ref(false)
const notifying = ref(false)
const notifyMsg = ref('')
let pollInterval = null

const cleanup = ref({ syslog:false, syslog_days:90, metrics:false, metrics_days:365, alerts:false, alerts_days:180, notify_log:false, notify_log_days:90, discovery:false })

const anyCleanupSelected = computed(() => cleanup.value.syslog || cleanup.value.metrics || cleanup.value.alerts || cleanup.value.notify_log || cleanup.value.discovery)
const anyBackupSelected = computed(() => Object.values(backupSelected.value).some(v => v))
const backupTotalSize = computed(() => {
  let total = 0
  for (const [key, selected] of Object.entries(backupSelected.value))
    if (selected && backupSizes.value[key]) total += backupSizes.value[key].size_bytes
  return total
})

const expiresIn = computed(() => {
  if (!backupJob.value?.started_at) return 30
  const started = new Date(backupJob.value.started_at + 'Z')
  const elapsed = (Date.now() - started.getTime()) / 1000 / 60
  return Math.max(0, Math.round(30 - elapsed))
})

function toggleBackup(key) {
  backupSelected.value[key] = !backupSelected.value[key]
}

async function loadLicense() {
  try { const r = await axios.get('/api/license/status'); license.value = r.data }
  catch {}
}

function maskLicenseKey(key) {
  if (!key) return ''
  const parts = key.split('-')
  if (parts.length <= 3) return key
  return parts.map((p, i) => (i === 0 || i === 1 || i === parts.length - 1) ? p : '*'.repeat(p.length)).join('-')
}

function onLicenseChanged() {
  showLicenseModal.value = false
  loadLicense()
}

async function loadInfo() {
  loadingInfo.value = true
  try { const r = await axios.get('/api/system/info'); info.value = r.data }
  catch { showToast('error', 'Error loading info') }
  finally { loadingInfo.value = false }
}

async function loadSettings() {
  try {
    const r = await axios.get('/api/system/settings')
    settings.value = { ...settings.value, ...r.data }
    cleanup.value.syslog_days     = parseInt(settings.value.syslog_retention_days)
    cleanup.value.metrics_days    = parseInt(settings.value.metrics_retention_days)
    cleanup.value.alerts_days     = parseInt(settings.value.alerts_retention_days)
    cleanup.value.notify_log_days = parseInt(settings.value.notify_log_retention_days)
  } catch {}
}

async function loadBackupSizes() {
  try { const r = await axios.get('/api/system/backup/sizes'); backupSizes.value = r.data }
  catch {}
}

async function saveSettings() {
  savingSettings.value = true; saveMsg.value = ''
  try { await axios.put('/api/system/settings', settings.value); saveMsg.value = '✅ Saved!'; saveMsgOk.value = true }
  catch(e) { saveMsg.value = '❌ ' + (e.response?.data?.detail || e.message); saveMsgOk.value = false }
  finally { savingSettings.value = false; setTimeout(() => saveMsg.value = '', 3000) }
}

function confirmCleanup() { showConfirm.value = true }

async function runCleanup() {
  showConfirm.value = false; cleaningUp.value = true; cleanupResult.value = null
  try {
    const r = await axios.post('/api/system/cleanup', cleanup.value)
    cleanupResult.value = r.data.deleted
    showToast('success', 'Cleanup successful!')
    await loadInfo(); await loadBackupSizes()
  } catch(e) { showToast('error', 'Error: ' + (e.response?.data?.detail || e.message)) }
  finally { cleaningUp.value = false }
}

async function runVacuum() {
  vacuuming.value = true; vacuumMsg.value = ''
  try { await axios.post('/api/system/vacuum'); vacuumMsg.value = '✅ VACUUM ANALYZE complete!'; setTimeout(() => vacuumMsg.value = '', 4000) }
  catch(e) { showToast('error', 'Vacuum error: ' + (e.response?.data?.detail || e.message)) }
  finally { vacuuming.value = false }
}

async function startBackup() {
  backupStarting.value = true
  backupJob.value = null
  stopPolling()
  const groups = Object.entries(backupSelected.value).filter(([,v]) => v).map(([k]) => k)
  try {
    const r = await axios.post('/api/system/backup/start', { groups })
    backupJob.value = { job_id: r.data.job_id, filename: r.data.filename, status: 'starting', progress_pct: 0, size: 0, expected_bytes: 0 }
    showToast('success', 'Backup is being prepared in background...')
    startPolling(r.data.job_id)
  } catch(e) {
    showToast('error', 'Error: ' + (e.response?.data?.detail || e.message))
  } finally {
    backupStarting.value = false
  }
}

function startPolling(jobId) {
  pollInterval = setInterval(async () => {
    try {
      const r = await axios.get(`/api/system/backup/status/${jobId}`)
      backupJob.value = { ...backupJob.value, ...r.data }
      if (r.data.status === 'done' || r.data.status === 'error' || r.data.status === 'expired') {
        stopPolling()
        if (r.data.status === 'done') {
          showToast('success', '✅ Backup ready for download!')
        }
      }
    } catch { stopPolling() }
  }, 3000)
}

function stopPolling() {
  if (pollInterval) { clearInterval(pollInterval); pollInterval = null }
}

async function downloadJob() {
  if (!backupJob.value?.job_id) return
  // Za velike fajle uporabimo direktni link z token v query stringu
  const token = localStorage.getItem('token')
  const url = `/api/system/backup/download/${backupJob.value.job_id}?token=${token}`
  const a = document.createElement('a')
  a.href = url; a.download = backupJob.value.filename
  document.body.appendChild(a); a.click()
  document.body.removeChild(a)
}

async function sendNotification() {
  notifying.value = true; notifyMsg.value = ''
  try {
    await axios.post(`/api/system/backup/notify/${backupJob.value.job_id}`)
    notifyMsg.value = '✅ Notification sent!'
    setTimeout(() => notifyMsg.value = '', 4000)
  } catch(e) { showToast('error', 'Sending error') }
  finally { notifying.value = false }
}

function tblLabel(tbl) {
  return { syslog_events:'Syslog', snmp_metrics:'SNMP metrics', alerts:'Alerts', notification_log:'Notifications', syslog:'Syslog', metrics:'SNMP metrics', notify_log:'Notification log', discovery:'Discovery' }[tbl] || tbl
}
function barPct(bytes) {
  if (!info.value) return 0
  const max = Math.max(...info.value.tables.slice(0,10).map(t => t.size_bytes))
  return max > 0 ? Math.round((bytes / max) * 100) : 0
}
function backupBarPct(bytes) {
  const vals = Object.values(backupSizes.value).map(g => g.size_bytes)
  const max = Math.max(...vals)
  return max > 0 ? Math.round((bytes / max) * 100) : 0
}
function formatBytes(b) {
  if (!b) return '0 B'
  if (b > 1e9) return `${(b/1e9).toFixed(1)} GB`
  if (b > 1e6) return `${(b/1e6).toFixed(1)} MB`
  if (b > 1e3) return `${(b/1e3).toFixed(1)} KB`
  return `${b} B`
}
function showToast(type, message) {
  toast.value = { show: true, type, message }
  setTimeout(() => toast.value.show = false, 4000)
}

async function loadAiTokenStatus() {
  try {
    const r = await axios.get('/api/system/ai-token')
    aiTokenOk.value = r.data.configured
  } catch {}
}

async function loadAiModels() {
  try {
    const r = await axios.get('/api/system/ai-models')
    aiModels.value = r.data.models || []
    aiModel.value  = r.data.default || aiModels.value[0]?.id || ''
  } catch {}
}

async function saveAiModel() {
  savingAiModel.value = true
  aiModelMsg.value = ''
  try {
    await axios.put('/api/system/ai-model', { model: aiModel.value })
    aiModelMsg.value = '✅ Default model saved!'
    setTimeout(() => aiModelMsg.value = '', 3000)
  } catch(e) {
    aiModelMsg.value = '❌ Error: ' + (e.response?.data?.detail || e.message)
  } finally {
    savingAiModel.value = false
  }
}

async function saveAiToken() {
  savingAiToken.value = true
  aiTokenMsg.value = ''
  try {
    await axios.put('/api/system/ai-token', { token: aiToken.value })
    aiTokenOk.value = true
    aiToken.value = ''
    aiTokenMsg.value = '✅ Token saved!'
    setTimeout(() => aiTokenMsg.value = '', 3000)
  } catch(e) {
    aiTokenMsg.value = '❌ Error: ' + (e.response?.data?.detail || e.message)
  } finally {
    savingAiToken.value = false
  }
}

async function testAiToken() {
  testingAi.value = true
  aiTokenMsg.value = ''
  try {
    const r = await axios.get('/api/ai/health')
    if (r.data.api_key_set) {
      aiTokenMsg.value = '✅ Token works! Available models: ' + r.data.haiku + ', ' + r.data.sonnet
    } else {
      aiTokenMsg.value = '❌ Token not configured'
    }
    setTimeout(() => aiTokenMsg.value = '', 4000)
  } catch(e) {
    aiTokenMsg.value = '❌ AI service unreachable'
  } finally {
    testingAi.value = false
  }
}

onMounted(() => { loadLicense(); loadInfo(); loadSettings(); loadBackupSizes(); loadAiTokenStatus(); loadAiModels() })
onUnmounted(() => stopPolling())
</script>

<style scoped>
.sys-view { padding:1.5rem; max-width:900px; }
.view-header { margin-bottom:1.5rem; }
.view-title { font-size:1.4rem; font-weight:700; color:var(--text-main); margin:0 0 .25rem; }
.view-sub { font-size:.8rem; color:var(--text-dim); margin:0; }
.card { background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:20px; margin-bottom:16px; }
.card-hdr { display:flex; align-items:center; gap:10px; margin-bottom:16px; flex-wrap:wrap; }
.card-icon { font-size:20px; }
.card-title { font-size:14px; font-weight:700; color:var(--text-main); }
.card-sub { font-size:12px; color:var(--text-dim); margin-left:4px; }
.card-footer { display:flex; align-items:center; gap:12px; margin-top:16px; flex-wrap:wrap; }
.info-grid { display:flex; gap:12px; flex-wrap:wrap; margin-bottom:16px; }
.info-stat { background:var(--bg-input); border:1px solid var(--border); border-radius:8px; padding:12px 16px; min-width:160px; }
.is-label { font-size:10px; text-transform:uppercase; letter-spacing:.5px; color:var(--text-dim); margin-bottom:4px; }
.is-value { font-size:18px; font-weight:700; color:var(--text-main); }
.is-value.accent { color:var(--accent); }
.tables-wrap { margin-bottom:16px; }
.tables-title { font-size:10px; text-transform:uppercase; letter-spacing:.5px; color:var(--text-dim); margin-bottom:8px; }
.table-bars { display:flex; flex-direction:column; gap:6px; }
.tbl-row { display:flex; align-items:center; gap:8px; }
.tbl-name { font-size:11px; color:var(--text-sub); width:160px; flex-shrink:0; font-family:monospace; }
.tbl-bar-wrap { flex:1; background:var(--bg-input); border-radius:3px; height:6px; }
.tbl-bar { height:6px; background:var(--accent); border-radius:3px; transition:width .5s; min-width:2px; }
.tbl-size { font-size:11px; color:var(--text-dim); width:60px; text-align:right; }
.containers-wrap { border-top:1px solid var(--border); padding-top:14px; }
.container-list { display:flex; flex-direction:column; gap:6px; margin-top:8px; }
.cont-row { display:flex; align-items:center; gap:10px; font-size:12px; }
.cont-dot { font-size:10px; }
.dot-up { color:#4caf50; }
.dot-down { color:#f44336; }
.cont-name { color:var(--text-main); font-family:monospace; min-width:200px; }
.cont-status { color:var(--text-dim); font-size:11px; }
.settings-grid { display:flex; flex-direction:column; gap:12px; max-width:520px; }
.sf-row { display:flex; align-items:center; gap:12px; }
.sf-row label { min-width:160px; font-size:11px; color:var(--text-dim); text-transform:uppercase; letter-spacing:.5px; }
.sf-sel { flex:1; background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); padding:7px 10px; border-radius:6px; font-size:13px; }
.cleanup-grid { display:flex; flex-direction:column; gap:10px; }
.cu-item { background:var(--bg-input); border:1px solid var(--border); border-radius:7px; padding:12px 16px; }
.cu-check { display:flex; align-items:center; gap:8px; }
.cu-check input { accent-color:var(--accent); width:15px; height:15px; cursor:pointer; }
.cu-check label { font-size:13px; color:var(--text-main); cursor:pointer; }
.cu-detail { margin-top:8px; font-size:12px; color:var(--text-dim); display:flex; align-items:center; gap:6px; padding-left:24px; }
.cu-inp { background:var(--bg-card); border:1px solid var(--border); color:var(--text-main); padding:4px 8px; border-radius:5px; font-size:13px; width:70px; text-align:center; }
.cleanup-result { display:flex; gap:8px; flex-wrap:wrap; margin-top:8px; }
.cu-badge { background:var(--green-bg); color:var(--green); padding:3px 10px; border-radius:12px; font-size:12px; font-weight:600; }
.vacuum-desc { font-size:13px; color:var(--text-sub); line-height:1.6; margin-bottom:4px; }
.vacuum-desc code { color:var(--accent); font-family:monospace; font-size:12px; }

/* ── Backup groups ── */
.backup-groups { display:flex; flex-direction:column; gap:8px; margin-bottom:14px; }
.bg-item { display:flex; align-items:center; gap:12px; background:var(--bg-input); border:1px solid var(--border); border-radius:8px; padding:12px 16px; cursor:pointer; transition:border-color .15s, background .15s; }
.bg-item:hover { border-color:var(--accent); }
.bg-selected { border-color:var(--accent) !important; background:var(--accent-bg) !important; }
.bg-check input { accent-color:var(--accent); width:15px; height:15px; cursor:pointer; }
.bg-info { min-width:180px; }
.bg-label { font-size:13px; font-weight:600; color:var(--text-main); }
.bg-size { font-size:12px; font-weight:700; margin-top:2px; }
.size-big { color:var(--red); }
.size-med { color:var(--orange); }
.size-small { color:var(--green); }
.bg-bar-wrap { flex:1; background:var(--bg-card); border-radius:3px; height:6px; }
.bg-bar { height:6px; border-radius:3px; transition:width .5s; min-width:2px; }
.backup-total { display:flex; align-items:center; gap:10px; background:var(--bg-input); border:1px solid var(--border); border-radius:7px; padding:10px 14px; font-size:13px; flex-wrap:wrap; margin-bottom:14px; }
.bt-label { color:var(--text-dim); }
.bt-size { font-weight:700; font-size:15px; }
.bt-warn { color:var(--orange); font-size:12px; }

/* ── Backup progress ── */
.backup-progress-wrap { background:var(--bg-input); border:1px solid var(--border); border-radius:8px; padding:16px; margin-bottom:12px; }
.bp-header { display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.bp-status-icon { font-size:18px; }
.bp-filename { font-family:monospace; font-size:12px; color:var(--text-sub); flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.bp-pct { font-size:14px; font-weight:700; color:var(--accent); min-width:40px; text-align:right; }
.bp-bar-wrap { background:var(--bg-card); border-radius:4px; height:8px; margin-bottom:10px; overflow:hidden; }
.bp-bar { height:8px; border-radius:4px; transition:width .5s; min-width:4px; }
.bp-running { background:linear-gradient(90deg, var(--accent), #29b6f6); animation:pulse 1.5s ease-in-out infinite; }
.bp-done { background:#4caf50; }
.bp-error { background:var(--red); }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.7} }
.bp-details { display:flex; gap:16px; font-size:12px; color:var(--text-dim); flex-wrap:wrap; margin-bottom:12px; }
.bp-expires { color:var(--orange); font-weight:600; }
.bp-err-msg { color:var(--red); }
.bp-actions { display:flex; gap:10px; flex-wrap:wrap; align-items:center; }

/* ── Buttons ── */
.btn-refresh { background:none; border:1px solid var(--border); color:var(--text-dim); padding:5px 12px; border-radius:5px; cursor:pointer; font-size:12px; margin-left:auto; display:flex; align-items:center; gap:5px; }
.btn-refresh:hover { border-color:var(--accent); color:var(--accent); }
.btn-save { background:#0d47a1; border:none; color:#fff; padding:9px 22px; border-radius:7px; cursor:pointer; font-size:13px; font-weight:600; display:flex; align-items:center; gap:6px; }
.btn-save:hover:not(:disabled) { background:#1565c0; }
.btn-danger { background:var(--red-bg); border:1px solid var(--red); color:var(--red); padding:9px 22px; border-radius:7px; cursor:pointer; font-size:13px; font-weight:600; display:flex; align-items:center; gap:6px; }
.btn-danger:hover:not(:disabled) { background:var(--red); color:#fff; }
.btn-vacuum { background:#1a2a3a; border:1px solid var(--accent); color:var(--accent); padding:9px 22px; border-radius:7px; cursor:pointer; font-size:13px; font-weight:600; display:flex; align-items:center; gap:6px; }
.btn-vacuum:hover:not(:disabled) { background:var(--accent); color:#000; }
.btn-license { background:#1a2a3a; border:1px solid var(--accent); color:var(--accent); padding:6px 16px; border-radius:7px; cursor:pointer; font-size:12px; font-weight:600; margin-left:auto; }
.btn-license:hover { background:var(--accent); color:#000; }
.btn-backup { background:var(--green-bg); border:1px solid var(--green); color:var(--green); padding:9px 22px; border-radius:7px; cursor:pointer; font-size:13px; font-weight:600; display:flex; align-items:center; gap:6px; }
.btn-backup:hover:not(:disabled) { background:var(--green); color:#000; }
.btn-backup-start { background:#1a3a1a; border:1px solid #4caf50; color:#4caf50; padding:9px 22px; border-radius:7px; cursor:pointer; font-size:13px; font-weight:600; display:flex; align-items:center; gap:6px; }
.btn-backup-start:hover:not(:disabled) { background:#4caf50; color:#000; }
.btn-notify { background:#1a2a3a; border:1px solid var(--accent); color:var(--accent); padding:9px 18px; border-radius:7px; cursor:pointer; font-size:13px; font-weight:600; display:flex; align-items:center; gap:6px; }
.btn-notify:hover:not(:disabled) { background:var(--accent); color:#000; }
.btn-save:disabled,.btn-danger:disabled,.btn-vacuum:disabled,.btn-backup:disabled,.btn-backup-start:disabled,.btn-notify:disabled { opacity:.45; cursor:not-allowed; }
.save-msg { font-size:13px; }
.msg-ok { color:var(--green); }
.msg-err { color:var(--red); }
.overlay { position:fixed; inset:0; background:rgba(0,0,0,.7); display:flex; align-items:center; justify-content:center; z-index:200; }
.dialog { background:var(--bg-card); border:1px solid #2a2a3a; border-radius:12px; padding:32px; min-width:340px; text-align:center; }
.dialog-icon { font-size:36px; margin-bottom:12px; }
.dialog-title { font-size:16px; font-weight:700; color:var(--text-main); margin-bottom:12px; }
.dialog-msg { color:var(--text-sub); font-size:14px; margin-bottom:24px; line-height:1.6; }
.dialog-actions { display:flex; gap:12px; justify-content:center; }
.btn-cancel { background:var(--bg-input); border:1px solid var(--border); color:var(--text-sub); padding:9px 24px; border-radius:6px; cursor:pointer; }
.btn-confirm-del { background:var(--red); border:none; color:#fff; padding:9px 24px; border-radius:6px; cursor:pointer; font-weight:600; }
.action-toast { position:fixed; bottom:1.5rem; right:1.5rem; z-index:9999; padding:.65rem 1.2rem; border-radius:8px; font-size:.88rem; display:flex; align-items:center; gap:.5rem; box-shadow:0 4px 20px rgba(0,0,0,.3); pointer-events:none; }
.toast-success { background:#166534; color:#86efac; border:1px solid #22c55e55; }
.toast-error { background:#7f1d1d; color:#fca5a5; border:1px solid #ef444455; }
.toast-fade-enter-active,.toast-fade-leave-active { transition:opacity .3s,transform .3s; }
.toast-fade-enter-from,.toast-fade-leave-to { opacity:0; transform:translateY(10px); }
.spin { display:inline-block; animation:spin .8s linear infinite; }
.token-input-row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-top:10px; }
.btn-eye-ai { background:none; border:1px solid var(--border); border-radius:6px; padding:7px 10px; cursor:pointer; font-size:14px; }
.ai-status-badge { font-size:0.72rem; padding:2px 8px; border-radius:12px; font-weight:600; margin-left:auto; }
.ai-model-row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-top:14px; padding-top:14px; border-top:1px solid var(--border); }
.ai-model-row label { font-size:13px; color:var(--text-sub); }
.ai-model-desc { font-size:12px; color:var(--text-sub); }
@keyframes spin { to { transform:rotate(360deg); } }
</style>

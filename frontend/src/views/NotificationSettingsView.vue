<template>
  <div>
    <div class="page-header">
      <span class="page-title">🔔 Notification Settings</span>
      <span class="save-status" v-if="saveMsg" :class="saveMsgOk?'msg-ok':'msg-err'">{{ saveMsg }}</span>
    </div>

    <!-- EMAIL -->
    <div class="card">
      <div class="card-header">
        <span class="card-icon">📧</span>
        <span class="card-title">Email (SMTP)</span>
        <label class="toggle">
          <input type="checkbox" v-model="cfg.email_enabled" true-value="true" false-value="false"/>
          <span class="toggle-slider"></span>
        </label>
      </div>
      <div class="settings-grid" v-if="cfg.email_enabled==='true'">
        <div class="sf-row"><label>SMTP server</label><input v-model="cfg.email_host" class="sf-inp" placeholder="smtp.gmail.com"/></div>
        <div class="sf-row"><label>Port</label><input v-model="cfg.email_port" class="sf-inp" placeholder="587"/></div>
        <div class="sf-row"><label>Username</label><input v-model="cfg.email_user" class="sf-inp" placeholder="user@gmail.com"/></div>
        <div class="sf-row"><label>Password</label><input v-model="emailPass" class="sf-inp" type="password" placeholder="enter new password (leave blank to keep current)"/></div>
        <div class="sf-row"><label>Sender</label><input v-model="cfg.email_from" class="sf-inp" placeholder="netmon@domain.com"/></div>
        <div class="sf-row"><label>Recipient</label><input v-model="cfg.email_to" class="sf-inp" placeholder="admin@domain.com"/></div>
        <div class="sf-actions">
          <button class="btn-test" @click="test('email')" :disabled="testing==='email'">
            <span v-if="testing==='email'" class="spin">↻</span> 🧪 Test Email
          </button>
          <span v-if="testResult.email" :class="testResult.email==='ok'?'test-ok':'test-err'">
            {{ testResult.email==='ok' ? '✅ Email sent!' : '❌ Error!' }}
          </span>
        </div>
      </div>
    </div>

    <!-- TELEGRAM -->
    <div class="card">
      <div class="card-header">
        <span class="card-icon">📱</span>
        <span class="card-title">Telegram Bot</span>
        <label class="toggle">
          <input type="checkbox" v-model="cfg.telegram_enabled" true-value="true" false-value="false"/>
          <span class="toggle-slider"></span>
        </label>
      </div>
      <div class="settings-grid" v-if="cfg.telegram_enabled==='true'">
        <div class="sf-row">
          <label>Bot Token</label>
          <input v-model="telegramToken" class="sf-inp" placeholder="enter new token (leave blank to keep current)"/>
        </div>
        <div class="sf-row">
          <label>Chat ID</label>
          <input v-model="cfg.telegram_chat_id" class="sf-inp" placeholder="-1001234567890"/>
        </div>
        <div class="hint">
          <div class="hint-title">📋 Telegram setup instructions:</div>
          <div class="hint-steps">
            <div class="hint-step"><span class="step-num">1</span> Open Telegram → find <code>@BotFather</code> → send <code>/newbot</code></div>
            <div class="hint-step"><span class="step-num">2</span> Enter bot name e.g. <code>NetSNMPMon Alerts</code></div>
            <div class="hint-step"><span class="step-num">3</span> Enter username e.g. <code>NetSNMPMonBot</code> (must be unique)</div>
            <div class="hint-step"><span class="step-num">4</span> You will receive a <b>Bot Token</b> – copy it here</div>
            <div class="hint-step"><span class="step-num">5</span> Find <code>@userinfobot</code> → send <code>/start</code> → you will get your <b>Chat ID</b></div>
            <div class="hint-step"><span class="step-num">6</span> Enter both values → Save → Test 🧪</div>
          </div>
        </div>
        <div class="sf-actions">
          <button class="btn-test" @click="test('telegram')" :disabled="testing==='telegram'">
            <span v-if="testing==='telegram'" class="spin">↻</span> 🧪 Test Telegram
          </button>
          <span v-if="testResult.telegram" :class="testResult.telegram==='ok'?'test-ok':'test-err'">
            {{ testResult.telegram==='ok' ? '✅ Message sent!' : '❌ Error!' }}
          </span>
        </div>
      </div>
    </div>

    <!-- WEBHOOK -->
    <div class="card">
      <div class="card-header">
        <span class="card-icon">🔗</span>
        <span class="card-title">Webhook (Slack / Teams / Discord)</span>
        <label class="toggle">
          <input type="checkbox" v-model="cfg.webhook_enabled" true-value="true" false-value="false"/>
          <span class="toggle-slider"></span>
        </label>
      </div>
      <div class="settings-grid" v-if="cfg.webhook_enabled==='true'">
        <div class="sf-row">
          <label>Webhook URL</label>
          <input v-model="cfg.webhook_url" class="sf-inp" placeholder="https://hooks.slack.com/..."/>
        </div>
        <div class="sf-row">
          <label>Type</label>
          <select v-model="cfg.webhook_type" class="sf-inp">
            <option value="generic">Generic JSON</option>
            <option value="slack">Slack</option>
            <option value="teams">Microsoft Teams</option>
            <option value="discord">Discord</option>
          </select>
        </div>
        <div class="sf-actions">
          <button class="btn-test" @click="test('webhook')" :disabled="testing==='webhook'">
            <span v-if="testing==='webhook'" class="spin">↻</span> 🧪 Test Webhook
          </button>
          <span v-if="testResult.webhook" :class="testResult.webhook==='ok'?'test-ok':'test-err'">
            {{ testResult.webhook==='ok' ? '✅ Webhook sent!' : '❌ Error!' }}
          </span>
        </div>
      </div>
    </div>

    <!-- COOLDOWN -->
    <div class="card">
      <div class="card-header">
        <span class="card-icon">⏱️</span>
        <span class="card-title">Cooldown settings</span>
      </div>
      <div class="settings-grid">
        <div class="sf-row">
          <label>Cooldown period</label>
          <select v-model="cooldown" class="sf-inp">
            <option value="300">5 minutes</option>
            <option value="900">15 minutes</option>
            <option value="1800">30 minutes (default)</option>
            <option value="3600">1 hour</option>
            <option value="7200">2 hours</option>
          </select>
        </div>
        <div class="hint">💡 Minimum time between repeated notifications for the same device/alert.</div>
      </div>
    </div>

    <!-- NOTIFICATION LOG -->
    <div class="card">
      <div class="card-header">
        <span class="card-icon">📋</span>
        <span class="card-title">Recent notifications</span>
        <button class="btn-refresh" @click="loadLog">↻ Refresh</button>
      </div>
      <table v-if="notifyLog.length > 0">
        <thead>
          <tr><th>Time</th><th>Device</th><th>Alert</th><th>Channel</th><th>Status</th></tr>
        </thead>
        <tbody>
          <tr v-for="l in notifyLog" :key="l.id">
            <td class="dim">{{ fmtTime(l.sent_at) }}</td>
            <td>{{ l.device_id }}</td>
            <td><code>{{ l.alert_type }}</code></td>
            <td><span class="ch-badge" :class="'ch-'+l.channel">{{ l.channel }}</span></td>
            <td><span :class="l.success?'s-ok':'s-err'">{{ l.success ? '✅ OK' : '❌ Fail' }}</span></td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty-log">No notifications yet</div>
    </div>

    <!-- SAVE -->
    <div class="save-bar">
      <button class="btn-save" @click="save" :disabled="saving">
        <span v-if="saving" class="spin">↻</span>
        💾 Save settings
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'

const cfg        = ref({})
const cooldown   = ref('1800')
const saving     = ref(false)
// Ločeni ref za občutljive podatke (gesla/tokeni)
const emailPass     = ref('')
const telegramToken = ref('')
const saveMsg    = ref('')
const saveMsgOk  = ref(true)
const testing    = ref('')
const testResult = ref({})
const notifyLog  = ref([])

const load = async () => {
  try {
    const r = await axios.get('/api/notify/config')
    cfg.value = r.data
    cooldown.value = r.data.cooldown || '1800'
  } catch(e) { console.error(e) }
}

const loadLog = async () => {
  try {
    const r = await axios.get('/api/notify/log')
    notifyLog.value = r.data
  } catch {}
}

const save = async () => {
  saving.value = true
  saveMsg.value = ''
  try {
    const payload = {}
    for (const [k, v] of Object.entries(cfg.value)) {
      if (v !== '***') payload[k] = v
    }
    payload.cooldown = cooldown.value
    if (emailPass.value)     payload.email_pass = emailPass.value
    if (telegramToken.value) payload.telegram_token = telegramToken.value
    await axios.put('/api/notify/config', payload)
    saveMsg.value = '✅ Saved!'
    saveMsgOk.value = true
  } catch(e) {
    saveMsg.value = '❌ Error: ' + e.message
    saveMsgOk.value = false
  } finally {
    saving.value = false
    setTimeout(() => saveMsg.value = '', 3000)
  }
}

const test = async (channel) => {
  testing.value = channel
  testResult.value[channel] = ''
  try {
    const r = await axios.get(`/api/notify/test/${channel}`)
    testResult.value[channel] = r.data.success ? 'ok' : 'fail'
  } catch {
    testResult.value[channel] = 'fail'
  } finally {
    testing.value = ''
  }
}

const fmtTime = (t) => {
  if (!t) return '—'
  return new Date(t).toLocaleString('en-GB')
}

onMounted(() => { load(); loadLog() })
</script>

<style scoped>
.page-header { display:flex; align-items:center; gap:16px; margin-bottom:20px; }
.page-title  { font-size:18px; font-weight:700; color:var(--text-main); }
.msg-ok { color:#4caf50; font-size:13px; }
.msg-err{ color:#f44336; font-size:13px; }
.card { background:var(--bg-card); border:1px solid var(--border); border-radius:12px; padding:20px; margin-bottom:16px; }
.card-header { display:flex; align-items:center; gap:12px; margin-bottom:16px; }
.card-icon  { font-size:20px; }
.card-title { font-size:14px; font-weight:600; color:var(--text-main); flex:1; }
.settings-grid { display:flex; flex-direction:column; gap:12px; max-width:560px; }
.sf-row  { display:flex; align-items:center; gap:12px; }
.sf-row label { min-width:130px; font-size:11px; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.5px; }
.sf-inp  { flex:1; background:#0a0d14; border:1px solid #252838; color:#ddd; padding:8px 12px; border-radius:6px; font-size:13px; }
.sf-actions { display:flex; align-items:center; gap:12px; margin-top:4px; }
.btn-test { background:#1a2a3a; border:1px solid #4fc3f7; color:#4fc3f7; padding:7px 16px; border-radius:6px; cursor:pointer; font-size:12px; }
.btn-test:disabled { opacity:0.4; cursor:not-allowed; }
.test-ok  { color:#4caf50; font-size:13px; }
.test-err { color:#f44336; font-size:13px; }
.hint { font-size:12px; color:var(--text-dim); background:#12151f; padding:12px 16px; border-radius:6px; line-height:1.8; }
.hint-title { font-weight:600; color:var(--text-sub); margin-bottom:8px; font-size:13px; }
.hint-steps { display:flex; flex-direction:column; gap:6px; }
.hint-step  { display:flex; align-items:flex-start; gap:10px; }
.step-num   { background:#0d47a1; color:#fff; border-radius:50%; width:20px; height:20px;
              display:flex; align-items:center; justify-content:center; font-size:10px;
              font-weight:700; flex-shrink:0; margin-top:1px; }
.hint code  { background:#1a1d27; padding:1px 6px; border-radius:3px; color:#4fc3f7; font-size:11px; }
.toggle { position:relative; display:inline-block; width:44px; height:24px; margin-left:auto; }
.toggle input { opacity:0; width:0; height:0; }
.toggle-slider { position:absolute; cursor:pointer; inset:0; background:#2a2d3a; border-radius:24px; transition:.3s; }
.toggle-slider:before { position:absolute; content:""; height:18px; width:18px; left:3px; bottom:3px; background:#666; border-radius:50%; transition:.3s; }
input:checked + .toggle-slider { background:#0d47a1; }
input:checked + .toggle-slider:before { transform:translateX(20px); background:#4fc3f7; }
table { width:100%; border-collapse:collapse; font-size:12px; }
th { text-align:left; padding:6px 10px; color:var(--text-dim); font-size:10px; text-transform:uppercase; border-bottom:1px solid var(--border); }
td { padding:7px 10px; border-bottom:1px solid #12151f; }
.dim { color:var(--text-dim); }
code { color:var(--accent); font-family:monospace; font-size:11px; }
.ch-badge { padding:2px 8px; border-radius:4px; font-size:10px; font-weight:600; text-transform:uppercase; }
.ch-email    { background:#0a1a2e; color:#4fc3f7; }
.ch-telegram { background:#0a2a3a; color:#29b6f6; }
.ch-webhook  { background:#1a0a2e; color:#ce93d8; }
.s-ok  { color:#4caf50; }
.s-err { color:#f44336; }
.empty-log { color:var(--text-dim); text-align:center; padding:20px; font-size:13px; }
.btn-refresh { background:none; border:1px solid var(--border); color:var(--text-dim); padding:4px 10px; border-radius:4px; cursor:pointer; font-size:12px; margin-left:auto; }
.save-bar { display:flex; justify-content:flex-end; margin-top:8px; }
.btn-save { background:#0d47a1; border:none; color:#fff; padding:10px 28px; border-radius:8px; cursor:pointer; font-size:14px; font-weight:600; }
.btn-save:hover { background:#1565c0; }
.btn-save:disabled { opacity:0.4; }
.spin { display:inline-block; animation:spin 0.7s linear infinite; }
@keyframes spin { to { transform:rotate(360deg); } }
</style>

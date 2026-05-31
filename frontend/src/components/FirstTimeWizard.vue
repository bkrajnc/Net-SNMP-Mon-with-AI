<template>
  <div class="ftw-overlay">
    <div class="ftw-modal">

      <!-- Header -->
      <div class="ftw-header">
        <span class="ftw-logo">📡</span>
        <div>
          <h2 class="ftw-title">Welcome to Net-SNMPMon</h2>
          <p class="ftw-sub">Let's get your network monitoring up and running</p>
        </div>
      </div>

      <!-- Step indicators -->
      <div class="ftw-steps">
        <div v-for="(s, i) in steps" :key="i"
             class="ftw-step" :class="{ active: step === i, done: step > i }">
          <div class="ftw-step-dot">{{ step > i ? '✓' : i + 1 }}</div>
          <span>{{ s.label }}</span>
        </div>
      </div>

      <!-- ══ STEP 0: Welcome ══ -->
      <div v-if="step === 0" class="ftw-body">
        <div class="ftw-welcome">
          <div class="welcome-icon">🚀</div>
          <h3>No devices configured yet</h3>
          <p>This wizard will guide you through the initial setup of Net-SNMPMon.</p>
          <div class="feature-list">
            <div class="feature-item"><span class="fi-icon">📊</span><span>SNMP polling — collect metrics from network devices</span></div>
            <div class="feature-item"><span class="fi-icon">📋</span><span>Syslog server — receive logs from routers, switches, APs</span></div>
            <div class="feature-item"><span class="fi-icon">🔔</span><span>Alerts — get notified when thresholds are exceeded</span></div>
            <div class="feature-item"><span class="fi-icon">🤖</span><span>AI analysis — automatic device identification and recommendations</span></div>
          </div>
        </div>
      </div>

      <!-- ══ STEP 1: Add device ══ -->
      <div v-else-if="step === 1" class="ftw-body">
        <h3 class="step-title">🖥️ Add your first device</h3>
        <p class="step-desc">Enter the basic information for your first network device.</p>

        <div class="form-grid">
          <div class="form-row">
            <label>Device name <span class="req">*</span></label>
            <input v-model="form.name" placeholder="e.g. Core-Switch-01" class="f-inp" />
          </div>
          <div class="form-row" v-if="form.monitor_type !== 'http'">
            <label>IP Address <span class="req">*</span></label>
            <input v-model="form.ip" placeholder="e.g. 192.168.1.1" class="f-inp" />
          </div>
          <div class="form-row">
            <label>Monitor type <span class="req">*</span></label>
            <select v-model="form.monitor_type" class="f-inp">
              <option value="snmp">SNMP</option>
              <option value="ping">ICMP (ping only)</option>
              <option value="http">HTTP/HTTPS</option>
            </select>
          </div>
          <div v-if="form.monitor_type === 'snmp'" class="form-row">
            <label>SNMP Version</label>
            <select v-model="form.snmp_version" class="f-inp">
              <option value="2c">SNMPv2c</option>
              <option value="1">SNMPv1</option>
              <option value="3">SNMPv3</option>
            </select>
          </div>
          <div v-if="form.monitor_type === 'snmp'" class="form-row">
            <label>SNMP Community</label>
            <input v-model="form.community" placeholder="public" class="f-inp" />
          </div>
          <div v-if="form.monitor_type === 'http'" class="form-row">
            <label>URL <span class="req">*</span></label>
            <input v-model="form.url" placeholder="https://192.168.1.1" class="f-inp" />
          </div>
          <div class="form-row">
            <label>Device type</label>
            <select v-model="form.device_type" class="f-inp">
              <option value="">— select —</option>
              <option value="router">Router</option>
              <option value="switch">Switch (L2)</option>
              <option value="switch-l3">Switch (L3)</option>
              <option value="firewall">Firewall</option>
              <option value="ap">Access Point</option>
              <option value="server">Server</option>
              <option value="ups">UPS</option>
              <option value="other">Other</option>
            </select>
          </div>
          <div class="form-row">
            <label>Location (optional)</label>
            <input v-model="form.location" placeholder="e.g. Server Room" class="f-inp" />
          </div>
        </div>

        <div v-if="addError" class="ftw-error">❌ {{ addError }}</div>
      </div>

      <!-- ══ STEP 2: Test connection ══ -->
      <div v-else-if="step === 2" class="ftw-body">
        <h3 class="step-title">🔌 Testing SNMP connection</h3>
        <p class="step-desc">Verifying connectivity to <strong>{{ form.ip }}</strong>...</p>

        <div class="test-result" v-if="testStatus === 'testing'">
          <span class="spin">↻</span> Testing SNMP connection...
        </div>
        <div class="test-result test-ok" v-else-if="testStatus === 'ok'">
          <span>✅ SNMP connection successful!</span>
          <div class="test-details" v-if="testData">
            <div v-if="testData.sys_name"><strong>System Name:</strong> {{ testData.sys_name }}</div>
            <div v-if="testData.sys_descr"><strong>Description:</strong> {{ testData.sys_descr }}</div>
          </div>
        </div>
        <div class="test-result test-fail" v-else-if="testStatus === 'fail'">
          <span>❌ SNMP connection failed</span>
          <p class="test-fail-hint" v-if="form.monitor_type === 'snmp'">Check that SNMP is enabled on the device and community string is correct.</p>
          <p class="test-fail-hint" v-if="form.monitor_type === 'ping'">Check that the device is reachable and ICMP is not blocked by a firewall.</p>
          <p class="test-fail-hint" v-if="form.monitor_type === 'http'">Check that the URL is correct and the service is running.</p>
          <button class="btn-retry" @click="testConnection">↻ Retry</button>
        </div>
        <div class="test-result test-skip" v-else-if="testStatus === 'skipped'">
          <span>⚠️ Connection test skipped</span>
          <p class="test-fail-hint">The device will be added but SNMP may not be reachable.</p>
        </div>
      </div>

      <!-- ══ STEP 3: Done ══ -->
      <div v-else-if="step === 3" class="ftw-body">
        <div class="ftw-done">
          <div class="done-icon">🎉</div>
          <h3>Setup complete!</h3>
          <p>Your first device <strong>{{ form.name }}</strong> has been added successfully.</p>
          <div class="next-steps">
            <div class="next-title">What's next?</div>
            <div class="next-item" @click="goTo('/devices')">
              <span class="ni-icon">🖥️</span>
              <div><strong>Devices</strong><br><span>Add more devices or configure SNMP OIDs</span></div>
              <span class="ni-arrow">→</span>
            </div>
            <div class="next-item" @click="goTo('/syslog')">
              <span class="ni-icon">📋</span>
              <div><strong>Syslog setup</strong><br><span>Configure devices to send logs to this server</span></div>
              <span class="ni-arrow">→</span>
            </div>
            <div class="next-item" @click="goTo('/alerts')">
              <span class="ni-icon">🔔</span>
              <div><strong>Alerts</strong><br><span>Set up thresholds and notification channels</span></div>
              <span class="ni-arrow">→</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Footer -->
      <div class="ftw-footer">
        <button v-if="step === 0" class="btn-skip" @click="$emit('skip')">Skip setup</button>
        <button v-if="step > 0 && step < 3" class="btn-back" @click="step--">← Back</button>
        <div class="ftw-footer-right">
          <button v-if="step === 0" class="btn-next" @click="step++">Get started →</button>
          <button v-if="step === 1" class="btn-next" @click="submitDevice" :disabled="!canSubmit || saving">
            <span v-if="saving" class="spin">↻</span>
            {{ saving ? 'Adding...' : 'Add device →' }}
          </button>
          <button v-if="step === 2 && testStatus === 'testing'" class="btn-next" disabled>Testing...</button>
          <button v-if="step === 2 && testStatus === 'ok'" class="btn-next" @click="step++">Continue →</button>
          <button v-if="step === 2 && testStatus === 'fail'" class="btn-skip" @click="skipTest">Skip test →</button>
          <button v-if="step === 3" class="btn-finish" @click="$emit('done')">Go to dashboard ✓</button>
        </div>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const emit = defineEmits(['done', 'skip'])
const router = useRouter()

const step = ref(0)
const saving = ref(false)
const addError = ref('')
const testStatus = ref('') // testing | ok | fail | skipped
const testData = ref(null)
const addedDeviceId = ref(null)

const steps = [
  { label: 'Welcome' },
  { label: 'Add device' },
  { label: 'Test connection' },
  { label: 'Done' },
]

const form = ref({
  name: '',
  ip: '',
  monitor_type: 'snmp',
  snmp_version: '2c',
  community: 'public',
  url: '',
  device_type: '',
  location: '',
})

const canSubmit = computed(() =>
  form.value.name.trim() && (form.value.monitor_type === 'http' ? form.value.url.trim() : form.value.ip.trim())
)

async function submitDevice() {
  saving.value = true
  addError.value = ''
  try {
    const res = await axios.post('/api/devices', {
      name: form.value.name,
      ip_address: form.value.monitor_type === 'http' ? '0.0.0.1' : form.value.ip,
      monitor_type: form.value.monitor_type,
      snmp_version: form.value.monitor_type === 'snmp' ? form.value.snmp_version : null,
      snmp_community: form.value.monitor_type === 'snmp' ? form.value.community : null,
      url: form.value.monitor_type === 'http' ? form.value.url : null,
      device_type: form.value.device_type || null,
      location: form.value.location || null,
      enabled: true,
    })
    addedDeviceId.value = res.data.id
    step.value++
    testConnection()
  } catch(e) {
    addError.value = e.response?.data?.detail || e.message
  } finally {
    saving.value = false
  }
}

async function testConnection() {
  testStatus.value = 'testing'
  testData.value = null
  try {
    if (form.value.monitor_type === 'snmp') {
      const res = await axios.post('/api/devices/test-snmp', {
        ip: form.value.ip,
        community: form.value.community,
        version: form.value.snmp_version,
      })
      testData.value = res.data
    } else if (form.value.monitor_type === 'ping') {
      await axios.post('/api/devices/test-ping', { ip: form.value.ip })
    } else if (form.value.monitor_type === 'http') {
      await axios.post('/api/devices/test-http', { url: form.value.url || form.value.ip })
    }
    testStatus.value = 'ok'
  } catch(e) {
    testStatus.value = 'fail'
  }
}

function skipTest() {
  testStatus.value = 'skipped'
  step.value++
}

function goTo(path) {
  emit('done')
  router.push(path)
}
</script>

<style scoped>
.ftw-overlay {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.85);
  backdrop-filter: blur(6px);
  z-index: 1000;
  display: flex; align-items: center; justify-content: center;
  padding: 1rem;
}
.ftw-modal {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 16px;
  width: 100%; max-width: 600px;
  max-height: 90vh;
  display: flex; flex-direction: column;
  box-shadow: 0 32px 80px rgba(0,0,0,0.6);
  overflow: hidden;
}
.ftw-header {
  display: flex; align-items: center; gap: 1rem;
  padding: 1.5rem;
  background: linear-gradient(135deg, var(--bg-nav), var(--bg-input));
  border-bottom: 1px solid var(--border);
}
.ftw-logo { font-size: 2.5rem; }
.ftw-title { font-size: 1.2rem; font-weight: 800; color: var(--text-main); margin: 0; }
.ftw-sub { font-size: 0.82rem; color: var(--text-dim); margin: 0; }

.ftw-steps {
  display: flex;
  border-bottom: 1px solid var(--border);
  background: var(--bg-input);
}
.ftw-step {
  flex: 1; display: flex; align-items: center; justify-content: center; gap: 0.4rem;
  padding: 0.65rem 0.5rem;
  font-size: 0.75rem; color: var(--text-dim);
  border-right: 1px solid var(--border);
  transition: all 0.15s;
}
.ftw-step:last-child { border-right: none; }
.ftw-step.active { background: var(--accent-bg); color: var(--accent); font-weight: 700; }
.ftw-step.done { color: #4caf50; }
.ftw-step-dot {
  width: 20px; height: 20px; border-radius: 50%;
  background: var(--bg-card); border: 1px solid var(--border);
  display: flex; align-items: center; justify-content: center;
  font-size: 0.65rem; font-weight: 700; flex-shrink: 0;
}
.ftw-step.active .ftw-step-dot { background: var(--accent); color: #000; border-color: var(--accent); }
.ftw-step.done .ftw-step-dot { background: #4caf50; color: #000; border-color: #4caf50; }

.ftw-body {
  flex: 1; overflow-y: auto;
  padding: 1.5rem;
  display: flex; flex-direction: column; gap: 1rem;
}
.step-title { font-size: 1rem; font-weight: 700; color: var(--text-main); margin: 0; }
.step-desc { font-size: 0.85rem; color: var(--text-dim); margin: 0; }

/* Welcome */
.ftw-welcome { text-align: center; padding: 0.5rem 0; }
.welcome-icon { font-size: 3rem; margin-bottom: 0.5rem; }
.ftw-welcome h3 { font-size: 1.1rem; color: var(--text-main); margin: 0 0 0.5rem; }
.ftw-welcome p { font-size: 0.88rem; color: var(--text-dim); margin: 0 0 1.5rem; }
.feature-list { display: flex; flex-direction: column; gap: 0.6rem; text-align: left; }
.feature-item { display: flex; align-items: center; gap: 0.75rem; padding: 0.6rem 0.75rem; background: var(--bg-input); border-radius: 8px; font-size: 0.85rem; color: var(--text-sub); }
.fi-icon { font-size: 1.2rem; flex-shrink: 0; }

/* Form */
.form-grid { display: flex; flex-direction: column; gap: 0.75rem; }
.form-row { display: flex; flex-direction: column; gap: 0.3rem; }
.form-row label { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-dim); }
.f-inp { background: var(--bg-input); border: 1px solid var(--border); color: var(--text-main); border-radius: 7px; padding: 8px 12px; font-size: 13px; width: 100%; box-sizing: border-box; }
.f-inp:focus { outline: none; border-color: var(--accent); }
.req { color: var(--red); }
.ftw-error { background: rgba(244,67,54,0.1); border: 1px solid rgba(244,67,54,0.3); color: #f44336; padding: 0.75rem; border-radius: 6px; font-size: 0.85rem; }

/* Test */
.test-result { display: flex; flex-direction: column; align-items: center; gap: 0.75rem; padding: 2rem; text-align: center; font-size: 0.95rem; color: var(--text-sub); background: var(--bg-input); border-radius: 10px; }
.test-ok { color: #4caf50; }
.test-fail { color: #f44336; }
.test-skip { color: var(--orange); }
.test-details { font-size: 0.82rem; color: var(--text-dim); text-align: left; background: var(--bg-card); padding: 0.5rem 0.75rem; border-radius: 6px; width: 100%; }
.test-fail-hint { font-size: 0.82rem; color: var(--text-dim); margin: 0; }
.btn-retry { background: var(--bg-card); border: 1px solid var(--border); color: var(--text-sub); padding: 6px 14px; border-radius: 6px; cursor: pointer; font-size: 12px; }

/* Done */
.ftw-done { text-align: center; }
.done-icon { font-size: 3.5rem; margin-bottom: 0.5rem; }
.ftw-done h3 { font-size: 1.2rem; color: var(--text-main); margin: 0 0 0.5rem; }
.ftw-done p { font-size: 0.88rem; color: var(--text-dim); margin: 0 0 1.5rem; }
.next-steps { display: flex; flex-direction: column; gap: 0.5rem; text-align: left; }
.next-title { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-dim); margin-bottom: 0.25rem; }
.next-item { display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; background: var(--bg-input); border-radius: 8px; cursor: pointer; border: 1px solid transparent; transition: border-color 0.15s; }
.next-item:hover { border-color: var(--accent); }
.ni-icon { font-size: 1.3rem; flex-shrink: 0; }
.next-item div { flex: 1; font-size: 0.85rem; color: var(--text-sub); }
.next-item strong { color: var(--text-main); }
.ni-arrow { color: var(--accent); font-size: 1rem; }

/* Footer */
.ftw-footer {
  display: flex; align-items: center; justify-content: space-between;
  padding: 1rem 1.5rem;
  border-top: 1px solid var(--border);
  background: var(--bg-nav);
}
.ftw-footer-right { display: flex; gap: 0.5rem; margin-left: auto; }
.btn-skip { background: none; border: none; color: var(--text-dim); font-size: 0.82rem; cursor: pointer; padding: 8px 12px; }
.btn-skip:hover { color: var(--text-sub); }
.btn-back { background: var(--bg-input); border: 1px solid var(--border); color: var(--text-sub); padding: 8px 16px; border-radius: 7px; cursor: pointer; font-size: 13px; }
.btn-next { background: var(--accent-bg); border: 1px solid var(--accent); color: var(--accent); padding: 8px 20px; border-radius: 7px; cursor: pointer; font-size: 13px; font-weight: 600; display: flex; align-items: center; gap: 0.4rem; }
.btn-next:hover:not(:disabled) { background: var(--accent); color: #000; }
.btn-next:disabled { opacity: 0.4; cursor: not-allowed; }
.btn-finish { background: #4caf50; border: none; color: #000; padding: 8px 20px; border-radius: 7px; cursor: pointer; font-size: 13px; font-weight: 700; }
.btn-finish:hover { filter: brightness(1.1); }

.spin { display: inline-block; animation: spin 0.8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>

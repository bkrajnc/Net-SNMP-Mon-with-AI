<template>
  <div class="license-backdrop" @click.self="closable && $emit('close')">
    <div class="license-modal">
      <div class="license-header">
        <i class="ti ti-license"></i>
        <h2>{{ closable ? 'Change License' : 'License Activation Required' }}</h2>
        <button v-if="closable" class="license-close" @click="$emit('close')">
          <i class="ti ti-x"></i>
        </button>
      </div>

      <div class="license-body">
        <p class="license-intro">
          Net-SNMPMon needs an active license key to run. Licenses are free —
          get yours at
          <a href="https://netsnmpmon.com" target="_blank" rel="noopener noreferrer">netsnmpmon.com</a>.
        </p>

        <div class="form-group">
          <label>License Key</label>
          <input
            v-model="licenseKey"
            type="text"
            class="form-input mono"
            placeholder="NSMM-XXXX-XXXX-XXXX-XXXX-XXXXXXXX"
            autocomplete="off"
            autocapitalize="characters"
            spellcheck="false"
            :disabled="loading"
            @keyup.enter="activate"
          />
        </div>

        <div v-if="message" :class="['license-msg', messageType]">
          <i :class="['ti', messageType === 'success' ? 'ti-circle-check' : 'ti-alert-circle']"></i>
          {{ message }}
        </div>
      </div>

      <div class="license-footer">
        <button class="btn btn-primary" :disabled="loading || !licenseKey.trim()" @click="activate">
          <i v-if="loading" class="ti ti-loader-2 spin"></i>
          <i v-else class="ti ti-key"></i>
          {{ loading ? 'Activating…' : 'Activate' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import axios from 'axios'

const props = defineProps({
  token: { type: String, required: true },
  closable: { type: Boolean, default: false }
})
const emit = defineEmits(['licensed', 'close'])

const licenseKey = ref('')
const loading = ref(false)
const message = ref('')
const messageType = ref('') // 'success' | 'error'

async function activate() {
  const key = licenseKey.value.trim()
  if (!key) return
  loading.value = true
  message.value = ''
  try {
    const r = await axios.post('/api/license/activate', { license_key: key }, {
      headers: { Authorization: `Bearer ${props.token}` }
    })
    if (r.data.valid) {
      messageType.value = 'success'
      message.value = r.data.message || 'License activated successfully.'
      setTimeout(() => emit('licensed'), 600)
    } else {
      messageType.value = 'error'
      message.value = r.data.message || 'Invalid license key.'
    }
  } catch (e) {
    messageType.value = 'error'
    message.value = e.response?.data?.detail || 'Could not reach the license server.'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.license-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.7);
  backdrop-filter: blur(4px);
  z-index: 10000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
}
.license-modal {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 12px;
  width: 100%;
  max-width: 460px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
}
.license-header {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 1.1rem 1.4rem;
  border-bottom: 1px solid var(--border);
}
.license-header i {
  font-size: 1.3rem;
  color: var(--accent);
}
.license-header h2 {
  font-size: 1.05rem;
  font-weight: 700;
  margin: 0;
  color: var(--text-main);
  flex: 1;
}
.license-close {
  background: none;
  border: none;
  color: var(--text-dim);
  font-size: 1.1rem;
  cursor: pointer;
  padding: 0.2rem;
  line-height: 1;
}
.license-close:hover { color: var(--text-main); }
.license-body {
  padding: 1.25rem 1.4rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.license-intro {
  font-size: 0.88rem;
  color: var(--text-sub);
  line-height: 1.5;
}
.license-intro a {
  color: var(--accent);
  text-decoration: none;
  font-weight: 600;
}
.license-intro a:hover { text-decoration: underline; }

.form-group { display: flex; flex-direction: column; gap: 0.35rem; }
.form-group label {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-sub);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.form-input {
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 7px;
  color: var(--text-main);
  padding: 0.55rem 0.85rem;
  font-size: 0.9rem;
  outline: none;
  transition: border-color 0.15s;
  width: 100%;
  box-sizing: border-box;
}
.form-input:focus { border-color: var(--accent); }
.form-input:disabled { opacity: 0.5; cursor: not-allowed; }
.mono { font-family: monospace; letter-spacing: 0.03em; }

.license-msg {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  border-radius: 8px;
  padding: 0.6rem 0.85rem;
  font-size: 0.85rem;
}
.license-msg.success { background: var(--green-bg); color: var(--green); }
.license-msg.error   { background: var(--red-bg);   color: var(--red); }

.license-footer {
  display: flex;
  justify-content: flex-end;
  padding: 1rem 1.4rem;
  border-top: 1px solid var(--border);
}

.btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.5rem 1.1rem;
  border-radius: 7px;
  border: none;
  cursor: pointer;
  font-size: 0.88rem;
  font-weight: 600;
  transition: opacity 0.15s, filter 0.15s;
}
.btn:disabled { opacity: 0.55; cursor: not-allowed; }
.btn-primary { background: var(--accent); color: #0a1929; }
.btn-primary:hover:not(:disabled) { filter: brightness(1.1); }

@keyframes spin { to { transform: rotate(360deg); } }
.spin { animation: spin 0.8s linear infinite; }
</style>

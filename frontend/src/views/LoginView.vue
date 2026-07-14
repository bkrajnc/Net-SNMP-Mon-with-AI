<template>
  <div class="login-wrap">
    <div class="login-card">

      <!-- Logo -->
      <div class="login-logo">
        <img src="/logo.svg" alt="Net-SNMPMon" class="logo-img" />
      </div>

      <h2 class="login-title">System Login</h2>

      <form @submit.prevent="doLogin" class="login-form">
        <div class="field">
          <label>Username</label>
          <div class="input-wrap">
            <i class="ti ti-user field-icon"></i>
            <input v-model="username" type="text" placeholder="admin" autocomplete="username" required />
          </div>
        </div>

        <div class="field">
          <label>Password</label>
          <div class="input-wrap">
            <i class="ti ti-lock field-icon"></i>
            <input v-model="password" :type="showPwd ? 'text' : 'password'" placeholder="••••••••" autocomplete="current-password" required />
            <i :class="['ti', showPwd ? 'ti-eye-off' : 'ti-eye', 'pwd-toggle']" @click="showPwd=!showPwd"></i>
          </div>
        </div>

        <div v-if="error" class="login-error">
          <i class="ti ti-alert-circle"></i> {{ error }}
        </div>

        <button type="submit" class="login-btn" :disabled="loading">
          <i v-if="loading" class="ti ti-loader-2 spin"></i>
          <i v-else class="ti ti-login"></i>
          {{ loading ? 'Signing in...' : 'Sign in' }}
        </button>
      </form>

      <div class="login-footer">Net-SNMPMon · Network Monitoring System</div>
    </div>

    <LicenseModal v-if="showLicenseModal" :token="authToken" @licensed="onLicensed" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import LicenseModal from '../components/LicenseModal.vue'

const router = useRouter()
const username = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)
const showPwd = ref(false)
const showLicenseModal = ref(false)
const authToken = ref('')

const doLogin = async () => {
  error.value = ''
  loading.value = true
  try {
    const params = new URLSearchParams()
    params.append('username', username.value)
    params.append('password', password.value)
    const r = await axios.post('/api/auth/login', params)
    localStorage.setItem('token', r.data.access_token)
    localStorage.setItem('role', r.data.role)
    localStorage.setItem('username', r.data.username)
    localStorage.setItem('full_name', r.data.full_name || '')
    axios.defaults.headers.common['Authorization'] = `Bearer ${r.data.access_token}`
    authToken.value = r.data.access_token

    if (r.data.role === 'admin') {
      const lic = await axios.get('/api/license/status')
      if (lic.data.status !== 'active') {
        showLicenseModal.value = true
        loading.value = false
        return
      }
    }
    router.push('/')
  } catch(e) {
    error.value = e.response?.data?.detail || 'Login error'
  } finally {
    loading.value = false
  }
}

function onLicensed() {
  showLicenseModal.value = false
  router.push('/')
}
</script>

<style scoped>
.login-wrap {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-main);
}
.login-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 40px 36px;
  width: 100%;
  max-width: 400px;
}
.login-logo {
  text-align: center;
  margin-bottom: 24px;
}
.logo-img {
  width: 280px;
  height: auto;
}
.login-title {
  text-align: center;
  font-size: 15px;
  color: var(--text-sub);
  margin-bottom: 28px;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 1px;
}
.login-form { display: flex; flex-direction: column; gap: 18px; }
.field { display: flex; flex-direction: column; gap: 6px; }
.field label { font-size: 12px; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.5px; }
.input-wrap { position: relative; display: flex; align-items: center; }
.field-icon {
  position: absolute; left: 12px;
  font-size: 17px; color: var(--text-dim);
  pointer-events: none;
}
.input-wrap input {
  width: 100%;
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px 10px 38px;
  color: var(--text-main);
  font-size: 14px;
  transition: border-color 0.15s;
}
.input-wrap input:focus {
  outline: none;
  border-color: var(--accent);
}
.pwd-toggle {
  position: absolute; right: 12px;
  font-size: 17px; color: var(--text-dim);
  cursor: pointer;
}
.pwd-toggle:hover { color: var(--accent); }
.login-error {
  background: var(--red-bg);
  color: var(--red);
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 8px;
}
.login-btn {
  background: var(--accent);
  color: #0a1929;
  border: none;
  border-radius: 8px;
  padding: 12px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: opacity 0.15s;
  margin-top: 4px;
}
.login-btn:hover { opacity: 0.9; }
.login-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.login-footer {
  text-align: center;
  font-size: 11px;
  color: var(--text-dim);
  margin-top: 28px;
}
@keyframes spin { to { transform: rotate(360deg); } }
.spin { animation: spin 0.8s linear infinite; }
</style>

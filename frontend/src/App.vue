<template>
  <div class="app" :class="{ 'sidebar-expanded': expanded, 'no-sidebar': isLoginPage }">

    <!-- FORBIDDEN TOAST -->
    <transition name="toast-fade">
      <div v-if="showForbidden" class="forbidden-toast">
        <i class="ti ti-lock"></i>
        Access denied — administrators only
      </div>
    </transition>

    <!-- SIDEBAR -->
    <nav class="sidebar" v-if="!isLoginPage">
      <!-- Logo -->
      <div class="sb-brand">
        <span class="sb-logo">📡</span>
        <span class="sb-title">Net-SNMPMon</span>
      </div>

      <!-- Nav items -->
      <div class="sb-nav">
        <router-link to="/" class="sb-item" title="Dashboard">
          <i class="ti ti-layout-dashboard sb-icon" aria-hidden="true"></i>
          <span class="sb-label">Dashboard</span>
        </router-link>

        <router-link to="/devices" class="sb-item" title="Devices">
          <i class="ti ti-device-desktop sb-icon" aria-hidden="true"></i>
          <span class="sb-label">Devices</span>
        </router-link>

        <router-link to="/monitor" class="sb-item" title="Monitor">
          <i class="ti ti-activity sb-icon" aria-hidden="true"></i>
          <span class="sb-label">Monitor</span>
        </router-link>

        <router-link to="/alerts" class="sb-item" title="Alerts">
          <i class="ti ti-bell-ringing sb-icon" aria-hidden="true"></i>
          <span class="sb-label">Alerts</span>
          <span v-if="alertCount > 0" class="sb-badge">{{ alertCount }}</span>
        </router-link>

        <router-link to="/syslog" class="sb-item" title="Syslog">
          <i class="ti ti-file-text sb-icon" aria-hidden="true"></i>
          <span class="sb-label">Syslog</span>
        </router-link>
        <router-link v-if="isAdmin" to="/syslog/rules" class="sb-item" title="Syslog Rules">
          <i class="ti ti-bell-ringing sb-icon" aria-hidden="true"></i>
          <span class="sb-label">Rules</span>
        </router-link>

        <router-link v-if="isAdmin" to="/notifications" class="sb-item" title="Notifications">
          <i class="ti ti-bell sb-icon" aria-hidden="true"></i>
          <span class="sb-label">Notifications</span>
        </router-link>

        <div class="sb-divider"></div>

        <!-- ADMIN ONLY SEKCIJA -->
        <template v-if="isAdmin">
          <div class="sb-section-label" v-if="expanded">
            <span>Admin</span>
          </div>

          <router-link to="/discovery" class="sb-item" title="Discovery">
            <i class="ti ti-compass sb-icon" aria-hidden="true"></i>
            <span class="sb-label">Discovery</span>
          </router-link>

          <router-link to="/credentials" class="sb-item" title="Credentials">
            <i class="ti ti-key sb-icon" aria-hidden="true"></i>
            <span class="sb-label">Credentials</span>
          </router-link>

          <router-link to="/users" class="sb-item" title="Users">
            <i class="ti ti-users sb-icon" aria-hidden="true"></i>
            <span class="sb-label">Users</span>
          </router-link>
          <router-link to="/templates" class="sb-item" title="Monitoring Templates">
            <i class="ti ti-template sb-icon" aria-hidden="true"></i>
            <span class="sb-label">Templates</span>
          </router-link>
          <router-link to="/system" class="sb-item" title="System Settings">
            <i class="ti ti-settings sb-icon" aria-hidden="true"></i>
            <span class="sb-label">System</span>
          </router-link>
        </template>
        <!-- /ADMIN ONLY -->

      </div>

      <!-- Bottom: tema + razširi + logout -->
      <div class="sb-bottom">
        <!-- Prikazano ime prijavljenega -->
        <div v-if="currentUser" class="sb-user-info" :title="currentUser.full_name || currentUser.username">
          <i class="ti ti-user-circle sb-icon" aria-hidden="true"></i>
          <span class="sb-label">{{ currentUser.full_name || currentUser.username }}</span>
        </div>

        <button class="sb-item sb-theme" @click="toggleTheme" :title="theme==='dark'?'Light theme':'Dark theme'">
          <i :class="['ti', theme==='dark' ? 'ti-sun' : 'ti-moon', 'sb-icon']" aria-hidden="true"></i>
          <span class="sb-label">{{ theme==='dark' ? 'Light theme' : 'Dark theme' }}</span>
        </button>
        <button class="sb-item sb-toggle" @click="expanded=!expanded" :title="expanded?'Collapse':'Expand'">
          <i :class="['ti', expanded ? 'ti-chevrons-left' : 'ti-chevrons-right', 'sb-icon']" aria-hidden="true"></i>
          <span class="sb-label">{{ expanded ? 'Collapse' : 'Expand' }}</span>
        </button>
        <button class="sb-item sb-logout" @click="doLogout" title="Logout">
          <i class="ti ti-logout sb-icon" aria-hidden="true"></i>
          <span class="sb-label">Logout</span>
        </button>
        <div class="sb-version">v1.0.0</div>
      </div>
    </nav>

    <!-- MAIN -->
    <main class="main-content">
      <router-view />
    </main>

    <LicenseModal v-if="showLicenseModal" :token="authToken" @licensed="showLicenseModal = false" />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import axios from 'axios'
import LicenseModal from './components/LicenseModal.vue'

const router = useRouter()
const route  = useRoute()

const expanded     = ref(false)
const theme        = ref(localStorage.getItem('theme') || 'dark')
const alertCount   = ref(0)
const currentUser  = ref(null)
const showForbidden = ref(false)
const showLicenseModal = ref(false)
const authToken = ref(localStorage.getItem('token') || '')

// --- Login page check ---
const isLoginPage = computed(() => route.path === '/login')

// --- Role check (iz JWT payload) ---
const isAdmin = computed(() => {
  const token = localStorage.getItem('token')
  if (!token) return false
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return payload.role === 'admin'
  } catch {
    return false
  }
})

// --- Forbidden redirect query opazovalnik ---
watch(() => route.query.forbidden, (val) => {
  if (val === '1') {
    showForbidden.value = true
    setTimeout(() => {
      showForbidden.value = false
      // Počisti query brez navigacije
      router.replace({ path: route.path, query: {} })
    }, 3500)
  }
}, { immediate: true })

// --- Tema ---
function applyTheme(t) {
  document.documentElement.setAttribute('data-theme', t)
  localStorage.setItem('theme', t)
}
function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark'
  applyTheme(theme.value)
}

// --- Alert count polling ---
async function fetchAlertCount() {
  try {
    const r = await axios.get('/api/alerts?status=active&limit=1')
    alertCount.value = r.data?.total ?? 0
  } catch { /* tiho */ }
}

// --- Current user iz API ---
async function fetchMe() {
  try {
    const r = await axios.get('/api/auth/me')
    currentUser.value = r.data
  } catch {
    currentUser.value = null
  }
}

// --- License check ---
async function checkLicense() {
  try {
    const r = await axios.get('/api/license/status')
    showLicenseModal.value = r.data.status !== 'active'
  } catch { /* tiho */ }
}

// --- Logout ---
function doLogout() {
  localStorage.removeItem('token')
  delete axios.defaults.headers.common['Authorization']
  currentUser.value = null
  router.push('/login')
}

onMounted(() => {
  applyTheme(theme.value)
  if (localStorage.getItem('token')) {
    fetchMe()
    fetchAlertCount()
    checkLicense()
    setInterval(fetchAlertCount, 60000)
  }
})
</script>

<style>
/* ══ CSS SPREMENLJIVKE + GLOBALNI STILI (originalni) ══ */
:root {
  --bg-main:#0f1117; --bg-card:#1a1d27; --bg-nav:#1a1d27; --bg-input:#12151f;
  --bg-hover:#1e2235; --border:#2a2d3a; --border-sub:#1e2130;
  --text-main:#e0e0e0; --text-sub:#aaa; --text-dim:#666;
  --accent:#4fc3f7; --accent-bg:#1b3a5c;
  --green:#4caf50; --green-bg:#1b3a2a; --red:#f44336; --red-bg:#3a1b1b;
  --orange:#ff9800; --orange-bg:#3a2e1b;
  --sidebar-w: 56px;
  --sidebar-w-expanded: 220px;
}
[data-theme="light"], [data-theme="light"] * {
  --bg-main:#f0f2f5; --bg-card:#ffffff; --bg-nav:#ffffff; --bg-input:#f5f7fa;
  --bg-hover:#e8edf5; --border:#dde1ea; --border-sub:#eaedf2;
  --text-main:#1a1d27; --text-sub:#555; --text-dim:#999;
  --accent:#0288d1; --accent-bg:#e3f2fd;
  --green:#2e7d32; --green-bg:#e8f5e9; --red:#c62828; --red-bg:#ffebee;
  --orange:#e65100; --orange-bg:#fff3e0;
}

* { box-sizing:border-box; margin:0; padding:0; }
html, body { background:var(--bg-main); color:var(--text-main); }
body { font-family:sans-serif; transition:background 0.2s,color 0.2s; }

/* ── App layout ── */
.app { display:flex; min-height:100vh; }

/* ── Sidebar ── */
.sidebar {
  width: var(--sidebar-w);
  min-height: 100vh;
  background: var(--bg-nav);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  position: fixed;
  left:0; top:0; bottom:0;
  z-index: 100;
  transition: width 0.25s ease;
  overflow: hidden;
}
.sidebar-expanded .sidebar { width: var(--sidebar-w-expanded); }

.sb-brand {
  display:flex; align-items:center; gap:10px;
  padding:16px 14px; border-bottom:1px solid var(--border);
  height:56px; white-space:nowrap; overflow:hidden;
}
.sb-logo { font-size:22px; flex-shrink:0; }
.sb-title {
  font-size:14px; font-weight:700; color:var(--accent);
  opacity:0; transition:opacity 0.2s; white-space:nowrap;
}
.sidebar-expanded .sb-title { opacity:1; }

.sb-nav { flex:1; padding:8px 0; overflow-y:auto; overflow-x:hidden; }

.sb-item {
  display:flex; align-items:center; gap:12px;
  padding:10px 14px;
  color:var(--text-sub);
  text-decoration:none;
  font-size:13px; font-weight:500;
  white-space:nowrap; cursor:pointer;
  border:none; background:none; width:100%;
  position:relative;
  transition:background 0.15s, color 0.15s;
  border-radius:0;
}
.sb-item:hover { background:var(--bg-hover); color:var(--text-main); }
.sb-item.router-link-active {
  color:var(--accent); background:var(--accent-bg);
  border-left:3px solid var(--accent);
}

.sb-icon { font-size:20px; flex-shrink:0; width:24px; text-align:center; color:var(--accent); }

.sb-label { opacity:0; transition:opacity 0.2s; overflow:hidden; }
.sidebar-expanded .sb-label { opacity:1; }

.sb-badge {
  background:var(--red); color:#fff;
  font-size:10px; font-weight:700;
  padding:1px 5px; border-radius:10px;
  margin-left:auto; opacity:0; transition:opacity 0.2s;
}
.sidebar-expanded .sb-badge { opacity:1; }

.sb-divider { height:1px; background:var(--border); margin:8px 10px; }

.sb-bottom { border-top:1px solid var(--border); padding:8px 0; }
.sb-theme, .sb-toggle { color:var(--text-dim); font-size:13px; }
.sb-toggle { color:var(--accent); }

/* Tooltip za stisnjen sidebar */
.sb-item[title]:not(.sidebar-expanded .sb-item)::after {
  content:attr(title);
  position:absolute; left:calc(var(--sidebar-w) + 8px);
  background:var(--bg-card); border:1px solid var(--border);
  color:var(--text-main); padding:4px 10px; border-radius:6px;
  font-size:12px; white-space:nowrap;
  opacity:0; pointer-events:none; transition:opacity 0.15s; z-index:200;
}
.sb-item:hover::after { opacity:1; }

/* ── Content area ── */
.content {
  margin-left:var(--sidebar-w); padding:24px;
  flex:1; min-width:0; transition:margin-left 0.25s ease;
}
.sidebar-expanded ~ .content,
.sidebar-expanded .content { margin-left:var(--sidebar-w-expanded); }

/* main-content alias (Vue router-view wrapper) */
.main-content {
  margin-left:var(--sidebar-w); padding:24px;
  flex:1; min-width:0; transition:margin-left 0.25s ease;
}
.sidebar-expanded .main-content { margin-left:var(--sidebar-w-expanded); }
.no-sidebar .main-content { margin-left:0; padding:0; }

/* ── Globalni stili ── */
.card { background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:20px; margin-bottom:20px; }
.card h2 { font-size:13px; color:var(--text-sub); margin-bottom:16px; text-transform:uppercase; letter-spacing:1px; }
table { width:100%; border-collapse:collapse; font-size:13px; }
th { text-align:left; padding:8px 12px; color:var(--text-dim); border-bottom:1px solid var(--border); font-size:12px; text-transform:uppercase; letter-spacing:0.5px; }
td { padding:8px 12px; border-bottom:1px solid var(--border-sub); color:var(--text-main); }
tr:hover td { background:var(--bg-hover); }
code { color:var(--accent); font-size:12px; font-family:monospace; }
.badge { display:inline-block; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600; }
.badge-ok   { background:var(--green-bg); color:var(--green); }
.badge-crit { background:var(--red-bg);   color:var(--red); }
.badge-warn { background:var(--orange-bg);color:var(--orange); }
.badge-up   { background:var(--green-bg); color:var(--green); font-size:11px; padding:2px 8px; border-radius:4px; }
.badge-down { background:var(--red-bg);   color:var(--red);   font-size:11px; padding:2px 8px; border-radius:4px; }
.dim  { color:var(--text-dim); font-size:12px; }
.mono { font-family:monospace; font-size:12px; }
.filters { display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
.filters select, .filters input { background:var(--bg-input); border:1px solid var(--border); color:var(--text-main); padding:6px 10px; border-radius:6px; font-size:13px; }
.filters button { background:var(--bg-card); border:1px solid var(--border); color:var(--text-main); padding:6px 14px; border-radius:6px; cursor:pointer; font-size:13px; }
.filters button:hover { border-color:var(--accent); }

/* ══ NOVI DODATKI ══ */

/* Forbidden toast */
.forbidden-toast {
  position:fixed; top:1.2rem; left:50%; transform:translateX(-50%);
  z-index:9999; background:var(--red); color:#fff;
  padding:0.65rem 1.4rem; border-radius:8px; font-size:0.9rem;
  display:flex; align-items:center; gap:0.5rem;
  box-shadow:0 4px 20px rgba(0,0,0,0.3); pointer-events:none;
}
.toast-fade-enter-active, .toast-fade-leave-active { transition:opacity 0.35s, transform 0.35s; }
.toast-fade-enter-from, .toast-fade-leave-to { opacity:0; transform:translateX(-50%) translateY(-12px); }

/* Admin section label */
.sb-section-label {
  padding:0.55rem 1rem 0.2rem;
  font-size:0.65rem; font-weight:700;
  letter-spacing:0.08em; text-transform:uppercase;
  color:var(--text-dim); user-select:none;
}

/* Current user info */
.sb-user-info {
  display:flex; align-items:center; gap:0.6rem;
  padding:0.5rem 0.75rem; font-size:0.8rem;
  color:var(--text-dim); white-space:nowrap;
  overflow:hidden; cursor:default;
}

/* Version tag */
.sb-version {
  padding:0.35rem 0 0.1rem;
  font-size:0.6rem; color:var(--text-dim);
  white-space:nowrap; overflow:hidden;
  text-align:center;
}
</style>

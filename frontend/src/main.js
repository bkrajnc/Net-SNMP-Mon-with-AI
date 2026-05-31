import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import axios from 'axios'
import App from './App.vue'
import LoginView from './views/LoginView.vue'
import Dashboard from './views/Dashboard.vue'
import SyslogView from './views/SyslogView.vue'
import DevicesView from './views/DevicesView.vue'
import DiscoveryView from './views/DiscoveryView.vue'
import CredentialsView from './views/CredentialsView.vue'
import TopologyView from './views/TopologyView.vue'
import MonitorStatusView from './views/MonitorStatusView.vue'
import NotificationSettingsView from './views/NotificationSettingsView.vue'
import DeviceDashboard from './views/DeviceDashboard.vue'
import DeviceOidsView from './views/DeviceOidsView.vue'
import AlertsView from './views/AlertsView.vue'
import UsersView from './views/UsersView.vue'
import SystemSettingsView from './views/SystemSettingsView.vue'
import TemplatesView from './views/TemplatesView.vue'
import TemplateWizardView from './views/TemplateWizardView.vue'
import SyslogRulesView from './views/SyslogRulesView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: LoginView, meta: { public: true } },
    { path: '/', component: Dashboard },
    { path: '/syslog', component: SyslogView },
    { path: '/devices', component: DevicesView },
    { path: '/devices/:id/dashboard', component: DeviceDashboard },
    { path: '/devices/:id/oids', component: DeviceOidsView },
    { path: '/monitor', component: MonitorStatusView },
    { path: '/alerts', component: AlertsView },
    { path: '/notifications', component: NotificationSettingsView },
    { path: '/topology', component: TopologyView },

    // --- Admin only routes ---
    { path: '/notifications', component: NotificationSettingsView, meta: { requiresAdmin: true } },
    { path: '/discovery',     component: DiscoveryView,            meta: { requiresAdmin: true } },
    { path: '/credentials',   component: CredentialsView,          meta: { requiresAdmin: true } },
    { path: '/users',         component: UsersView,                meta: { requiresAdmin: true } },
    { path: '/system',        component: SystemSettingsView,       meta: { requiresAdmin: true } },
    { path: '/templates',     component: TemplatesView,            meta: { requiresAdmin: true } },
    { path: '/templates/wizard', component: TemplateWizardView,       meta: { requiresAdmin: true } },
    { path: '/syslog/rules',     component: SyslogRulesView,           meta: { requiresAdmin: true } },
  ]
})

// Helper: JWT payload decode (brez knjižnice)
function getTokenPayload() {
  const token = localStorage.getItem('token')
  if (!token) return null
  try {
    const base64 = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    return JSON.parse(atob(base64))
  } catch {
    return null
  }
}

router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')

  // Ni tokena → login (razen public strani)
  if (!to.meta.public && !token) {
    return next('/login')
  }

  // Že prijavljen → ne na login
  if (to.path === '/login' && token) {
    return next('/')
  }

  // Admin-only route preverjanje
  if (to.meta.requiresAdmin) {
    const payload = getTokenPayload()
    if (!payload || payload.role !== 'admin') {
      // Viewer dobi redirect na Dashboard z opozorilom
      return next({ path: '/', query: { forbidden: '1' } })
    }
  }

  next()
})

const token = localStorage.getItem('token')
if (token) axios.defaults.headers.common['Authorization'] = `Bearer ${token}`

createApp(App).use(router).mount('#app')

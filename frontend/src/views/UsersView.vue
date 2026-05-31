<template>
  <div class="users-view">

    <!-- Header -->
    <div class="view-header">
      <div>
        <h1 class="view-title">
          <i class="ti ti-users"></i>
          User Management
        </h1>
        <p class="view-subtitle">Only administrators have access to this page</p>
      </div>
      <button class="btn btn-primary" @click="openCreate">
        <i class="ti ti-plus"></i>
        Add user
      </button>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="state-loading">
      <i class="ti ti-loader-2 spin"></i>
      Loading users…
    </div>

    <!-- Error -->
    <div v-else-if="error" class="state-error">
      <i class="ti ti-alert-circle"></i>
      {{ error }}
    </div>

    <!-- Users tabela -->
    <div v-else class="card">
      <table class="users-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Username</th>
            <th>Full name</th>
            <th>Role</th>
            <th>Status</th>
            <th>Last login</th>
            <th>Created</th>
            <th class="col-actions">Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="user in users" :key="user.id" :class="{ 'row-inactive': !user.active }">
            <td class="col-id">{{ user.id }}</td>
            <td>
              <span class="username-cell">
                <i class="ti ti-user-circle"></i>
                {{ user.username }}
              </span>
            </td>
            <td>{{ user.full_name || '—' }}</td>
            <td>
              <span class="role-badge" :class="'role-' + user.role">
                <i :class="user.role === 'admin' ? 'ti ti-shield-check' : 'ti ti-eye'"></i>
                {{ user.role === 'admin' ? 'Admin' : 'Viewer' }}
              </span>
            </td>
            <td>
              <span class="status-badge" :class="user.active ? 'status-active' : 'status-inactive'">
                <i :class="user.active ? 'ti ti-circle-check' : 'ti ti-circle-x'"></i>
                {{ user.active ? 'Active' : 'Inactive' }}
              </span>
            </td>
            <td class="col-date">{{ formatDate(user.last_login) }}</td>
            <td class="col-date">{{ formatDate(user.created_at) }}</td>
            <td class="col-actions">
              <button class="btn-icon" title="Edit" @click="openEdit(user)">
                <i class="ti ti-pencil"></i>
              </button>
              <button
                class="btn-icon btn-icon-danger"
                title="Delete"
                @click="confirmDelete(user)"
                :disabled="user.username === 'admin'"
              >
                <i class="ti ti-trash"></i>
              </button>
            </td>
          </tr>
          <tr v-if="users.length === 0">
            <td colspan="8" class="empty-row">No users</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- ══ MODAL: Create / Edit ══ -->
    <teleport to="body">
      <div v-if="showModal" class="modal-backdrop" @click.self="closeModal">
        <div class="modal">
          <div class="modal-header">
            <h2>{{ editingUser ? 'Edit user' : 'Add user' }}</h2>
            <button class="modal-close" @click="closeModal">
              <i class="ti ti-x"></i>
            </button>
          </div>

          <div class="modal-body">
            <!-- Username (samo pri create) -->
            <div class="form-group">
              <label>Username *</label>
              <input
                v-model="form.username"
                type="text"
                class="form-input"
                :disabled="!!editingUser"
                placeholder="e.g. john.smith"
                autocomplete="off"
              />
            </div>

            <!-- Full name -->
            <div class="form-group">
              <label>Full name</label>
              <input
                v-model="form.full_name"
                type="text"
                class="form-input"
                placeholder="e.g. John Smith"
              />
            </div>

            <!-- Vloga -->
            <div class="form-group">
              <label>Role *</label>
              <select v-model="form.role" class="form-input form-select">
                <option value="viewer">Viewer — read only</option>
                <option value="admin">Admin — full access</option>
              </select>
            </div>

            <!-- Geslo -->
            <div class="form-group">
              <label>{{ editingUser ? 'New password (leave blank to keep current)' : 'Password *' }}</label>
              <div class="input-pw-wrap">
                <input
                  v-model="form.password"
                  :type="showPw ? 'text' : 'password'"
                  class="form-input"
                  placeholder="••••••••"
                  autocomplete="new-password"
                />
                <button class="pw-toggle" type="button" @click="showPw = !showPw" tabindex="-1">
                  <i :class="showPw ? 'ti ti-eye-off' : 'ti ti-eye'"></i>
                </button>
              </div>
              <div v-if="form.password" class="pw-strength">
                <div class="pw-bar" :class="pwStrengthClass"></div>
                <span>{{ pwStrengthLabel }}</span>
              </div>
            </div>

            <!-- Status (samo edit) -->
            <div v-if="editingUser" class="form-group">
              <label class="checkbox-label">
                <input type="checkbox" v-model="form.active" class="form-checkbox" />
                Active user
              </label>
            </div>

            <!-- Error -->
            <div v-if="formError" class="form-error">
              <i class="ti ti-alert-triangle"></i>
              {{ formError }}
            </div>
          </div>

          <div class="modal-footer">
            <button class="btn btn-secondary" @click="closeModal" :disabled="saving">
              Prekliči
            </button>
            <button class="btn btn-primary" @click="saveUser" :disabled="saving">
              <i v-if="saving" class="ti ti-loader-2 spin"></i>
              <i v-else class="ti ti-check"></i>
              {{ editingUser ? 'Save' : 'Create' }}
            </button>
          </div>
        </div>
      </div>
    </teleport>

    <!-- ══ MODAL: Brisanje ══ -->
    <teleport to="body">
      <div v-if="showDelete" class="modal-backdrop" @click.self="showDelete = false">
        <div class="modal modal-sm">
          <div class="modal-header">
            <h2>Delete user</h2>
            <button class="modal-close" @click="showDelete = false">
              <i class="ti ti-x"></i>
            </button>
          </div>
          <div class="modal-body">
            <p>Are you sure you want to delete user <strong>{{ deletingUser?.username }}</strong>?</p>
            <p class="delete-warning">
              <i class="ti ti-alert-triangle"></i>
              This action is irreversible.
            </p>
          </div>
          <div class="modal-footer">
            <button class="btn btn-secondary" @click="showDelete = false">Cancel</button>
            <button class="btn btn-danger" @click="deleteUser" :disabled="saving">
              <i v-if="saving" class="ti ti-loader-2 spin"></i>
              <i v-else class="ti ti-trash"></i>
              Izbriši
            </button>
          </div>
        </div>
      </div>
    </teleport>

    <!-- Toast notifications -->
    <transition name="toast-fade">
      <div v-if="toast.show" class="action-toast" :class="'toast-' + toast.type">
        <i :class="toast.type === 'success' ? 'ti ti-circle-check' : 'ti ti-alert-circle'"></i>
        {{ toast.message }}
      </div>
    </transition>

  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

// ── State ──
const users       = ref([])
const loading     = ref(true)
const error       = ref(null)
const saving      = ref(false)
const showModal   = ref(false)
const showDelete  = ref(false)
const editingUser = ref(null)
const deletingUser= ref(null)
const showPw      = ref(false)
const formError   = ref(null)

const toast = ref({ show: false, type: 'success', message: '' })

const form = ref({
  username:  '',
  full_name: '',
  role:      'viewer',
  password:  '',
  active:    true,
})

// ── Fetch ──
async function fetchUsers() {
  loading.value = true
  error.value   = null
  try {
    const r = await axios.get('/api/users')
    users.value = r.data
  } catch (e) {
    error.value = e.response?.data?.detail || 'Error loading users'
  } finally {
    loading.value = false
  }
}

// ── Modali ──
function openCreate() {
  editingUser.value = null
  form.value = { username: '', full_name: '', role: 'viewer', password: '', active: true }
  formError.value = null
  showPw.value = false
  showModal.value = true
}

function openEdit(user) {
  editingUser.value = user
  form.value = {
    username:  user.username,
    full_name: user.full_name || '',
    role:      user.role,
    password:  '',
    active:    user.active,
  }
  formError.value = null
  showPw.value = false
  showModal.value = true
}

function closeModal() {
  showModal.value = false
  editingUser.value = null
}

function confirmDelete(user) {
  deletingUser.value = user
  showDelete.value = true
}

// ── Shrani ──
async function saveUser() {
  formError.value = null

  if (!editingUser.value && !form.value.username.trim()) {
    formError.value = 'Username is required'; return
  }
  if (!editingUser.value && !form.value.password) {
    formError.value = 'Password is required for new user'; return
  }
  if (form.value.password && form.value.password.length < 8) {
    formError.value = 'Password must be at least 8 characters'; return
  }

  saving.value = true
  try {
    if (editingUser.value) {
      await axios.put(`/api/users/${editingUser.value.id}`, {
        full_name: form.value.full_name,
        role:      form.value.role,
        active:    form.value.active,
        ...(form.value.password ? { password: form.value.password } : {}),
      })
      showToast('success', 'User updated')
    } else {
      await axios.post('/api/users', {
        username:  form.value.username,
        full_name: form.value.full_name,
        role:      form.value.role,
        password:  form.value.password,
      })
      showToast('success', 'User created')
    }
    closeModal()
    await fetchUsers()
  } catch (e) {
    formError.value = e.response?.data?.detail || 'Error saving'
  } finally {
    saving.value = false
  }
}

// ── Izbriši ──
async function deleteUser() {
  saving.value = true
  try {
    await axios.delete(`/api/users/${deletingUser.value.id}`)
    showDelete.value = false
    showToast('success', `User ${deletingUser.value.username} deleted`)
    await fetchUsers()
  } catch (e) {
    showToast('error', e.response?.data?.detail || 'Error deleting')
  } finally {
    saving.value = false
  }
}

// ── Helpers ──
function formatDate(dt) {
  if (!dt) return '—'
  return new Date(dt).toLocaleString('en-GB', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit'
  })
}

function showToast(type, message) {
  toast.value = { show: true, type, message }
  setTimeout(() => { toast.value.show = false }, 3000)
}

// ── Password strength ──
const pwStrength = computed(() => {
  const pw = form.value.password
  if (!pw) return 0
  let score = 0
  if (pw.length >= 8)  score++
  if (pw.length >= 12) score++
  if (/[A-Z]/.test(pw)) score++
  if (/[0-9]/.test(pw)) score++
  if (/[^A-Za-z0-9]/.test(pw)) score++
  return score
})

const pwStrengthClass = computed(() => {
  if (pwStrength.value <= 1) return 'pw-weak'
  if (pwStrength.value <= 3) return 'pw-medium'
  return 'pw-strong'
})

const pwStrengthLabel = computed(() => {
  if (pwStrength.value <= 1) return 'Weak'
  if (pwStrength.value <= 3) return 'Medium'
  return 'Strong'
})

onMounted(fetchUsers)
</script>

<style scoped>
.users-view {
  padding: 1.5rem;
  max-width: 1100px;
}

/* ── Header ── */
.view-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 1.5rem;
  gap: 1rem;
  flex-wrap: wrap;
}
.view-title {
  font-size: 1.5rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0 0 0.25rem;
  color: var(--text-main);
}
.view-subtitle {
  font-size: 0.8rem;
  color: var(--text-dim);
  margin: 0;
}

/* ── States ── */
.state-loading, .state-error {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 2rem;
  color: var(--text-dim);
  font-size: 0.95rem;
}
.state-error { color: var(--red); }

/* ── Card ── */
.card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
}

/* ── Table ── */
.users-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.88rem;
}
.users-table thead th {
  background: var(--bg-input);
  color: var(--text-dim);
  font-weight: 600;
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 0.75rem 1rem;
  text-align: left;
  border-bottom: 1px solid var(--border);
}
.users-table tbody tr {
  border-bottom: 1px solid var(--border-sub);
  transition: background 0.15s;
}
.users-table tbody tr:last-child { border-bottom: none; }
.users-table tbody tr:hover { background: var(--bg-hover); }
.users-table tbody tr.row-inactive { opacity: 0.55; }
.users-table td { padding: 0.75rem 1rem; color: var(--text-main); }

.col-id    { color: var(--text-dim); width: 3rem; }
.col-date  { font-size: 0.78rem; color: var(--text-sub); white-space: nowrap; }
.col-actions { width: 6rem; text-align: center; }

.username-cell {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  font-weight: 500;
}

.empty-row {
  text-align: center;
  color: var(--text-dim);
  padding: 2rem !important;
}

/* ── Badges ── */
.role-badge, .status-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.2rem 0.6rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
}
.role-admin  { background: rgba(99, 102, 241, 0.18); color: #a5b4fc; }
.role-viewer { background: rgba(20, 184, 166, 0.15); color: #5eead4; }
.status-active   { background: rgba(34, 197, 94, 0.15); color: #86efac; }
.status-inactive { background: rgba(239, 68, 68, 0.15); color: #fca5a5; }

/* ── Icon buttons ── */
.btn-icon {
  background: none;
  border: 1px solid transparent;
  color: var(--text-sub);
  border-radius: 6px;
  padding: 0.3rem 0.4rem;
  cursor: pointer;
  font-size: 1rem;
  transition: color 0.15s, background 0.15s, border-color 0.15s;
  margin: 0 0.1rem;
}
.btn-icon:hover:not(:disabled) {
  color: var(--text-main);
  background: var(--bg-hover);
  border-color: var(--border);
}
.btn-icon-danger:hover:not(:disabled) {
  color: #fca5a5;
  background: rgba(239, 68, 68, 0.12);
  border-color: rgba(239, 68, 68, 0.3);
}
.btn-icon:disabled { opacity: 0.3; cursor: not-allowed; }

/* ── Buttons ── */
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
.btn-primary   { background: var(--accent); color: #fff; }
.btn-secondary { background: var(--bg-input); color: var(--text-main); border: 1px solid var(--border); }
.btn-danger    { background: var(--red); color: #fff; }
.btn-primary:hover:not(:disabled)   { filter: brightness(1.1); }
.btn-secondary:hover:not(:disabled) { filter: brightness(1.15); }
.btn-danger:hover:not(:disabled)    { filter: brightness(1.1); }

/* ── Modal ── */
.modal-backdrop {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.6);
  backdrop-filter: blur(4px);
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
}
.modal {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 12px;
  width: 100%;
  max-width: 460px;
  box-shadow: 0 20px 60px rgba(0,0,0,0.5);
}
.modal-sm { max-width: 360px; }

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.1rem 1.4rem;
  border-bottom: 1px solid var(--border);
}
.modal-header h2 {
  font-size: 1.05rem;
  font-weight: 700;
  margin: 0;
  color: var(--text-main);
}
.modal-close {
  background: none;
  border: none;
  color: var(--text-dim);
  cursor: pointer;
  font-size: 1.1rem;
  padding: 0.25rem;
  border-radius: 4px;
  transition: color 0.15s;
}
.modal-close:hover { color: var(--text-main); }

.modal-body {
  padding: 1.25rem 1.4rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.6rem;
  padding: 1rem 1.4rem;
  border-top: 1px solid var(--border);
}

/* ── Form ── */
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
.form-select { appearance: none; cursor: pointer; }

.checkbox-label {
  display: flex !important;
  flex-direction: row !important;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
  text-transform: none !important;
  letter-spacing: 0 !important;
  font-size: 0.88rem !important;
  color: var(--text-main) !important;
}
.form-checkbox {
  width: 1rem;
  height: 1rem;
  accent-color: var(--accent);
  cursor: pointer;
}

/* ── Password ── */
.input-pw-wrap { position: relative; }
.input-pw-wrap .form-input { padding-right: 2.5rem; }
.pw-toggle {
  position: absolute;
  right: 0.6rem;
  top: 50%;
  transform: translateY(-50%);
  background: none;
  border: none;
  color: var(--text-dim);
  cursor: pointer;
  padding: 0.2rem;
  font-size: 1rem;
}

.pw-strength {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-top: 0.3rem;
}
.pw-bar {
  height: 4px;
  flex: 1;
  border-radius: 4px;
  transition: background 0.3s, width 0.3s;
}
.pw-weak   { background: var(--red); width: 33%; }
.pw-medium { background: #f59e0b; width: 66%; }
.pw-strong { background: #22c55e; width: 100%; }
.pw-strength span {
  font-size: 0.72rem;
  color: var(--text-dim);
  white-space: nowrap;
}

/* ── Form error ── */
.form-error {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  background: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(239, 68, 68, 0.3);
  border-radius: 6px;
  color: #fca5a5;
  font-size: 0.82rem;
  padding: 0.5rem 0.8rem;
}

/* ── Delete warning ── */
.delete-warning {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  color: #fcd34d;
  font-size: 0.85rem;
  margin-top: 0.5rem;
}

/* ── Action toast ── */
.action-toast {
  position: fixed;
  bottom: 1.5rem;
  right: 1.5rem;
  z-index: 9999;
  padding: 0.65rem 1.2rem;
  border-radius: 8px;
  font-size: 0.88rem;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  box-shadow: 0 4px 20px rgba(0,0,0,0.3);
  pointer-events: none;
}
.toast-success { background: #166534; color: #86efac; border: 1px solid #22c55e55; }
.toast-error   { background: #7f1d1d; color: #fca5a5; border: 1px solid #ef444455; }

.toast-fade-enter-active, .toast-fade-leave-active { transition: opacity 0.3s, transform 0.3s; }
.toast-fade-enter-from, .toast-fade-leave-to { opacity: 0; transform: translateY(10px); }

/* ── Spin animation ── */
@keyframes spin { to { transform: rotate(360deg); } }
.spin { display: inline-block; animation: spin 0.8s linear infinite; }
</style>

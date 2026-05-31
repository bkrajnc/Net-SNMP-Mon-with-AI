<template>
  <div>
    <!-- Seznam -->
    <div class="card">
      <div class="header-row">
        <h2>Credentials ({{ credentials.length }})</h2>
        <button class="btn-new" @click="openNew">+ New credential</button>
      </div>
      <table>
        <thead>
          <tr><th>Name</th><th>SNMP ver.</th><th>Community</th><th>v3 User</th><th>Auth</th><th>Priv</th><th>Actions</th></tr>
        </thead>
        <tbody>
          <tr v-for="c in credentials" :key="c.id">
            <td><strong>{{ c.name }}</strong></td>
            <td><span class="ver-badge">v{{ c.snmp_version }}</span></td>
            <td class="community-cell">
              <span class="community-val">
                {{ visibleId === c.id ? c.snmp_community : '••••••••' }}
              </span>
              <button class="btn-eye" @click="toggleVisibility(c.id)" :title="visibleId===c.id ? 'Hide' : 'Show'">
                {{ visibleId === c.id ? '🙈' : '👁' }}
              </button>
            </td>
            <td>{{ c.snmp_v3_user || '—' }}</td>
            <td>{{ c.snmp_v3_auth_proto || '—' }}</td>
            <td>{{ c.snmp_v3_priv_proto || '—' }}</td>
            <td class="actions">
              <button class="btn-edit" @click="openEdit(c)">✏️ Edit</button>
              <button class="btn-del"  @click="confirmDelete(c)">🗑</button>
            </td>
          </tr>
          <tr v-if="!credentials.length">
            <td colspan="7" class="dim">No credentials</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Form dialog -->
    <div class="overlay" v-if="showForm" @click.self="closeForm">
      <div class="dialog">
        <div class="dialog-title">{{ editMode ? '✏️ Edit Credential' : '+ New Credential' }}</div>
        <div class="form-fields">
          <div class="field">
            <label>Name *</label>
            <input v-model="form.name" placeholder="npr. Production_v2c" />
          </div>
          <div class="field">
            <label>SNMP Version</label>
            <select v-model="form.snmp_version">
              <option value="1">v1</option>
              <option value="2c">v2c</option>
              <option value="3">v3</option>
            </select>
          </div>
          <template v-if="form.snmp_version !== '3'">
            <div class="field">
              <label>Community String</label>
              <div class="pass-row">
                <input v-model="form.snmp_community"
                  :type="showCommunity ? 'text' : 'password'"
                  placeholder="••••••••" />
                <button class="btn-eye" @click="showCommunity=!showCommunity">
                  {{ showCommunity ? '🙈' : '👁' }}
                </button>
              </div>
              <div class="field-hint" v-if="editMode">Leave blank to keep existing</div>
            </div>
          </template>
          <template v-if="form.snmp_version === '3'">
            <div class="field">
              <label>Username</label>
              <input v-model="form.snmp_v3_user" placeholder="snmpv3user" />
            </div>
            <div class="field">
              <label>Auth protocol</label>
              <select v-model="form.snmp_v3_auth_proto">
                <option>SHA</option><option>SHA-256</option><option>MD5</option>
              </select>
            </div>
            <div class="field">
              <label>Auth password</label>
              <div class="pass-row">
                <input v-model="form.snmp_v3_auth_pass"
                  :type="showAuth ? 'text' : 'password'" placeholder="••••••••" />
                <button class="btn-eye" @click="showAuth=!showAuth">{{ showAuth ? '🙈' : '👁' }}</button>
              </div>
            </div>
            <div class="field">
              <label>Priv protocol</label>
              <select v-model="form.snmp_v3_priv_proto">
                <option>AES</option><option>AES-256</option><option>DES</option>
              </select>
            </div>
            <div class="field">
              <label>Priv password</label>
              <div class="pass-row">
                <input v-model="form.snmp_v3_priv_pass"
                  :type="showPriv ? 'text' : 'password'" placeholder="••••••••" />
                <button class="btn-eye" @click="showPriv=!showPriv">{{ showPriv ? '🙈' : '👁' }}</button>
              </div>
            </div>
          </template>
          <div v-if="errMsg" class="err-msg">{{ errMsg }}</div>
        </div>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="closeForm">Cancel</button>
          <button class="btn-save" @click="save">💾 Save</button>
        </div>
      </div>
    </div>

    <!-- Delete dialog -->
    <div class="overlay" v-if="toDelete" @click.self="toDelete=null">
      <div class="dialog">
        <div class="dialog-icon">⚠️</div>
        <div class="dialog-title">Delete credential?</div>
        <div class="dialog-msg"><strong>{{ toDelete.name }}</strong></div>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="toDelete=null">Cancel</button>
          <button class="btn-del-confirm" @click="deleteCred">Delete</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'

const credentials   = ref([])
const showForm      = ref(false)
const editMode      = ref(false)
const editId        = ref(null)
const visibleId     = ref(null)
const showCommunity = ref(false)
const showAuth      = ref(false)
const showPriv      = ref(false)
const toDelete      = ref(null)
const errMsg        = ref('')

const emptyForm = () => ({
  name: '', snmp_version: '2c', snmp_community: '',
  snmp_v3_user: '', snmp_v3_auth_proto: 'SHA', snmp_v3_auth_pass: '',
  snmp_v3_priv_proto: 'AES', snmp_v3_priv_pass: ''
})
const form = ref(emptyForm())

const load = async () => {
  const r = await axios.get('/api/credentials')
  credentials.value = r.data
}

const toggleVisibility = (id) => {
  visibleId.value = visibleId.value === id ? null : id
}

const openNew = () => {
  form.value = emptyForm()
  editMode.value = false
  editId.value = null
  showCommunity.value = false
  showAuth.value = false
  showPriv.value = false
  errMsg.value = ''
  showForm.value = true
}

const openEdit = (c) => {
  form.value = {
    name: c.name, snmp_version: c.snmp_version,
    snmp_community: '',  // ne prikazujemo obstoječega
    snmp_v3_user: c.snmp_v3_user || '',
    snmp_v3_auth_proto: c.snmp_v3_auth_proto || 'SHA',
    snmp_v3_auth_pass: '',
    snmp_v3_priv_proto: c.snmp_v3_priv_proto || 'AES',
    snmp_v3_priv_pass: ''
  }
  editMode.value = true
  editId.value = c.id
  showCommunity.value = false
  errMsg.value = ''
  showForm.value = true
}

const closeForm = () => { showForm.value = false }

const save = async () => {
  if (!form.value.name) { errMsg.value = 'Name is required!'; return }
  try {
    if (editMode.value) {
      await axios.put(`/api/credentials/${editId.value}`, form.value)
    } else {
      await axios.post('/api/credentials', form.value)
    }
    closeForm()
    await load()
  } catch (e) {
    errMsg.value = 'Error: ' + (e.response?.data?.detail || e.message)
  }
}

const confirmDelete = (c) => { toDelete.value = c }

const deleteCred = async () => {
  try {
    await axios.delete(`/api/credentials/${toDelete.value.id}`)
    toDelete.value = null
    await load()
  } catch (e) {
    alert('Error: ' + e.message)
  }
}

onMounted(load)
</script>

<style scoped>
.header-row { display:flex; align-items:center; justify-content:space-between; margin-bottom:16px; }
h2 { font-size:13px; color:#777; text-transform:uppercase; letter-spacing:1px; margin:0; }
.btn-new { background:#0a2a1a; border:1px solid #1a6a3a; color:#4caf50;
           padding:7px 16px; border-radius:6px; font-size:13px; cursor:pointer; }
.btn-new:hover { background:#1a4a2a; }
.ver-badge { background:#1a2a3a; color:#4fc3f7; padding:2px 8px;
             border-radius:4px; font-size:11px; font-weight:600; }
.community-cell { display:flex; align-items:center; gap:8px; }
.community-val { font-family:monospace; font-size:13px; color:#aaa; min-width:80px; }
.btn-eye { background:none; border:none; cursor:pointer; font-size:16px; padding:2px; }
.actions { display:flex; gap:6px; white-space:nowrap; }
.btn-edit { background:#1a2a1a; border:1px solid #2a5a2a; color:#4caf50;
            padding:3px 10px; border-radius:4px; font-size:12px; cursor:pointer; }
.btn-del { background:none; border:1px solid #3a1a1a; color:#c0392b;
           padding:3px 8px; border-radius:4px; cursor:pointer; font-size:14px; }
.btn-del:hover { background:#3a1a1a; }
.dim { color:#444; font-size:12px; }

/* Overlay & dialog */
.overlay { position:fixed; inset:0; background:rgba(0,0,0,0.75);
           display:flex; align-items:center; justify-content:center; z-index:200; }
.dialog { background:#1a1d27; border:1px solid #2a2d3a; border-radius:12px;
          padding:32px; min-width:380px; max-width:480px; width:100%; }
.dialog-title { font-size:16px; font-weight:700; color:#e0e0e0; margin-bottom:24px; }
.dialog-icon  { font-size:40px; text-align:center; margin-bottom:12px; }
.dialog-msg   { color:#888; font-size:14px; text-align:center; margin-bottom:24px; }
.form-fields  { display:flex; flex-direction:column; gap:14px; margin-bottom:24px; }
.field        { display:flex; flex-direction:column; gap:6px; }
.field label  { font-size:11px; color:#555; text-transform:uppercase; letter-spacing:0.5px; }
.field-hint   { font-size:11px; color:#555; font-style:italic; }
input, select { background:#0a0d14; border:1px solid #252838; color:#ddd;
                padding:9px 12px; border-radius:6px; font-size:13px; }
input:focus, select:focus { outline:none; border-color:#4fc3f7; }
.pass-row { display:flex; gap:8px; align-items:center; }
.pass-row input { flex:1; }
.dialog-actions { display:flex; gap:12px; justify-content:flex-end; }
.btn-cancel  { background:#12151f; border:1px solid #252838; color:#888;
               padding:9px 20px; border-radius:6px; cursor:pointer; }
.btn-save    { background:linear-gradient(135deg,#0a5f47,#1a7a6e); border:none;
               color:#e0fff8; padding:9px 24px; border-radius:6px;
               cursor:pointer; font-weight:600; }
.btn-del-confirm { background:#c0392b; border:none; color:white;
                   padding:9px 20px; border-radius:6px; cursor:pointer; font-weight:600; }
.err-msg { color:#e74c3c; font-size:13px; }
</style>

<template>
  <div class="device-dash">
    <!-- TOP BAR -->
    <div class="top-bar">
      <button class="btn-back" @click="$router.push('/devices')">← Devices</button>
      <div class="device-title" v-if="device">
        <span class="device-name">{{ device.name }}</span>
        <code>{{ device.ip_address?.replace('/32','') }}</code>
        <span v-if="device.vendor" :class="'vendor vendor-'+device.vendor.toLowerCase()">{{ device.vendor }}</span>
        <span v-if="device.vendor_profile" class="profile-badge">{{ device.vendor_profile }}</span>
        <span class="uptime" v-if="uptime">⏱ {{ uptime }}</span>
      </div>
      <div class="top-actions">
        <button v-if="!['ping','http'].includes(device?.monitor_type)"
                class="btn-disc" @click="runDiscover" :disabled="discovering">
          <span v-if="discovering" class="spin">↻</span><span v-else>🔍</span>
        </button>
        <button v-else class="btn-test-now" @click="runTestNow" :disabled="testing"
                :title="'Sproži takojšen ' + device?.monitor_type + ' test'">
          <span v-if="testing" class="spin">↻</span>
          <span v-else>🔄 Test Now</span>
        </button>
        <select v-model="timeRange" @change="loadChartSeries" class="time-select">
          <option value="1">1 hour</option><option value="6">6 hours</option>
          <option value="24">24 hours</option><option value="72">3 days</option>
          <option value="168">7 days</option>
        </select>
        <button v-if="isAdmin" class="btn-save-tpl" @click="showSaveTemplate=true" title="Save dashboard as template">💾 Template</button>
        <button v-if="isAdmin" class="btn-gen-profile" @click="generateVendorProfile" :disabled="genProfileLoading" title="Generate vendor profile from active OIDs">
          {{ genProfileLoading ? '⏳...' : '🧬 Profile' }}
        </button>
        <button v-if="isAdmin" class="btn-ai-dash" @click="buildAiDashboard" :disabled="aiBuilding">
          {{ aiBuilding ? '⏳...' : '🤖 AI' }}
        </button>
        <button v-if="isAdmin && previousLayout" class="btn-revert" @click="revertDashboard" title="Revert previous dashboard">
          ↩
        </button>
        <button v-if="isAdmin" :class="editMode ? 'btn-edit-on' : 'btn-edit'" @click="toggleEdit">
          {{ editMode ? '💾 Save' : '✏️ Edit' }}
        </button>
        <button class="btn-oids" @click="$router.push('/devices/'+deviceId+'/oids')">⚙</button>
        <button class="btn-bell" :class="device?.notify_enabled ? 'btn-bell-on' : ''" 
                @click="toggleNotify" :title="device?.notify_enabled ? 'Notifications ON - click to disable' : 'Notifications OFF - click to enable'">
          {{ device?.notify_enabled ? '🔔' : '🔕' }}
        </button>
      </div>
    </div>

    <!-- SYSINFO -->
    <div class="card" v-if="device">
      <div class="di-grid">
        <div class="di-item"><div class="di-label">SysName</div><div class="di-val mono">{{ sysInfo.name || device.name }}</div></div>
        <div class="di-item"><div class="di-label">Uptime</div><div class="di-val hi">{{ uptime || '—' }}</div></div>
        <div class="di-item"><div class="di-label">Location</div><div class="di-val">{{ sysInfo.location || device.location || '—' }}</div></div>
        <div class="di-item"><div class="di-label">Discovery</div><div class="di-val"><span :class="'disc-badge disc-'+device.discovery_status">{{ discLabel(device.discovery_status) }}</span></div></div>
        <div class="di-item wide"><div class="di-label">Description</div><div class="di-val mono small">{{ sysInfo.descr || '—' }}</div></div>
        <div class="di-item wide"><div class="di-label">sysObjectID</div><div class="di-val mono small">{{ device.sys_object_id || '—' }}</div></div>
      </div>
    </div>

    <!-- EDIT PANEL -->
    <div class="edit-panel card" v-if="editMode">
      <div class="edit-header">
        <span class="edit-title">✏️ Grid editor</span>
        <button class="btn-sm" @click="addRow(1)">+ Row 1×</button>
        <button class="btn-sm" @click="addRow(2)">+ Row 2×</button>
        <button class="btn-sm" @click="addRow(3)">+ Row 3×</button>
        <button class="btn-sm" @click="addRow(4)">+ Row 4×</button>
      </div>

      <!-- Metrike sidebar -->
      <div class="edit-body">
        <div class="metric-sidebar" ref="sidebarEl">
          <div class="sidebar-title">Available metrics</div>
          <input v-model="metricSearch" placeholder="Search..." class="metric-search"/>
          <div class="metric-list">
            <div v-for="m in filteredMetrics" :key="m.name"
                 class="metric-item"
                 draggable="true"
                 @dragstart="onMetricDragStart(m)">
              <span class="mi-name">{{ m.name }}</span>
              <span v-if="resolveIfLabel(m.name)" class="mi-iflabel">🔌 {{ resolveIfLabel(m.name) }}</span>
              <span class="mi-val">{{ formatVal(m.value, m.name) }}</span>
            </div>
          </div>
        </div>

        <!-- Grid rows editor -->
        <div class="grid-editor">
          <div v-for="(row, ri) in layout" :key="row.id" class="row-editor">
            <div class="row-controls">
              <span class="row-label">Row {{ ri+1 }}</span>
              <label>Columns:
                <select @change="resizeCells(row, parseInt($event.target.value))" class="ctrl-sel">
                  <option value="1">1×</option>
                  <option value="2">2×</option>
                  <option value="3">3×</option>
                  <option value="4">4×</option>
                </select>
              </label>
              <div class="width-inputs">
                <span class="wi-label">Widths (%):</span>
                <template v-for="(w, wi) in row.widths" :key="wi">
                  <input type="number" min="5" max="95" step="5"
                    :value="w"
                    @change="updateWidth(row, wi, parseInt($event.target.value))"
                    class="ctrl-num wi-inp"
                    :title="'Column '+(wi+1)"/>
                  <span v-if="wi < row.widths.length-1" class="wi-sep">|</span>
                </template>
                <span class="wi-total" :class="widthsTotal(row)===100?'wi-ok':'wi-err'">
                  = {{ widthsTotal(row) }}%
                </span>
              </div>
              <label>Height:
                <input type="number" v-model.number="row.height" min="100" max="600" step="50" class="ctrl-num"/>px
              </label>
              <button class="btn-row-del" @click="layout.splice(ri,1)">🗑</button>
              <button class="btn-row-up" @click="moveRow(ri,-1)" :disabled="ri===0">↑</button>
              <button class="btn-row-dn" @click="moveRow(ri,1)" :disabled="ri===layout.length-1">↓</button>
            </div>
            <div class="row-cells" :style="{gridTemplateColumns: row.widths.map(w=>w+'fr').join(' '), minHeight: row.height+'px'}">
              <div v-for="(cell, ci) in row.cells" :key="cell.id"
                   class="cell-drop"
                   :class="{occupied: cell.metric_name, 'drag-over': dragOverCell===cell.id}"
                   @dragover.prevent="dragOverCell=cell.id"
                   @dragleave="dragOverCell=null"
                   @drop="onDropCell(cell)">
                <div v-if="cell.metric_name" class="cell-content">
                  <div class="cell-header">
                    <span class="cell-metric">{{ cell.label || resolveIfLabel(cell.metric_name) || cell.metric_name }}</span>
                    <button class="cell-del" @click="clearCell(cell)">✕</button>
                  </div>
                  <select v-model="cell.widget_type" class="cell-type-sel">
                    <option value="value">Value</option>
                    <option value="gauge">Gauge</option>
                    <option value="line">Line chart</option>
                <option value="fan">Fan</option>
                    <option value="bar">Bar chart</option>
                    <option value="temp">Thermometer</option>
                    <option value="status">Status</option>
                    <option value="energy">⚡ Energy (kWh)</option>
                  </select>
                  <input v-model="cell.label" placeholder="Label (optional)" class="cell-label-inp"/>
                  <!-- Threshold nastavitve -->
                  <div class="threshold-box" v-if="device?.notify_enabled">
                    <div class="th-title">⚠️ Threshold alerts</div>
                    <div class="th-row">
                      <span class="th-lbl">🔴 Upper threshold</span>
                      <input type="number" v-model.number="cell._th_hi" class="th-inp" placeholder="npr. 90"/>
                    </div>
                    <div class="th-row">
                      <span class="th-lbl">🔵 Lower threshold</span>
                      <input type="number" v-model.number="cell._th_lo" class="th-inp" placeholder="npr. 10"/>
                    </div>
                    <div class="th-row">
                      <span class="th-lbl">Severity</span>
                      <select v-model="cell._th_sev" class="th-inp">
                        <option value="warning">⚠️ Warning</option>
                        <option value="critical">🔴 Critical</option>
                      </select>
                    </div>
                    <button v-if="isAdmin" class="btn-th-save" @click="saveThreshold(cell)">💾 Save threshold</button>
                    <button v-if="isAdmin && (cell._th_hi||cell._th_lo)" class="btn-th-del" @click="deleteThreshold(cell)">🗑 Remove</button>
                  </div>
                  <!-- Multi-series za grafe -->
                  <div v-if="cell.widget_type==='line'||cell.widget_type==='bar'" class="multi-series-box">
                    <div class="ms-title">Chart metrics:</div>
                    <div class="ms-tags">
                      <span v-for="(m,i) in cellMetrics(cell)" :key="i" class="ms-tag">
                        {{ m }}<button @click="removeMetricFromCell(cell,i)">✕</button>
                      </span>
                    </div>
                    <div class="ms-add-row">
                      <select v-model="cell._addMetric" class="ms-select">
                        <option value="">+ Add metric...</option>
                        <option v-for="m in availableMetrics.filter(m=>!cellMetrics(cell).includes(m.name))" :key="m.name" :value="m.name">
                          {{ m.name }}{{ resolveIfLabel(m.name) ? ' · '+resolveIfLabel(m.name) : '' }}
                        </option>
                      </select>
                      <button class="ms-add-btn" @click="addMetricToCell(cell)">+</button>
                    </div>
                  </div>
                  <!-- Energy multi-metrics -->
                  <textarea v-if="cell.widget_type==='energy'"
                    v-model="cell.metric_name"
                    class="cell-metrics-inp"
                    placeholder="Metrics separated by comma&#10;e.g.: PSU.0.1,PSU.0.2"
                    rows="2"></textarea>
                </div>
                <div v-else class="cell-empty">
                  <span>Drag metric here</span>
                </div>
              </div>
            </div>
          </div>
          <div v-if="!layout.length" class="no-rows">Add a row using the buttons above</div>
        </div>
      </div>
    </div>

    <!-- GRID PRIKAZ -->
    <div v-if="!editMode">
      <div v-for="row in layout" :key="row.id" class="dash-row" @contextmenu.prevent="openRowCtx($event, row)"
           :style="{gridTemplateColumns: row.widths.map(w=>w+'fr').join(' '), minHeight: row.height+'px'}">
        <div v-for="cell in row.cells" :key="cell.id" class="dash-cell">
          <div v-if="cell.metric_name && cell.widget_type" class="widget-card" @contextmenu.prevent="openCtx($event, cell)">
            <!-- VALUE -->
            <template v-if="cell.widget_type==='value'">
              <div class="w-title">{{ cell.label || resolveIfLabel(cell.metric_name) || cell.metric_name }}</div>
              <div class="w-bigval">{{ formatVal(allMetrics[cell.metric_name]?.value, cell.metric_name) }}</div>
              <div class="w-time">{{ fmtTime(allMetrics[cell.metric_name]?.time) }}</div>
            </template>
            <!-- GAUGE -->
            <template v-else-if="cell.widget_type==='gauge'">
              <div class="w-title">{{ cell.label || resolveIfLabel(cell.metric_name) || cell.metric_name }}</div>
              <svg viewBox="0 0 120 72" class="gauge-svg">
                <path d="M10 66 A50 50 0 0 1 110 66" fill="none" stroke="var(--border)" stroke-width="12" stroke-linecap="round"/>
                <path d="M10 66 A50 50 0 0 1 110 66" fill="none"
                      :stroke="tempColor(allMetrics[cell.metric_name]?.value)"
                      stroke-width="12" stroke-linecap="round"
                      :stroke-dasharray="gaugeArc(cell)"/>
                <text x="60" y="64" text-anchor="middle" class="gauge-text"
                      :fill="tempColor(allMetrics[cell.metric_name]?.value)">
                  {{ formatVal(allMetrics[cell.metric_name]?.value, cell.metric_name) }}
                </text>
              </svg>
              <div class="w-time">{{ fmtTime(allMetrics[cell.metric_name]?.time) }}</div>
            </template>
            <!-- TEMP -->
            <template v-else-if="cell.widget_type==='temp'">
              <div class="w-title">{{ cell.label || resolveIfLabel(cell.metric_name) || cell.metric_name }}</div>
              <div :class="'w-temp '+tempClass(allMetrics[cell.metric_name]?.value)">
                {{ allMetrics[cell.metric_name]?.value?.toFixed(0) ?? '—' }}°C
              </div>
              <div class="thermo-bar">
                <div class="thermo-fill" :style="{width:Math.min(100,(allMetrics[cell.metric_name]?.value||0))+'%',background:tempColor(allMetrics[cell.metric_name]?.value)}"></div>
              </div>
              <div class="w-time">{{ fmtTime(allMetrics[cell.metric_name]?.time) }}</div>
            </template>
            <!-- STATUS -->
            <template v-else-if="cell.widget_type==='status'">
              <div class="w-title">{{ cell.label || resolveIfLabel(cell.metric_name) || cell.metric_name }}</div>
              <div :class="'w-status status-'+resolveStatus(allMetrics[cell.metric_name]?.value)">
                {{ resolveDisplay(cell.metric_name, allMetrics[cell.metric_name]?.value) }}
              </div>
              <div class="w-time">{{ fmtTime(allMetrics[cell.metric_name]?.time) }}</div>
            </template>
            <!-- FAN -->
            <template v-else-if="cell.widget_type==='fan'">
              <div class="w-title">{{ cell.label || resolveIfLabel(cell.metric_name) || cell.metric_name }}</div>
              <div class="fan-widget">
                <div :class="['fan-icon', fanRunning(allMetrics[cell.metric_name]?.value) ? 'fan-spin' : 'fan-stop']">
                  {{ fanRunning(allMetrics[cell.metric_name]?.value) ? '🌀' : '🔴' }}
                </div>
                <div :class="['fan-rpm', fanRunning(allMetrics[cell.metric_name]?.value) ? 'fan-ok' : 'fan-err']">
                  {{ allMetrics[cell.metric_name]?.value != null ? Math.round(allMetrics[cell.metric_name].value) + ' RPM' : '—' }}
                </div>
              </div>
              <div class="w-time">{{ fmtTime(allMetrics[cell.metric_name]?.time) }}</div>
            </template>
            <!-- LINE / BAR -->
            <template v-else-if="cell.widget_type==='line'||cell.widget_type==='bar'">
              <div class="chart-wrap" @contextmenu.prevent.stop="openCtx($event, cell)">
                <ChartWidget
                  :title="cell.label || resolveIfLabel(cell.metric_name) || cell.metric_name"
                  :series="chartSeries[cell.id] || []"
                  :thresholdHi="thresholds[cell.metric_name?.split(',')[0]?.trim()]?.threshold_hi"
                  :thresholdLo="thresholds[cell.metric_name?.split(',')[0]?.trim()]?.threshold_lo"
                  :height="row.height - 40"
                  @expand="openModal(cell)"
                />
              </div>
            </template>
            <!-- ENERGY -->
            <template v-else-if="cell.widget_type==='energy'">
              <div class="w-title">⚡ {{ cell.label || 'Energy consumption' }}</div>
              <div class="energy-period-bar">
                <button v-for="p in energyPeriods" :key="p.h"
                  :class="['ep-btn', energyHours[cell.id]===p.h?'ep-active':'']"
                  @click="setEnergyPeriod(cell, p.h)">{{ p.label }}</button>
                <button :class="['ep-btn', energyCustom[cell.id]?'ep-active':'']"
                  @click="toggleEnergyCustom(cell)">Custom</button>
              </div>
              <div v-if="energyCustom[cell.id]" class="energy-custom">
                <input type="datetime-local" v-model="energyFrom[cell.id]" class="dt-inp"/>
                <span>→</span>
                <input type="datetime-local" v-model="energyTo[cell.id]" class="dt-inp"/>
                <button class="ep-btn ep-active" @click="fetchEnergyCustom(cell)">Calculate</button>
              </div>
              <div v-if="energyData[cell.id]" class="energy-results">
                <div v-for="m in energyData[cell.id].metrics" :key="m.metric_name" class="energy-row">
                  <span class="e-name">{{ m.metric_name }}</span>
                  <span class="e-avg">⌀ {{ m.avg_w }}W</span>
                  <span class="e-kwh">{{ m.kwh }} kWh</span>
                </div>
                <div class="energy-total">
                  <span>Total</span>
                  <span class="e-total-kwh">{{ energyData[cell.id].total_kwh }} kWh</span>
                </div>
                <div v-if="cell.settings?.price_per_kwh" class="energy-cost">
                  💶 {{ (energyData[cell.id].total_kwh * cell.settings.price_per_kwh).toFixed(4) }} €
                </div>
              </div>
              <div v-else class="energy-loading">Loading...</div>
              <div class="energy-price-row" v-if="editMode">
                <label>€/kWh: <input type="number" step="0.01" v-model.number="cell.settings.price_per_kwh" class="ctrl-num" placeholder="0.15"/></label>
              </div>
            </template>
          </div>
          <div v-else class="cell-empty-view"></div>
        </div>
      </div>

      <div v-if="!layout.length" class="card empty-dash">
        <div class="empty-icon">📊</div>
        <div class="empty-text">Dashboard is empty</div>
        <div class="empty-sub">Click <strong>✏️ Edit</strong> to add metrics</div>
      </div>
    </div>

    <!-- HOME DASH CONTEXT MENU -->
    <HomeDashContextMenu ref="ctxMenu" :title="ctxWidget?.label||ctxWidget?.metric_name||''" :widget="ctxWidget" @added="onCtxAdded"/>

    <!-- VENDOR PROFILE MODAL -->
  <div v-if="showVpModal" class="modal-overlay" @click.self="showVpModal=false">
    <div class="modal-ai" style="max-width:520px">
      <div class="modal-ai-header">
        <h2>🧬 Vendor Profile generated</h2>
        <p class="modal-ai-hint">Profile saved to <code style="color:var(--accent)">vendor_profiles/custom/{{ vpResult.filename }}</code> — {{ vpResult.oid_count }} OIDs</p>
      </div>
      <div style="padding:16px">
        <pre class="vp-preview">{{ vpResultJson }}</pre>
      </div>
      <div class="modal-ai-footer">
        <button class="btn-secondary" @click="showVpModal=false">✖ Close</button>
        <button class="btn-primary" @click="downloadVpJson">⬇ Download JSON</button>
      </div>
    </div>
  </div>
  <!-- /VENDOR PROFILE MODAL -->
  <!-- SAVE TEMPLATE MODAL -->
  <div v-if="showSaveTemplate" class="modal-overlay" @click.self="showSaveTemplate=false">
    <div class="modal-ai" style="max-width:420px">
      <div class="modal-ai-header">
        <h2>💾 Save as template</h2>
        <p class="modal-ai-hint">Save the current dashboard as a template for devices of the same type.</p>
      </div>
      <div style="padding:16px;display:flex;flex-direction:column;gap:12px">
        <div>
          <label style="font-size:12px;color:var(--text-dim)">Template name</label>
          <input v-model="tplName" placeholder="npr. Ubiquiti AP Dashboard"
            style="width:100%;background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:8px;margin-top:4px;box-sizing:border-box"/>
        </div>
        <div>
          <label style="font-size:12px;color:var(--text-dim)">Device type</label>
          <input v-model="tplDeviceType" placeholder="npr. ap, router, switch"
            style="width:100%;background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:8px;margin-top:4px;box-sizing:border-box"/>
        </div>
        <div>
          <label style="font-size:12px;color:var(--text-dim)">Vendor</label>
          <input v-model="tplVendor" placeholder="npr. ubiquiti, extreme, hpe"
            style="width:100%;background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:8px;margin-top:4px;box-sizing:border-box"/>
        </div>
        <div>
          <label style="font-size:12px;color:var(--text-dim)">Description (optional)</label>
          <input v-model="tplDesc" placeholder="Brief description..."
            style="width:100%;background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:8px;margin-top:4px;box-sizing:border-box"/>
        </div>
        <div v-if="tplSaved" style="color:#4caf50;font-size:13px;text-align:center">✅ Template saved!</div>
        <div v-if="tplError" style="color:#f44336;font-size:13px">❌ {{ tplError }}</div>
      </div>
      <div class="modal-ai-footer">
        <button class="btn-secondary" @click="showSaveTemplate=false">✖ Close</button>
        <button class="btn-primary" :disabled="tplSaving" @click="saveAsTemplate">
          {{ tplSaving ? '⏳ Saving...' : '💾 Save' }}
        </button>
      </div>
    </div>
  </div>
  <!-- SAVE TEMPLATE MODAL -->
  <!-- CHART MODAL -->
    <ChartModal
      v-if="modalCell"
      :title="modalCell.label || modalCell.metric_name"
      :deviceId="deviceId"
      :metrics="modalCell.metric_name.split(',')"
      :extraMetrics="availableMetrics.map(m=>m.name)"
      :unit="guessUnit(modalCell.metric_name)"
      @close="modalCell=null"
    />

    <!-- SYSLOG -->
    <div class="card">
      <div class="card-title">📋 Syslog <span class="syslog-count">{{ syslogEvents.length }}</span></div>
      <div class="syslog-filters">
        <select v-model="syslogFilter.severity" @change="loadSyslog" class="f-select">
          <option value="">All severities</option>
          <option v-for="(n,i) in SEV_NAMES" :key="i" :value="i">{{ n }}</option>
        </select>
        <select v-model="syslogFilter.hours" @change="loadSyslog" class="f-select">
          <option value="1">1 hour</option><option value="6">6 hours</option>
          <option value="24">24 hours</option><option value="168">7 days</option>
        </select>
        <input v-model="syslogFilter.search" @input="debouncedSyslog" placeholder="Search..." class="f-search"/>
        <button class="btn-refresh" @click="loadSyslog">↻</button>
      </div>
      <div v-if="!syslogEvents.length" class="syslog-empty">No messages</div>
      <div class="syslog-table-wrap" v-else>
        <table class="syslog-table">
          <thead><tr><th>Time</th><th>Severity</th><th>App</th><th>Message</th></tr></thead>
          <tbody>
            <tr v-for="e in syslogEvents" :key="e.id" :class="sevClass(e.severity)">
              <td class="sev-time">{{ fmtTime(e.received_at) }}</td>
              <td><span :class="'sev-badge sev-'+e.severity">{{ sevName(e.severity) }}</span></td>
              <td class="sev-app">{{ e.app_name||'—' }}</td>
              <td class="sev-msg">{{ e.message }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
  <!-- AI Dashboard Preview Modal -->
  <div v-if="aiPreview" class="modal-overlay" @click.self="aiPreview=null">
    <div class="modal-ai">
      <div class="modal-ai-header">
        <h2>🤖 AI dashboard suggestion</h2>
        <p class="modal-ai-hint">AI has analyzed the metrics and suggested the dashboard below. Confirm or reject.</p>
      </div>
      <div class="modal-ai-preview">
        <div v-for="(row, ri) in aiPreview" :key="row.id" class="preview-row-wrap">
          <div class="preview-row-check">
            <input type="checkbox" :id="'row-check-'+ri" v-model="aiSelectedRows[ri]" class="row-checkbox"/>
            <label :for="'row-check-'+ri" class="row-check-label">Row {{ ri+1 }}</label>
          </div>
          <div class="preview-row" :class="{disabled: !aiSelectedRows[ri]}">
            <div v-for="cell in row.cells" :key="cell.metric_name" class="preview-cell"
                 :style="{flex: 1}">
              <div class="preview-widget" :class="'pw-'+cell.widget_type">
                <div class="pw-type">{{ cell.widget_type }}</div>
                <div class="pw-title">{{ cell.title }}</div>
                <div class="pw-metric">{{ cell.metric_name }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>
      <div class="modal-ai-footer">
        <div class="preview-sel-btns">
          <button class="btn-xs" @click="aiSelectedRows=aiPreview.map(()=>true)">All ✅</button>
          <button class="btn-xs" @click="aiSelectedRows=aiPreview.map(()=>false)">None ❌</button>
        </div>
        <button class="btn-secondary" @click="aiPreview=null">✖ Reject</button>
        <button class="btn-secondary" @click="appendAiDashboard">➕ Add selected</button>
        <button class="btn-primary" @click="applyAiDashboard">✅ Replace dashboard</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import ChartWidget from '../components/ChartWidget.vue'
import ChartModal from '../components/ChartModal.vue'
import HomeDashContextMenu from '../components/HomeDashContextMenu.vue'
import { useRoute } from 'vue-router'
import axios from 'axios'
// ── Role check ──
const isAdmin = computed(() => {
  const token = localStorage.getItem('token')
  if (!token) return false
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return payload.role === 'admin'
  } catch { return false }
})

import { Chart, registerables } from 'chart.js'
import 'chartjs-adapter-date-fns'
Chart.register(...registerables)

const route = useRoute()
const deviceId = parseInt(route.params.id)

// State
const device = ref(null)
const timeRange = ref('6')
const uptime = ref('')
const sysInfo = ref({ name:'', descr:'', location:'' })
const allMetrics = ref({})
const ifNames = ref({})
const layout = ref([])
const editMode = ref(false)
const metricSearch = ref('')
const dragMetric = ref(null)
const dragOverCell = ref(null)
const syslogEvents = ref([])
const syslogFilter = ref({ severity:'', hours:'24', search:'' })
const discovering = ref(false)
const testing = ref(false)
const testResult = ref(null)
const chartRefs = {}
const chartInstances = {}
let timer = null, searchTimer = null

// Computed
const availableMetrics = computed(() => {
  return Object.entries(allMetrics.value)
    .filter(([n]) => guessType(n) !== 'skip')
    .map(([name, m]) => ({ name, value: m.value }))
    .sort((a,b) => a.name.localeCompare(b.name))
})

const filteredMetrics = computed(() => {
  if (!metricSearch.value) return availableMetrics.value
  const q = metricSearch.value.toLowerCase()
  return availableMetrics.value.filter(m =>
    m.name.toLowerCase().includes(q) ||
    (resolveIfLabel(m.name)||'').toLowerCase().includes(q)
  )
})

// Helpers
const VALUE_MAPS = { health: {1:'Other',2:'OK',3:'Degraded',4:'Failed',5:'Not Present'} }
const guessType = (name) => {
  const n = name.toLowerCase()
  if (n.includes('temp')&&!n.includes('name')) return 'temp'
  if (n.includes('status')||n.includes('health')||n.includes('mem total')) return 'status'
  if (n.includes('name')||n==='sys_uptime'||n.startsWith('oid ')) return 'skip'
  return 'value'
}
const resolveStatus = (v) => {
  if (v==null) return 'unknown'
  const r=Math.round(v); return r===2?'ok':r===3?'warn':r>=4?'crit':'unknown'
}
const resolveDisplay = (name, v) => {
  if (v==null) return '—'
  const n=name.toLowerCase(), r=Math.round(v)
  if (n.includes('health')||n.includes('status')||n.includes('mem total')||n.includes('fan'))
    return VALUE_MAPS.health[r]||String(v)
  return String(v)
}
const tempClass = (v) => !v?'':v>=80?'temp-crit':v>=60?'temp-warn':v>=45?'temp-notice':'temp-ok'
const tempColor = (v) => !v?'var(--text-dim)':v>=80?'#f44336':v>=60?'#ff9800':v>=45?'#4fc3f7':'#4caf50'
const formatVal = (v, metric_name) => {
  if (v==null) return '—'
  if (typeof v==='number') {
    const n = (metric_name||'').toLowerCase()
    // Uptime — ticks (1/100s) → dni/ure/minute
    if (n.includes('uptime') || n.includes('sysuptime') || n === 'sys_uptime') {
      const s = Math.floor(v / 100)
      const d = Math.floor(s / 86400)
      const h = Math.floor((s % 86400) / 3600)
      const m = Math.floor((s % 3600) / 60)
      if (d > 0) return '⏱ ' + d + 'd ' + h + 'h ' + m + 'm'
      if (h > 0) return '⏱ ' + h + 'h ' + m + 'm'
      return '⏱ ' + m + 'm'
    }
    // Temperatura
    if (n.includes('temp') && !n.includes('name')) {
      return '🌡️ ' + v.toFixed(1) + ' °C'
    }
    // Moč / PSU - W ali kW (ne txpower ki je dBm!)
    if ((n.includes('psu') || n.includes('capacity') || n.includes('watt')) && !n.includes('txpower') && !n.includes('tx_power')) {
      if (v >= 1000) return '⚡ ' + (v/1000).toFixed(2) + ' kW'
      return '⚡ ' + v.toFixed(0) + ' W'
    }
    // Bps / promet
    if (n.includes('bps') || n.includes('_bps')) {
      if (v>1e9) return '📶 ' + (v/1e9).toFixed(2)+' Gbps'
      if (v>1e6) return '📶 ' + (v/1e6).toFixed(2)+' Mbps'
      if (v>1e3) return '📶 ' + (v/1e3).toFixed(1)+' kbps'
      return '📶 ' + v.toFixed(0)+' bps'
    }
    // Bytes (raw counters) → MB/GB
    if (n.includes('bytes') || n.includes('octets') || n.includes('rx_byte') || n.includes('tx_byte')) {
      if (v>1e9) return '💾 ' + (v/1e9).toFixed(2)+' GB'
      if (v>1e6) return '💾 ' + (v/1e6).toFixed(2)+' MB'
      if (v>1e3) return '💾 ' + (v/1e3).toFixed(1)+' KB'
      return '💾 ' + v.toFixed(0)+' B'
    }
    // Klienti / clients
    if (n.includes('client') || n.includes('station') || n.includes('assoc')) {
      return '👥 ' + Math.round(v)
    }
    // Kanal / channel
    if (n.includes('channel') || n.includes('chan')) {
      return '📡 CH' + Math.round(v)
    }
    // Signal dBm
    if (n.includes('signal') || n.includes('rssi') || n.includes('noise') || n.includes('snr')) {
      return '📶 ' + v.toFixed(0)+' dBm'
    }
    // Procenti
    if (n.includes('cpu') || n.includes('util') || n.includes('percent') || n.includes('load')) {
      return '📊 ' + v.toFixed(1) + ' %'
    }
    // Voltage
    if (n.includes('volt')) {
      return '⚡ ' + (v/10).toFixed(1) + ' V'
    }
    // Splošno
    if (v>1e9) return (v/1e9).toFixed(2)+' G'
    if (v>1e6) return (v/1e6).toFixed(2)+' M'
    if (v>1e3) return (v/1e3).toFixed(1)+' K'
    return v%1===0?String(v):v.toFixed(2)
  }
  return String(v)
}
const gaugeArc = (cell) => {
  const v = allMetrics.value[cell.metric_name]?.value??0
  const max = cell.settings?.max||100
  return `${Math.min(1,Math.max(0,v/max))*157} 157`
}
const fmtTime = (t) => t?new Date(t).toLocaleString('en-GB',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}):'—'
const formatUptime = (t) => { const s=Math.floor(t/100),d=Math.floor(s/86400),h=Math.floor((s%86400)/3600),m=Math.floor((s%3600)/60); return d>0?`${d}d ${h}h ${m}m`:`${h}h ${m}m` }
const discLabel = (s) => ({pending:'— Pending',profile_found:'✓ profile',wizard_needed:'⚠ wizard',unreachable:'✗ unreachable'}[s]||s||'—')
const SEV_NAMES = ['EMERG','ALERT','CRIT','ERROR','WARN','NOTICE','INFO','DEBUG']
const sevName = (s) => SEV_NAMES[s]??s
const sevClass = (s) => s<=2?'sev-row-crit':s<=4?'sev-row-warn':''

// Interface label resolver
const resolveIfLabel = (metric_name) => {
  const m = metric_name.match(/^(.+)\.(\d+)(_bps)?$/)
  if (!m) return null
  const idx = parseInt(m[2])
  const info = ifNames.value[idx]
  if (!info) return null
  const parts = []
  if (info.name) parts.push(info.name)
  if (info.alias && info.alias !== info.name) parts.push(info.alias)
  return parts.join(' · ')
}

// Grid operations
const addRow = (cols) => {
  const id = 'row_'+Date.now()
  const cells = Array.from({length:cols}, (_,i) => ({
    id: `${id}_c${i}`, metric_name: null, widget_type: 'value', label: '', settings: {}, _addMetric: ''
  }))
  const equal = Math.floor(100 / cols)
  const rest = 100 - equal * (cols - 1)
  const widths = Array.from({length: cols}, (_, i) => i === cols-1 ? rest : equal)
  layout.value.push({ id, height: 200, cols, widths, cells })
}

const resizeCells = (row, target) => {
  const current = row.cells.length
  if (target > current) {
    for (let i=current; i<target; i++)
      row.cells.push({id:`${row.id}_c${i}_${Date.now()}`, metric_name:null, widget_type:'value', label:'', settings:{}})
  } else {
    row.cells = row.cells.slice(0, target)
  }
  // Posodobi widths - enakomerna porazdelitev
  const equal = Math.floor(100 / target)
  const rest = 100 - equal * (target - 1)
  row.widths = Array.from({length: target}, (_, i) => i === target-1 ? rest : equal)
  row.cols = target
}

const updateWidth = (row, idx, val) => {
  if (isNaN(val) || val < 5) return
  // Nastavi vrednost za ta stolpec
  row.widths[idx] = val
  // Zadnji stolpec se avtomatsko prilagodi
  const lastIdx = row.widths.length - 1
  if (idx !== lastIdx) {
    const sumOthers = row.widths.slice(0, lastIdx).reduce((a,b) => a+b, 0)
    row.widths[lastIdx] = Math.max(5, 100 - sumOthers)
  }
}

const widthsTotal = (row) => row.widths.reduce((a,b) => a+b, 0)

const moveRow = (i, dir) => {
  const arr = [...layout.value]
  const [item] = arr.splice(i, 1)
  arr.splice(i+dir, 0, item)
  layout.value = arr
}

const clearCell = (cell) => { cell.metric_name=null; cell.widget_type='value'; cell.label='' }
const fanRunning = (val) => val != null && Number(val) > 0

// Multi-series helpers
const cellMetrics = (cell) => cell.metric_name ? cell.metric_name.split(',').map(m=>m.trim()).filter(Boolean) : []

const addMetricToCell = (cell) => {
  if (!cell._addMetric) return
  const current = cellMetrics(cell)
  if (current.includes(cell._addMetric)) { cell._addMetric=''; return }
  current.push(cell._addMetric)
  cell.metric_name = current.join(',')
  // Force reaktivnost
  const added = cell._addMetric
  cell._addMetric = null
  setTimeout(() => { cell._addMetric = '' }, 0)
}

const removeMetricFromCell = (cell, idx) => {
  const current = cellMetrics(cell)
  current.splice(idx, 1)
  cell.metric_name = current.join(',') || null
}

// Drag & drop
const onMetricDragStart = (m) => { dragMetric.value = m }
const onDropCell = (cell) => {
  if (!dragMetric.value) return
  const metrics = cellMetrics(cell)
  // Če je že line/bar graf — dodaj k obstoječim metrikam
  if ((cell.widget_type==='line'||cell.widget_type==='bar') && cell.metric_name) {
    if (!metrics.includes(dragMetric.value.name)) {
      metrics.push(dragMetric.value.name)
      cell.metric_name = metrics.join(',')
    }
  } else {
    cell.metric_name = dragMetric.value.name
    if (!cell.widget_type) cell.widget_type = guessType(dragMetric.value.name)==='temp'?'temp':'value'
  }
  if (!('_addMetric' in cell)) cell._addMetric = ''
  dragMetric.value = null
  dragOverCell.value = null
}

// API calls
// Sidebar scroll follow
const sidebarEl = ref(null)
const onPageScroll = () => {
  if (!sidebarEl.value) return
  const top = Math.max(0, window.scrollY)
  sidebarEl.value.style.transform = `translateY(${top}px)`
  sidebarEl.value.style.maxHeight = window.innerHeight + 'px'
}

// Sidebar scroll follow
const modalCell = ref(null)
const openModal = (cell) => { modalCell.value = cell }

// Chart series data { cell_id: [{name, data, unit}] }
const chartSeries = ref({})

const guessUnit = (metric_name) => {
  const n = (metric_name||'').toLowerCase()
  if (n.includes('temp')) return '°C'
  // Status metrike nimajo enote - preveri PRED psu/capacity
  if (n.includes('status') || n.includes('health') || n.includes('fan')) return ''
  if (n.includes('capacity') || n.includes('watt')) return 'W'
  if (n.includes('psu') && !n.includes('status')) return 'W'
  if (n.includes('bps')) return 'bps'
  if (n.includes('cpu')||n.includes('util')) return '%'
  return ''
}

const loadChartSeries = async () => {
  // Zberi vse celice ki potrebujejo podatke
  const cells = []
  for (const row of layout.value) {
    for (const cell of row.cells) {
      if (cell.widget_type !== 'line' && cell.widget_type !== 'bar') continue
      if (!cell.metric_name) continue
      cells.push(cell)
    }
  }
  // Paralelni klici za vse celice
  await Promise.all(cells.map(async (cell) => {
    const metrics = cell.metric_name.split(',').map(m=>m.trim())
    const series = []
    await Promise.all(metrics.map(async (metric) => {
      try {
        const r = await axios.get(`/api/metrics/${deviceId}`, {
          params: { metric, hours: timeRange.value }
        })
        series.push({ name: metric, data: r.data.reverse(), unit: guessUnit(metric) })
      } catch {}
    }))
    const cellMetricName = cell.metric_name?.split(',')[0]?.trim()
    const th = thresholds.value[cellMetricName]
    if (th) {
      series._thresholdHi = th.threshold_hi
      series._thresholdLo = th.threshold_lo
    }
    chartSeries.value[cell.id] = series
  }))
}

// Energy widget state
const energyData = ref({})
const energyHours = ref({})
const energyFrom = ref({})
const energyTo = ref({})
const energyCustom = ref({})
const energyPeriods = [
  {h:1,label:'1h'},{h:24,label:'24h'},{h:72,label:'3d'},{h:168,label:'7d'},{h:720,label:'30d'}
]

const fetchEnergy = async (cell, hours) => {
  if (!cell.metric_name) return
  try {
    const r = await axios.get(`/api/devices/${deviceId}/energy`, {
      params: { metrics: cell.metric_name, hours }
    })
    energyData.value[cell.id] = r.data
  } catch {}
}

const fetchEnergyCustom = async (cell) => {
  const from = energyFrom.value[cell.id]
  const to = energyTo.value[cell.id]
  if (!from || !to) return
  try {
    const r = await axios.get(`/api/devices/${deviceId}/energy`, {
      params: { metrics: cell.metric_name, from_ts: from, to_ts: to, hours: 0 }
    })
    energyData.value[cell.id] = r.data
  } catch {}
}

const setEnergyPeriod = (cell, hours) => {
  energyHours.value[cell.id] = hours
  energyCustom.value[cell.id] = false
  fetchEnergy(cell, hours)
}

const toggleEnergyCustom = (cell) => {
  energyCustom.value[cell.id] = !energyCustom.value[cell.id]
}

const initEnergyWidgets = () => {
  for (const row of layout.value) {
    for (const cell of row.cells) {
      if (cell.widget_type === 'energy' && cell.metric_name) {
        if (!energyHours.value[cell.id]) energyHours.value[cell.id] = 24
        fetchEnergy(cell, energyHours.value[cell.id])
      }
    }
  }
}

const loadDevice = async () => { const r=await axios.get(`/api/devices/${deviceId}`); device.value=r.data }
const thresholds = ref({})  // metric_name -> threshold objekt

const loadThresholds = async () => {
  try {
    const r = await axios.get(`/api/devices/${deviceId}/thresholds`)
    const map = {}
    for (const t of r.data) map[t.metric_name] = t
    thresholds.value = map
    // Nastavi _th_hi/_th_lo na celicah
    for (const row of layout.value) {
      for (const cell of row.cells) {
        const m = cell.metric_name?.split(',')[0]?.trim()
        if (m && map[m]) {
          cell._th_hi = map[m].threshold_hi
          cell._th_lo = map[m].threshold_lo
          cell._th_sev = map[m].severity || 'warning'
        }
      }
    }
  } catch {}
}

const toggleNotify = async () => {
  const enabled = !device.value?.notify_enabled
  try {
    await axios.put(`/api/devices/${deviceId}/notify`, { enabled })
    device.value.notify_enabled = enabled
  } catch(e) { alert('Error: ' + e.message) }
}

const saveThreshold = async (cell) => {
  const metric = cell.metric_name?.split(',')[0]?.trim()
  if (!metric) return
  try {
    await axios.put(`/api/devices/${deviceId}/thresholds`, {
      metric_name: metric,
      threshold_hi: cell._th_hi || null,
      threshold_lo: cell._th_lo || null,
      severity: cell._th_sev || 'warning',
      enabled: true
    })
    thresholds.value[metric] = { threshold_hi: cell._th_hi, threshold_lo: cell._th_lo, severity: cell._th_sev }
    await loadChartSeries()
  } catch(e) { alert('Error: ' + e.message) }
}

const deleteThreshold = async (cell) => {
  const metric = cell.metric_name?.split(',')[0]?.trim()
  if (!metric) return
  try {
    await axios.delete(`/api/devices/${deviceId}/thresholds/${metric}`)
    delete thresholds.value[metric]
    cell._th_hi = null; cell._th_lo = null
    await loadChartSeries()
  } catch(e) { alert('Error: ' + e.message) }
}
const loadIfNames = async () => {
  try {
    const r = await axios.get(`/api/devices/${deviceId}/interfaces`)
    r.data.forEach(i => {
      const idx = i.if_index ?? i.idx
      if (idx) ifNames.value[idx] = { name:i.if_name||'', descr:i.if_descr||'', alias:i.if_alias||'' }
    })
  } catch {}
}
const loadMetrics = async () => {
  try {
    const r = await axios.get(`/api/metrics/${deviceId}/latest`)
    allMetrics.value = r.data
    if (r.data.sys_uptime) uptime.value = formatUptime(r.data.sys_uptime.value)
  } catch {}
  // Preskoči SNMP sysinfo za ping/http naprave
  if (!['ping','http'].includes(device.value?.monitor_type)) {
    try {
      const r = await axios.get(`/api/devices/${deviceId}/sysinfo`)
      if (r.data) { sysInfo.value.name=r.data.sys_name||''; sysInfo.value.descr=r.data.sys_descr||''; sysInfo.value.location=r.data.sys_location||'' }
    } catch {}
  }
}
const loadDashboard = async () => {
  try {
    const r = await axios.get(`/api/devices/${deviceId}/dashboard`)
    layout.value = (r.data.layout || []).map(row => {
      const cols = parseInt(row.cols) || 1
      const equal = Math.floor(100 / cols)
      const rest = 100 - equal * (cols - 1)
      const defaultWidths = Array.from({length: cols}, (_, i) => i === cols-1 ? rest : equal)
      return {
        ...row,
        height: parseInt(row.height) || 200,
        cols: Array.isArray(row.widths) && row.widths.length > cols ? row.widths.length : cols,
        widths: Array.isArray(row.widths) && row.widths.length > 0 ? row.widths : defaultWidths,
        cells: (row.cells || []).map(cell => ({
          ...cell,
          settings: cell.settings || {}
        }))
      }
    })
  } catch {}
}
const aiBuilding = ref(false)
const aiPreview = ref(null)
const showSaveTemplate = ref(false)
const tplName = ref('')
const genProfileLoading = ref(false)
const showVpModal       = ref(false)
const vpResult          = ref({filename:'', oid_count:0, profile:{}})
const vpResultJson      = ref('')
const tplDeviceType = ref('')
const tplVendor = ref('')
const tplDesc = ref('')
const tplSaving = ref(false)
const tplSaved = ref(false)
const tplError = ref('')
const aiSelectedRows = ref([])
const previousLayout = ref(null)

const buildAiDashboard = async () => {
  aiBuilding.value = true
  try {
    // Najprej preveri ali ima naprava dovolj metrik
    const check = await axios.get(`/api/devices/${deviceId}/ai-ready`)
    if (!check.data.ready) {
      const msg = `⏳ Device does not have enough data for AI dashboard yet.\n\n` +
        `Tier1 metrics: ${check.data.tier1_metrics}\n` +
        `Required: at least 5\n\n` +
        `Wait ${check.data.wait_minutes} minutes for the poller to collect data, then try again.`
      alert(msg)
      return
    }
    const r = await axios.post(`/api/ai/build-dashboard/${deviceId}`, {}, { timeout: 90000 })
    if (r.data.error) { alert('Error: ' + r.data.error); return }
    aiPreview.value = r.data.layout || []
    aiSelectedRows.value = (r.data.layout || []).map(() => true)
  } catch(e) {
    alert('Error: ' + e.message)
  } finally {
    aiBuilding.value = false
  }
}

const applyAiDashboard = async () => {
  // Shrani prejšnji layout za revert
  previousLayout.value = JSON.parse(JSON.stringify(layout.value))
  layout.value = (aiPreview.value || []).filter((_,ri) => aiSelectedRows.value[ri] !== false).map(row => {
    const cols = row.cols || row.cells?.length || 1
    const equal = Math.floor(100/cols)
    const rest = 100 - equal*(cols-1)
    return {
      ...row,
      cols,
      widths: row.widths || Array.from({length:cols},(_,i)=>i===cols-1?rest:equal),
      cells: (row.cells||[]).map((cell,ci)=>({
        ...cell,
        id: cell.id || `${row.id || 'row'+Date.now()}_c${ci}_${Date.now()}`,
        settings: cell.settings||{}
      }))
    }
  })
  aiPreview.value = null
  await saveDashboard()
  await nextTick()
  await loadChartSeries()
}

const generateVendorProfile = async () => {
  genProfileLoading.value = true
  try {
    const r = await axios.post(`/api/devices/${deviceId}/generate-vendor-profile`)
    if (r.data.ok) {
      vpResult.value     = r.data
      vpResultJson.value = JSON.stringify(r.data.profile, null, 2)
      showVpModal.value  = true
    } else {
      alert('Error: ' + (r.data.error || 'neznana'))
    }
  } catch(e) {
    alert('Generate profile error: ' + (e.response?.data?.detail || e.message))
  } finally {
    genProfileLoading.value = false
  }
}

const downloadVpJson = () => {
  const blob = new Blob([vpResultJson.value], {type: 'application/json'})
  const url  = URL.createObjectURL(blob)
  const a    = document.createElement('a')
  a.href     = url
  a.download = vpResult.value.filename || 'vendor_profile.json'
  a.click()
  URL.revokeObjectURL(url)
}

const saveAsTemplate = async () => {
  tplSaving.value = true
  tplSaved.value = false
  tplError.value = ''
  try {
    const r = await axios.post(`/api/templates/from-dashboard/${deviceId}`, {
      name: tplName.value || undefined,
      description: tplDesc.value || undefined,
      vendor: tplVendor.value || undefined,
      device_type: tplDeviceType.value || undefined,
    })
    if (r.data.error) { tplError.value = r.data.error; return }
    tplSaved.value = true
    setTimeout(() => { showSaveTemplate.value = false; tplSaved.value = false }, 2000)
  } catch(e) {
    tplError.value = e.message
  } finally {
    tplSaving.value = false
  }
}

const appendAiDashboard = async () => {
  previousLayout.value = JSON.parse(JSON.stringify(layout.value))
  const newRows = (aiPreview.value || []).filter((_,ri) => aiSelectedRows.value[ri] !== false).map((row, ri) => {
    const cols = row.cols || row.cells?.length || 1
    const equal = Math.floor(100/cols)
    const rest = 100 - equal*(cols-1)
    const rowId = `ai_append_${Date.now()}_r${ri}`
    return {
      ...row,
      id: rowId,
      cols,
      widths: row.widths || Array.from({length:cols},(_,i)=>i===cols-1?rest:equal),
      cells: (row.cells||[]).map((cell,ci)=>({
        ...cell,
        id: `${rowId}_c${ci}`,
        settings: cell.settings||{}
      }))
    }
  })
  layout.value = [...layout.value, ...newRows]
  aiPreview.value = null
  await saveDashboard()
  await nextTick()
  await loadChartSeries()
}

const revertDashboard = async () => {
  if (!previousLayout.value) return
  layout.value = previousLayout.value
  previousLayout.value = null
  await saveDashboard()
}

const saveDashboard = async () => {
  await axios.post(`/api/devices/${deviceId}/dashboard`, { layout: layout.value })
}
const loadSyslog = async () => {
  try {
    const params = {device_id:deviceId, hours:syslogFilter.value.hours, limit:200}
    if (syslogFilter.value.severity!=='') params.severity=syslogFilter.value.severity
    if (syslogFilter.value.search) params.search=syslogFilter.value.search
    const r = await axios.get('/api/syslog', {params})
    syslogEvents.value = r.data
  } catch {}
}
const runTestNow = async () => {
  testing.value = true
  testResult.value = null
  try {
    const r = await axios.post(`/api/devices/${deviceId}/test_now`)
    testResult.value = r.data.result
    const res = r.data.result
    const type = r.data.monitor_type
    if (type === 'ping') {
      const status = res.reachable
        ? `✅ OK — RTT avg: ${res.rtt_avg?.toFixed(1)} ms, Loss: ${res.loss_pct}%`
        : `❌ UNREACHABLE — Loss: ${res.loss_pct}%`
      alert(`Ping test result:
${status}`)
    } else if (type === 'http') {
      const status = res.reachable
        ? `✅ OK — HTTP ${res.status_code}, Response: ${res.response_ms} ms`
        : `❌ ERROR — ${res.error || 'unreachable'}`
      alert(`HTTP test result:
${status}`)
    }
    await loadMetrics()
  } catch(e) {
    alert('Test error: ' + e.message)
  } finally {
    testing.value = false
  }
}

const runDiscover = async () => {
  discovering.value = true
  try {
    const r = await axios.post(`/api/devices/${deviceId}/discover`, {}, { timeout: 180000 })
    const res = r.data
    const msg = `Discovery complete!\nStatus: ${res.status}\nProfile: ${res.profile_name || '—'}\nTier1 OIDs: ${res.oids_inserted || 0}\nTier2 catalog: ${res.tier2_inserted || 0} OIDs`
    alert(msg)
    await loadAll()
  }
  catch(e) { alert('Discovery error: '+e.message) }
  finally { discovering.value = false }
}
const debouncedSyslog = () => { clearTimeout(searchTimer); searchTimer=setTimeout(loadSyslog,500) }

const toggleEdit = async () => {
  if (editMode.value) {
    await saveDashboard()
    editMode.value = false
    await nextTick()
    renderCharts()
  } else {
    editMode.value = true
  }
}

const renderCharts = async () => {
  await nextTick()
  for (const row of layout.value) {
    for (const cell of row.cells) {
      if (cell.widget_type!=='line' && cell.widget_type!=='bar') continue
      if (!cell.metric_name) continue
      const canvas = chartRefs[cell.id]
      if (!canvas) continue
      if (chartInstances[cell.id]) chartInstances[cell.id].destroy()
      try {
        const r = await axios.get(`/api/metrics/${deviceId}`, {params:{metric:cell.metric_name, hours:timeRange.value}})
        if (!r.data.length) continue
        const data = r.data.reverse()
        chartInstances[cell.id] = new Chart(canvas, {
          type: cell.widget_type==='bar'?'bar':'line',
          data: {
            datasets: [{
              label: cell.label||cell.metric_name,
              data: data.map(d=>({x:new Date(d.time), y:d.value})),
              borderColor:'var(--accent)',
              backgroundColor: cell.widget_type==='bar'?'rgba(79,195,247,0.5)':'rgba(79,195,247,0.1)',
              borderWidth:2, pointRadius:0, tension:0.3, fill:cell.widget_type==='line'
            }]
          },
          options: {
            responsive:true, maintainAspectRatio:false,
            scales: {
              x:{type:'time', ticks:{color:'var(--text-dim)',maxTicksLimit:8}, grid:{color:'var(--border)'}},
              y:{ticks:{color:'var(--text-dim)'}, grid:{color:'var(--border)'}}
            },
            plugins:{legend:{display:false}}
          }
        })
      } catch(e) { console.error('Chart',cell.metric_name,e) }
    }
  }
}

const loadAll = async () => {
  await loadDevice()
  await Promise.all([
    loadIfNames(),
    loadMetrics(),
    loadSyslog(),
    loadThresholds(),
  ])
  initEnergyWidgets()
}

// Context menu za Home Dashboard
const ctxMenu = ref(null)
const ctxWidget = ref(null)

const openCtx = (event, cell) => {
  const metrics = cell.metric_name ? cell.metric_name.split(',').map(m=>m.trim()) : []
  const firstMetric = metrics[0] || ''
  const th = thresholds.value[firstMetric]
  // Ohrani originalni widget_type - line, gauge, value, status, temp, energy
  const wtype = cell.widget_type || 'value'
  ctxWidget.value = {
    source: 'device',
    device_id: deviceId,
    metric_name: cell.metric_name,
    metrics: metrics,
    widget_type: wtype,
    label: cell.label || firstMetric,
    unit: guessUnit(firstMetric),
    threshold_hi: th?.threshold_hi || null,
    threshold_lo: th?.threshold_lo || null,
    settings: cell.settings || {},
  }
  ctxMenu.value?.open(event)
}

const openRowCtx = (event, row) => {
  const QUEUE_KEY = 'hdash_queue'
  const current = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]')
  let added = 0
  for (const cell of row.cells) {
    if (!cell.metric_name || !cell.widget_type) continue
    if (cell.widget_type === 'energy') continue  // energy preskoči
    const metrics = cell.metric_name.split(',').map(m=>m.trim())
    const firstMetric = metrics[0]
    const th = thresholds.value[firstMetric]
    const widget = {
      qid: 'q_' + Date.now() + Math.random(),
      source: 'device',
      device_id: deviceId,
      metric_name: cell.metric_name,
      metrics: metrics,
      widget_type: cell.widget_type,  // ohrani originalni tip!
      label: cell.label || firstMetric,
      unit: guessUnit(firstMetric),
      threshold_hi: th?.threshold_hi || null,
      threshold_lo: th?.threshold_lo || null,
      settings: cell.settings || {},
    }
    const exists = current.some(w => w.device_id===widget.device_id && w.metric_name===widget.metric_name)
    if (!exists) { current.push(widget); added++ }
  }
  if (added > 0) {
    localStorage.setItem(QUEUE_KEY, JSON.stringify(current))
    alert('✅ Added ' + added + ' widget(s) from row! Go to Home → Edit dashboard.')
  }
}

const onCtxAdded = (w) => {
  // Kratko obvestilo
  console.log('Dodano na Home Dashboard:', w.label || w.metric_name)
}

onMounted(async () => {
  await loadDashboard()
  await nextTick()
  // Vzporedno: grafi takoj, ostalo v ozadju
  loadChartSeries()
  loadAll()
  timer = setInterval(async () => { await loadMetrics(); await loadChartSeries() }, 60000)
  window.addEventListener('scroll', onPageScroll)
})
onUnmounted(() => {
  window.removeEventListener('scroll', onPageScroll)
  if (timer) clearInterval(timer)
  if (searchTimer) clearTimeout(searchTimer)
  Object.values(chartInstances).forEach(c => c.destroy())
})
</script>

<style scoped>
.device-dash{padding:16px;max-width:1600px;margin:0 auto}
.top-bar{display:flex;align-items:center;gap:12px;margin-bottom:16px;flex-wrap:wrap}
.btn-back{background:none;border:1px solid var(--border);color:var(--text-dim);padding:6px 12px;border-radius:6px;cursor:pointer}
.device-title{display:flex;align-items:center;gap:8px;flex:1;flex-wrap:wrap}
.device-name{font-size:18px;font-weight:700;color:var(--text)}
.top-actions{display:flex;align-items:center;gap:8px;margin-left:auto}
.btn-disc,.btn-edit,.btn-edit-on,.btn-oids{padding:6px 14px;border-radius:6px;cursor:pointer;border:none;font-size:13px}
.btn-disc{background:var(--surface2);color:var(--text)}
.btn-test-now{padding:6px 14px;border-radius:6px;cursor:pointer;border:none;font-size:13px;background:#0a2a0a;border:1px solid #2e7d32;color:#4caf50;font-weight:600}
.btn-test-now:hover{background:#1b5e20;color:#fff}
.btn-test-now:disabled{opacity:.5;cursor:not-allowed}
.btn-test-now{padding:6px 14px;border-radius:6px;cursor:pointer;border:none;font-size:13px;background:#0a2a0a;border:1px solid #2e7d32;color:#4caf50;font-weight:600}
.btn-test-now:hover{background:#1b5e20;color:#fff}
.btn-test-now:disabled{opacity:.5;cursor:not-allowed}
.btn-edit{background:var(--surface2);color:var(--text)}
.btn-edit-on{background:var(--accent);color:#000}
.btn-oids{background:var(--surface2);color:var(--text)}
.time-select{background:var(--surface2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:6px}
.spin{display:inline-block;animation:spin 1s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}

/* Sysinfo */
.card{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;margin-bottom:16px}
.di-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}
.di-item{display:flex;flex-direction:column;gap:4px}
.di-item.wide{grid-column:span 2}
.di-label{font-size:10px;text-transform:uppercase;color:var(--text-dim);letter-spacing:.5px}
.di-val{font-size:14px;color:var(--text)}
.di-val.mono{font-family:monospace;font-size:12px}
.di-val.hi{color:var(--accent);font-weight:600}
.di-val.small{font-size:11px}
.disc-badge{padding:2px 8px;border-radius:4px;font-size:12px;background:var(--surface2)}
.vendor{padding:2px 8px;border-radius:4px;font-size:11px;background:var(--surface2);color:var(--text-dim)}
.profile-badge{padding:2px 8px;border-radius:4px;font-size:11px;background:#1e3a5f;color:#7ec8e3}
.uptime{color:var(--accent);font-size:13px}

/* Edit panel */
.edit-panel{padding:0;overflow:hidden}
.edit-header{display:flex;align-items:center;gap:8px;padding:12px 16px;border-bottom:1px solid var(--border);flex-wrap:wrap}
.edit-title{font-weight:700;font-size:14px;margin-right:8px}
.btn-sm{padding:5px 12px;border-radius:6px;cursor:pointer;border:1px solid var(--border);background:var(--surface2);color:var(--text);font-size:12px}
.btn-sm:hover{background:var(--accent);color:#000}
.edit-body{display:flex;align-items:flex-start;gap:0}
.metric-sidebar{width:240px;min-width:240px;border-right:1px solid var(--border);display:flex;flex-direction:column;flex-shrink:0;overflow:hidden}
.sidebar-title{padding:10px 12px;font-size:12px;font-weight:600;color:var(--text-dim);text-transform:uppercase;border-bottom:1px solid var(--border)}
.metric-search{margin:8px;padding:6px 8px;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px}
.metric-list{overflow-y:auto;flex:1}
.metric-item{padding:8px 12px;cursor:grab;border-bottom:1px solid var(--border);transition:background .15s}
.metric-item:hover{background:var(--surface2)}
.metric-item:active{cursor:grabbing}
.mi-name{display:block;font-size:12px;font-family:monospace;color:var(--text)}
.mi-iflabel{display:block;font-size:10px;color:var(--accent);margin-top:1px}
.mi-val{display:block;font-size:11px;color:var(--text-dim);margin-top:2px}
.grid-editor{flex:1;padding:12px;display:flex;flex-direction:column;gap:12px}
.no-rows{color:var(--text-dim);text-align:center;padding:40px;font-size:14px}

/* Row editor */
.row-editor{border:1px solid var(--border);border-radius:8px;overflow:hidden}
.row-controls{display:flex;align-items:center;gap:12px;padding:8px 12px;background:var(--surface2);font-size:12px;flex-wrap:wrap}
.row-label{font-weight:600;color:var(--text-dim)}
.ctrl-sel{background:var(--surface);border:1px solid var(--border);color:var(--text);border-radius:4px;padding:3px 6px;font-size:12px}
.ctrl-num{width:60px;background:var(--surface);border:1px solid var(--border);color:var(--text);border-radius:4px;padding:3px 6px;font-size:12px}
.btn-row-del{margin-left:auto;background:none;border:none;cursor:pointer;color:#f44336;font-size:14px}
.btn-row-up,.btn-row-dn{background:none;border:none;cursor:pointer;color:var(--text-dim);font-size:14px}
.btn-row-up:disabled,.btn-row-dn:disabled{opacity:.3;cursor:not-allowed}
.row-cells{display:grid;gap:2px;padding:2px;background:var(--border)}
.cell-drop{background:var(--surface);display:flex;flex-direction:column;transition:background .15s;min-height:80px;overflow:visible}
.cell-drop.drag-over{background:rgba(79,195,247,0.1);outline:2px dashed var(--accent)}
.cell-empty{display:flex;align-items:center;justify-content:center;height:100%;color:var(--text-dim);font-size:12px;opacity:.5}
.cell-content{padding:8px;display:flex;flex-direction:column;gap:6px;height:100%}
.cell-header{display:flex;align-items:center;justify-content:space-between}
.cell-metric{font-size:11px;font-family:monospace;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:90%}
.cell-del{background:none;border:none;cursor:pointer;color:var(--text-dim);font-size:12px}
.cell-del:hover{color:#f44336}
.cell-type-sel{
  background:var(--surface2);
  border:2px solid var(--accent);
  color:var(--text);
  border-radius:6px;
  padding:6px 28px 6px 8px;
  font-size:12px;
  width:100%;
  font-weight:600;
  cursor:pointer;
  appearance:none;
  -webkit-appearance:none;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='%234fc3f7' d='M6 8L1 3h10z'/%3E%3C/svg%3E");
  background-repeat:no-repeat;
  background-position:right 8px center;
}
.cell-type-sel:focus{outline:none;border-color:#81d4fa;box-shadow:0 0 0 2px rgba(79,195,247,0.2)}
.cell-label-inp{background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:4px;padding:4px 6px;font-size:11px;width:100%;box-sizing:border-box}

/* Dashboard prikaz */
.dash-row{display:grid;gap:12px;margin-bottom:12px}
.dash-cell{min-height:100px}
.widget-card{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px;height:100%;box-sizing:border-box;display:flex;flex-direction:column}
.cell-empty-view{background:transparent}
.w-title{font-size:12px;color:var(--text-dim);margin-bottom:8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-height:16px;line-height:1.3}
.w-bigval{font-size:32px;font-weight:700;color:var(--accent);flex:1;display:flex;align-items:center;justify-content:center}
.w-time{font-size:10px;color:var(--text-dim);margin-top:auto;text-align:right}
.w-chart-h{flex:1;position:relative;min-height:60px}
.w-chart-h canvas{position:absolute;inset:0}
.gauge-svg{width:100%;max-width:140px;margin:0 auto;display:block;flex:1}
.gauge-text{font-size:14px;font-weight:700}
.w-temp{font-size:28px;font-weight:700;text-align:center}
.temp-ok{color:#4caf50}.temp-notice{color:#4fc3f7}.temp-warn{color:#ff9800}.temp-crit{color:#f44336}
.thermo-bar{height:8px;background:var(--surface2);border-radius:4px;overflow:hidden;margin:4px 0}
.thermo-fill{height:100%;border-radius:4px;transition:width .3s}
.w-status{font-size:20px;font-weight:700;text-align:center;flex:1;display:flex;align-items:center;justify-content:center;border-radius:8px}
.status-ok{color:#4caf50;background:rgba(76,175,80,.1)}
.status-warn{color:#ff9800;background:rgba(255,152,0,.1)}
.status-crit{color:#f44336;background:rgba(244,67,54,.1)}
.status-unknown{color:var(--text-dim);background:var(--surface2)}

/* Empty */
.empty-dash{text-align:center;padding:48px;color:var(--text-dim)}
.empty-icon{font-size:48px;margin-bottom:12px}
.empty-text{font-size:18px;margin-bottom:8px}
.empty-sub{font-size:13px;opacity:.7}

/* Syslog */
.card-title{font-size:14px;font-weight:600;margin-bottom:12px}
.syslog-count{background:var(--surface2);padding:2px 8px;border-radius:10px;font-size:12px;margin-left:6px}
.syslog-filters{display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap}
.f-select{background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:5px}
.f-search{background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:5px 10px;flex:1;min-width:120px}
.btn-refresh{background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:5px 10px;cursor:pointer}
.syslog-empty{color:var(--text-dim);padding:20px;text-align:center}
.syslog-table-wrap{overflow-x:auto}
.syslog-table{width:100%;border-collapse:collapse;font-size:12px}
.syslog-table th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--border);color:var(--text-dim);font-weight:600}
.syslog-table td{padding:5px 8px;border-bottom:1px solid var(--border)}
.sev-row-crit{background:rgba(244,67,54,.05)}
.sev-row-warn{background:rgba(255,152,0,.05)}
.sev-badge{padding:1px 6px;border-radius:3px;font-size:10px;font-weight:600}
.sev-0,.sev-1,.sev-2{background:#f44336;color:#fff}
.sev-3,.sev-4{background:#ff9800;color:#fff}
.sev-5{background:#2196f3;color:#fff}
.sev-6,.sev-7{background:var(--surface2);color:var(--text-dim)}
.sev-time{white-space:nowrap;color:var(--text-dim)}
.sev-app{color:var(--text-dim);max-width:100px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sev-msg{max-width:500px}
.energy-period-bar{display:flex;gap:4px;flex-wrap:wrap;margin-bottom:8px}
.ep-btn{padding:3px 8px;border-radius:4px;border:1px solid var(--border);background:var(--surface2);color:var(--text);cursor:pointer;font-size:11px}
.ep-btn:hover{background:var(--accent);color:#000}
.ep-active{background:var(--accent)!important;color:#000!important}
.energy-custom{display:flex;align-items:center;gap:6px;margin-bottom:8px;flex-wrap:wrap}
.dt-inp{background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:4px;padding:3px 6px;font-size:11px}
.energy-results{display:flex;flex-direction:column;gap:4px;flex:1}
.energy-row{display:flex;align-items:center;gap:8px;padding:4px 6px;background:var(--surface2);border-radius:4px;font-size:12px}
.e-name{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text-dim)}
.e-avg{color:var(--text-dim);font-size:11px;white-space:nowrap}
.e-kwh{font-weight:600;color:var(--accent);white-space:nowrap}
.energy-total{display:flex;justify-content:space-between;align-items:center;padding:6px 6px;border-top:1px solid var(--border);margin-top:4px}
.e-total-kwh{font-size:18px;font-weight:700;color:var(--accent)}
.energy-cost{text-align:right;font-size:13px;color:#4caf50;font-weight:600;padding:4px 6px}
.energy-loading{color:var(--text-dim);font-size:12px;text-align:center;padding:20px}
.energy-price-row{margin-top:8px;font-size:11px;color:var(--text-dim)}
.cell-metrics-inp{width:100%;background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:4px;padding:4px 6px;font-size:11px;font-family:monospace;box-sizing:border-box;resize:vertical}
.width-inputs{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
.wi-label{font-size:11px;color:var(--text-dim)}
.wi-inp{width:52px!important}
.wi-sep{color:var(--text-dim);font-size:12px}
.wi-total{font-size:11px;font-weight:600;padding:2px 6px;border-radius:4px}
.wi-ok{color:#4caf50;background:rgba(76,175,80,0.1)}
.wi-err{color:#f44336;background:rgba(244,67,54,0.1)}
.multi-series-box{border:1px solid var(--border);border-radius:6px;padding:6px;background:var(--surface2);margin-top:2px}
.threshold-box{border:1px solid #f0a50040;border-radius:6px;padding:8px;background:#1a1500;margin-top:6px}
.th-title{font-size:10px;color:#f0a500;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:6px}
.th-row{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.th-lbl{font-size:11px;color:var(--text-dim);min-width:100px}
.th-inp{flex:1;background:#12151f;border:1px solid #2a2d3a;color:#ddd;padding:4px 8px;border-radius:4px;font-size:12px}
.btn-save-tpl{background:var(--surface2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:6px 14px;cursor:pointer;font-size:0.85rem;font-weight:600;}
.btn-save-tpl:hover{border-color:var(--accent);color:var(--accent)}
.btn-save-tpl{background:var(--surface2);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:6px 14px;cursor:pointer;font-size:0.85rem;font-weight:600;}
.btn-save-tpl:hover{border-color:var(--accent);color:var(--accent)}
.btn-ai-dash{background:linear-gradient(135deg,#6366f1,#8b5cf6);color:#fff;border:none;border-radius:6px;padding:6px 14px;cursor:pointer;font-size:0.85rem;font-weight:600;}
.btn-ai-dash:hover{opacity:0.9;}
.btn-ai-dash:disabled{opacity:0.5;cursor:not-allowed;}
.btn-revert{background:#374151;color:#9ca3af;border:none;border-radius:6px;padding:6px 10px;cursor:pointer;font-size:0.85rem;}
.btn-revert:hover{background:#4b5563;color:#fff;}
.btn-gen-profile{background:linear-gradient(135deg,#0ea5e9,#6366f1);color:#fff;border:none;border-radius:6px;padding:6px 14px;cursor:pointer;font-size:0.85rem;font-weight:600;}
.btn-gen-profile:hover{opacity:0.9;}
.btn-gen-profile:disabled{opacity:0.5;cursor:not-allowed;}
.vp-preview{background:var(--surface2);border:1px solid var(--border);border-radius:6px;padding:12px;font-size:11px;color:var(--text-dim);max-height:340px;overflow-y:auto;white-space:pre-wrap;word-break:break-all;margin:0;}
.modal-overlay{position:fixed;inset:0;background:#00000088;display:flex;align-items:center;justify-content:center;z-index:999;}
.modal-ai{background:var(--bg-card);border:1px solid var(--border);border-radius:14px;width:700px;max-width:95vw;max-height:85vh;overflow-y:auto;display:flex;flex-direction:column;}
.modal-ai-header{padding:20px 24px 0;}
.modal-ai-header h2{margin:0 0 6px;color:var(--text-primary);}
.modal-ai-hint{color:var(--text-secondary);font-size:0.875rem;margin:0 0 16px;}
.modal-ai-preview{padding:0 24px;display:flex;flex-direction:column;gap:10px;}
.preview-row{display:flex;gap:10px;}
.preview-row-wrap{margin-bottom:8px;border:1px solid var(--border);border-radius:6px;padding:6px;transition:opacity 0.2s}
.preview-row-check{display:flex;align-items:center;gap:6px;margin-bottom:4px}
.row-checkbox{width:16px;height:16px;cursor:pointer;accent-color:#6366f1}
.row-check-label{font-size:11px;color:var(--text-dim);cursor:pointer;user-select:none}
.preview-row.disabled{opacity:0.3;pointer-events:none}
.preview-sel-btns{display:flex;gap:6px;margin-right:auto}
.btn-xs{background:var(--surface2);border:1px solid var(--border);color:var(--text);border-radius:4px;padding:3px 8px;cursor:pointer;font-size:11px}
.btn-xs:hover{border-color:var(--accent)}
.preview-cell{flex:1;}
.preview-widget{background:var(--bg-input,#1e293b);border:1px solid var(--border);border-radius:8px;padding:12px;text-align:center;}
.pw-type{font-size:0.7rem;color:var(--text-muted);text-transform:uppercase;margin-bottom:4px;}
.pw-gauge .pw-type{color:#6366f1;}
.pw-line .pw-type{color:#10b981;}
.fan-widget{display:flex;flex-direction:column;align-items:center;justify-content:center;flex:1;gap:6px}
.fan-icon{font-size:2.2rem;line-height:1;transition:all 0.3s}
.fan-spin{animation:fan-rotate 0.8s linear infinite}
.fan-stop{opacity:0.7}
.fan-rpm{font-size:1.1rem;font-weight:700;letter-spacing:0.5px}
.fan-ok{color:#4caf50}
.fan-err{color:#f44336}
@keyframes fan-rotate{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
.pw-value .pw-type{color:#f59e0b;}
.pw-status .pw-type{color:#3b82f6;}
.pw-title{font-weight:600;color:var(--text-primary);font-size:0.9rem;margin-bottom:4px;}
.pw-metric{font-size:0.75rem;color:var(--text-muted);font-family:monospace;}
.modal-ai-footer{padding:16px 24px;display:flex;justify-content:flex-end;gap:10px;border-top:1px solid var(--border);margin-top:16px;}
.btn-primary{background:#6366f1;color:#fff;border:none;border-radius:6px;padding:8px 18px;cursor:pointer;font-weight:600;}
.btn-primary:hover{background:#4f46e5;}
.btn-secondary{background:transparent;border:1px solid var(--border);color:var(--text-secondary);border-radius:6px;padding:8px 18px;cursor:pointer;}
.btn-th-save{background:#0a2a0a;border:1px solid #2e7d32;color:#4caf50;padding:4px 10px;border-radius:4px;cursor:pointer;font-size:11px;margin-top:4px;margin-right:4px}
.btn-th-del{background:#2a0a0a;border:1px solid #7d2e2e;color:#f44336;padding:4px 10px;border-radius:4px;cursor:pointer;font-size:11px;margin-top:4px}
.btn-bell{background:var(--bg-input);border:1px solid var(--border);padding:6px 10px;border-radius:6px;cursor:pointer;font-size:16px}
.btn-bell-on{border-color:#f0a500;background:#1a1500;box-shadow:0 0 8px #f0a50040}
.chart-wrap{position:relative;width:100%;height:100%}
.chart-th-badge{position:absolute;top:4px;right:4px;font-size:14px;opacity:0.8;
                background:#1a1500;border:1px solid #f0a50060;border-radius:6px;
                padding:2px 6px;cursor:default;z-index:10;}
.chart-th-badge:hover{opacity:1;}
.ms-title{font-size:10px;color:var(--text-dim);text-transform:uppercase;margin-bottom:4px}
.ms-tags{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px;min-height:20px}
.ms-tag{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:2px 6px;font-size:11px;color:var(--text);display:flex;align-items:center;gap:3px}
.ms-tag button{background:none;border:none;color:var(--text-dim);cursor:pointer;font-size:10px;padding:0;line-height:1}
.ms-tag button:hover{color:#f44336}
.ms-add-row{display:flex;gap:4px}
.ms-select{flex:1;background:var(--surface);border:1px solid var(--border);color:var(--text);border-radius:4px;padding:3px 6px;font-size:11px}
.ms-add-btn{background:var(--accent);color:#000;border:none;border-radius:4px;padding:3px 8px;cursor:pointer;font-weight:700;font-size:13px}
</style>
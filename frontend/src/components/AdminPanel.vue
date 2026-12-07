<template>
  <main class="admin-shell">
    <header class="admin-topbar card">
      <div>
        <h1>管理员工作台</h1>
        <p class="admin-sub">私域卡密批量生成 · 官方 Excel 职位表智能映射入库 · 招考公告维护</p>
      </div>
      <div class="admin-top-actions">
        <button type="button" class="btn btn-sm" @click="$emit('back')">返回看板</button>
        <button v-if="loggedIn" type="button" class="btn btn-ghost btn-sm" @click="logout">退出管理</button>
      </div>
    </header>

    <!-- 管理员口令登录 -->
    <section v-if="!loggedIn" class="card admin-login-card">
      <form ref="loginFormRef" class="login-form" @submit.prevent="handleLogin" novalidate>
        <input type="text" name="username" value="kaogong-admin" autocomplete="username" class="visually-hidden" tabindex="-1" aria-hidden="true" readonly />
        <div class="field">
          <label for="admin-token-input">管理员口令</label>
          <span id="admin-hint" class="hint">
            {{ isDev ? '本地开发默认口令见 backend/.env（默认 kaogong-admin-2026）' : '请输入管理员口令（支持浏览器自动记住密码，连续错 5 次锁定 15 分钟）' }}
          </span>
          <input
            id="admin-token-input"
            v-model="tokenInput"
            class="input"
            type="password"
            name="password"
            autocomplete="current-password"
            required
            minlength="4"
            aria-describedby="admin-hint"
            data-error="admin-error"
            autofocus
          />
          <div id="admin-error" class="error-msg">
            <span role="img" aria-label="错误">✕</span> 请输入至少 4 位管理员口令。
          </div>
        </div>
        <p v-if="loginError" class="msg-err" role="alert">{{ loginError }}</p>
        <button type="submit" class="btn btn-primary">验证并进入后台</button>
      </form>
    </section>

    <!-- 管理主区域 -->
    <template v-else>
      <nav class="admin-tabs">
        <template v-if="IS_SERVERLESS">
          <button type="button" class="btn" :class="{ 'btn-primary': tab === 'codes' }" @click="tab = 'codes'">
            1. 私域卡密管理
          </button>
          <button type="button" class="btn" :class="{ 'btn-primary': tab === 'monitor' }" @click="openMonitorTab">
            2. 飞书公告哨兵
          </button>
        </template>
        <template v-else>
          <button type="button" class="btn" :class="{ 'btn-primary': tab === 'excel' }" @click="tab = 'excel'">
            1. Excel/ZIP 职位表导入
          </button>
          <button type="button" class="btn" :class="{ 'btn-primary': tab === 'ann' }" @click="tab = 'ann'">
            2. 维护招考公告
          </button>
          <button type="button" class="btn" :class="{ 'btn-primary': tab === 'scrape' }" @click="openScrapeTab">
            3. 官网公告巡检
          </button>
        </template>
      </nav>
      <p v-if="IS_SERVERLESS" class="serverless-hint">
        当前运行在 Cloudflare 零成本线上模式：可在此管理卡密与飞书定时巡检哨兵；更新省考职位表请在本地后台导入后点「一键同步到公网」。
      </p>
      <div v-else-if="tab === 'excel'" class="card publish-bar">
        <div>
          <strong>本地数据加工模式</strong>
          <p class="admin-sub">导入新省份 Excel/ZIP 或维护招考公告后，点右侧按钮即可直接同步到公网看板（发卡密请前往公网后台）。</p>
        </div>
        <button
          type="button"
          class="btn btn-primary"
          :disabled="publishing"
          @click="publishToCloud"
        >
          {{ publishing ? '正在导出并上传到公网 KV（约 30 秒）...' : '🚀 一键导出并同步到公网' }}
        </button>
      </div>
      <p v-if="!IS_SERVERLESS && tab === 'excel' && publishMsg" class="msg-ok" style="margin-top: 0;">{{ publishMsg }}</p>
      <p v-if="!IS_SERVERLESS && tab === 'excel' && publishErr" class="msg-err" style="margin-top: 0;">{{ publishErr }}</p>

      <!-- Tab 1: 卡密管理 -->
      <section v-if="tab === 'codes'" class="admin-section">
        <div class="card panel-pad">
          <h2>批量生成新激活码</h2>
          <form class="inline-grid" @submit.prevent="generateCodes">
            <div class="field">
              <label>生成数量</label>
              <input v-model.number="batchForm.count" class="input" type="number" min="1" max="100" required />
            </div>
            <div class="field">
              <label>前缀</label>
              <input v-model="batchForm.prefix" class="input" type="text" maxlength="8" />
            </div>
            <div class="field">
              <label>有效天数</label>
              <input v-model.number="batchForm.valid_days" class="input" type="number" min="1" max="1095" />
            </div>
            <div class="field">
              <label>单码最大设备数</label>
              <input v-model.number="batchForm.max_devices" class="input" type="number" min="1" max="20" />
            </div>
            <div class="field">
              <label>备注（如：小红书11月批次）</label>
              <input v-model="batchForm.note" class="input" type="text" placeholder="方便对账" />
            </div>
            <div class="field align-end">
              <button type="submit" class="btn btn-primary" :disabled="generating">
                {{ generating ? '生成中...' : '一键批量生成' }}
              </button>
            </div>
          </form>

          <div v-if="newlyCreated.length" class="created-box">
            <div class="created-head">
              <strong>刚生成的 {{ newlyCreated.length }} 个卡密（点击复制发给私域买家）：</strong>
              <button type="button" class="btn btn-sm btn-primary" @click="copyNewCodes">
                {{ copied ? '已复制 ✓' : '一键复制全部' }}
              </button>
            </div>
            <pre>{{ newlyCreated.join('\n') }}</pre>
          </div>
        </div>

        <div class="card panel-pad">
          <div class="panel-head">
            <h2>已有卡密列表（{{ filteredCodes.length }} / {{ codes.length }}）</h2>
            <div class="ops">
              <button
                type="button"
                class="btn btn-sm"
                :class="{ 'btn-primary': codeFilter === 'all' }"
                @click="codeFilter = 'all'"
              >
                全部 ({{ codeStats.all }})
              </button>
              <button
                type="button"
                class="btn btn-sm"
                :class="{ 'btn-primary': codeFilter === 'unissued' }"
                @click="codeFilter = 'unissued'"
              >
                未发出库存 ({{ codeStats.unissued }})
              </button>
              <button
                type="button"
                class="btn btn-sm"
                :class="{ 'btn-primary': codeFilter === 'issued' }"
                @click="codeFilter = 'issued'"
              >
                已发出 ({{ codeStats.issued }})
              </button>
              <button
                type="button"
                class="btn btn-sm"
                :class="{ 'btn-primary': codeFilter === 'activated' }"
                @click="codeFilter = 'activated'"
              >
                已激活 ({{ codeStats.activated }})
              </button>
              <button type="button" class="btn btn-sm" @click="loadCodes">刷新</button>
            </div>
          </div>
          <p v-if="issueToast" class="msg-ok" style="margin: 0 0 12px;">{{ issueToast }}</p>
          <div class="simple-table-wrap">
            <table class="simple-table">
              <thead>
                <tr>
                  <th>激活码</th>
                  <th>发货状态</th>
                  <th>启用状态</th>
                  <th>已绑设备</th>
                  <th>有效期至</th>
                  <th>备注</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="filteredCodes.length === 0">
                  <td colspan="7" style="text-align: center; color: var(--text-muted); padding: 24px;">
                    当前筛选分类下暂无卡密
                  </td>
                </tr>
                <tr v-for="c in filteredCodes" :key="c.id">
                  <td><code>{{ c.code }}</code></td>
                  <td>
                    <span v-if="c.devices_used > 0" class="badge badge-matched">已激活</span>
                    <span v-else-if="c.is_issued" class="badge badge-review">已发出</span>
                    <span v-else class="badge badge-primary">未发出</span>
                  </td>
                  <td>
                    <span class="badge" :class="c.is_active ? 'badge-matched' : 'badge-unmatched'">
                      {{ c.is_active ? '启用中' : '已停用' }}
                    </span>
                  </td>
                  <td>{{ c.devices_used }} / {{ c.max_devices }}</td>
                  <td>{{ (c.expires_at || '').slice(0, 10) }}</td>
                  <td>{{ c.note || '—' }}</td>
                  <td>
                    <div class="ops">
                      <button
                        v-if="c.is_active"
                        type="button"
                        class="btn btn-sm"
                        :class="{ 'btn-primary': !c.is_issued && c.devices_used === 0 }"
                        @click="copyAndIssue(c)"
                      >
                        {{ c.is_issued ? '再次复制话术' : '复制并发出' }}
                      </button>
                      <button
                        v-if="c.is_issued && c.devices_used === 0"
                        type="button"
                        class="btn btn-ghost btn-sm"
                        @click="markIssued(c, false)"
                      >
                        标为未发
                      </button>
                      <button type="button" class="btn btn-sm" @click="toggleCode(c.id)">
                        {{ c.is_active ? '停用' : '启用' }}
                      </button>
                      <button type="button" class="btn btn-sm" @click="clearDevices(c.id)">解绑设备</button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- Tab 2: 智能 Excel / ZIP 整省导入 -->
      <section v-if="tab === 'excel'" class="admin-section">
        <div class="card panel-pad">
          <div class="panel-head">
            <div>
              <h2>方式 A：整省一键极速清洗入库（推荐，支持 .zip 压缩包 / 多表 .xls / .xlsx）</h2>
              <p class="admin-sub">自动解压 GBK/UTF-8 压缩包、跳过专业目录与咨询电话、合并多专业列并自动核对招录总人数。</p>
            </div>
            <button type="button" class="btn btn-sm" :disabled="bundling" @click="handleExportServerlessBundle">
              {{ bundling ? '正在打包 JSON...' : '一键打包 Serverless JSON' }}
            </button>
          </div>
          <p v-if="bundleMsg" class="msg-ok">{{ bundleMsg }}</p>

          <div class="inline-grid" style="margin-top: 10px;">
            <div class="field">
              <label>归属地区</label>
              <select v-model="zipForm.region_code" class="select">
                <option v-for="r in REGION_OPTIONS" :key="r.code" :value="r.code">{{ r.name }}</option>
              </select>
            </div>
            <div class="field">
              <label>招考年份</label>
              <input v-model.number="zipForm.exam_year" class="input" type="number" />
            </div>
            <div class="field">
              <label>招考类型</label>
              <select v-model="zipForm.exam_type" class="select">
                <option value="省考">省考</option>
                <option value="国考">国考</option>
                <option value="选调">选调</option>
              </select>
            </div>
            <div class="field align-end">
              <label class="checkbox-inline">
                <input v-model="zipForm.replace_existing" type="checkbox" />
                覆盖该地区旧数据
              </label>
            </div>
          </div>

          <label class="dropzone">
            <input type="file" accept=".zip,.xlsx,.xls" class="visually-hidden" @change="handleZipBatchImport" />
            <span class="dropzone-title">{{ zipImporting ? '正在自动解压清洗入库，请稍候...' : '点击选择官方 .zip 压缩包或 .xlsx/.xls 职位表（一键入库）' }}</span>
            <span class="dropzone-hint">已适配国考、江苏 15 表 zip、广东 6-sheet zip、浙江 xlsx、海南 xls 等各省格式</span>
          </label>
          <p v-if="zipMsg" class="msg-ok">{{ zipMsg }}</p>
          <p v-if="zipErr" class="msg-err">{{ zipErr }}</p>
        </div>

        <div class="card panel-pad">
          <h2>方式 B：单表手动映射预览（遇到特殊奇葩表头时使用）</h2>
          <p class="admin-sub">上传单个 .xlsx / .xls 预览前 5 行并手动调整每列映射关系。</p>
          <label class="dropzone">
            <input type="file" accept=".xlsx,.xls" class="visually-hidden" @change="handleFileChange" />
            <span class="dropzone-title">{{ uploading ? '正在解析表格，请稍候...' : '点击选择官方 Excel 职位表（.xlsx / .xls）' }}</span>
            <span class="dropzone-hint">{{ preview ? `当前已载入：${preview.filename}` : '支持国考及各省人事考试网原始表格，自动探测表头行' }}</span>
          </label>
          <p v-if="excelMsg" class="msg-ok">{{ excelMsg }}</p>
          <p v-if="excelErr" class="msg-err">{{ excelErr }}</p>
        </div>

        <div v-if="preview" class="card panel-pad">
          <div class="panel-head">
            <h2>字段映射核对（{{ preview.filename }} · 共 {{ preview.total_data_rows }} 行数据）</h2>
            <span class="badge badge-primary">
              映射方式：{{ preview.mapping_method === 'llm' ? '大模型智能识别' : '本地规则自动匹配' }}
            </span>
          </div>

          <div class="inline-grid">
            <div class="field">
              <label>选择 Sheet</label>
              <select v-model="excelConfig.sheet_name" class="select" @change="reloadSheet">
                <option v-for="s in preview.sheet_names" :key="s" :value="s">{{ s }}</option>
              </select>
            </div>
            <div class="field">
              <label>表头所在行号（从0起）</label>
              <input v-model.number="excelConfig.header_row" class="input" type="number" min="0" @change="reloadSheet" />
            </div>
            <div class="field">
              <label>归属地区</label>
              <select v-model="excelConfig.region_code" class="select">
                <option v-for="r in REGION_OPTIONS" :key="r.code" :value="r.code">{{ r.name }}</option>
              </select>
            </div>
            <div class="field">
              <label>招考年份</label>
              <input v-model.number="excelConfig.exam_year" class="input" type="number" />
            </div>
            <div class="field">
              <label>招考类型</label>
              <select v-model="excelConfig.exam_type" class="select">
                <option value="省考">省考</option>
                <option value="国考">国考</option>
                <option value="选调">选调</option>
              </select>
            </div>
            <div class="field align-end">
              <label class="checkbox-inline">
                <input v-model="excelConfig.replace_existing" type="checkbox" />
                覆盖该地区同年旧数据
              </label>
            </div>
          </div>

          <h3 class="sub-h3">标准字段 ↔ Excel 列名映射</h3>
          <div class="mapping-grid">
            <div v-for="f in preview.standard_fields" :key="f.key" class="field">
              <label>{{ f.label }}</label>
              <select v-model="excelConfig.mapping[f.key]" class="select">
                <option value="">（不导入/留空）</option>
                <option v-for="h in preview.headers.filter(Boolean)" :key="h" :value="h">{{ h }}</option>
              </select>
            </div>
          </div>

          <div class="commit-bar">
            <button type="button" class="btn btn-primary" :disabled="committing" @click="commitExcel">
              {{ committing ? '正在清洗入库...' : `确认入库（${preview.total_data_rows} 行）` }}
            </button>
          </div>
        </div>
      </section>

      <!-- Tab 3: 发布公告 -->
      <section v-if="tab === 'ann'" class="admin-section">
        <div class="card panel-pad">
          <h2>录入最新招考公告</h2>
          <form class="inline-grid" @submit.prevent="submitAnnouncement">
            <div class="field">
              <label>地区</label>
              <select v-model="annForm.region_code" class="select">
                <option v-for="r in REGION_OPTIONS" :key="r.code" :value="r.code">{{ r.name }}</option>
              </select>
            </div>
            <div class="field">
              <label>年份</label>
              <input v-model.number="annForm.exam_year" class="input" type="number" />
            </div>
            <div class="field">
              <label>状态</label>
              <select v-model="annForm.status" class="select">
                <option value="报名中">报名中</option>
                <option value="即将开始">即将开始</option>
                <option value="即将发布">即将发布</option>
                <option value="已截止">已截止</option>
              </select>
            </div>
            <div class="field span-full">
              <label>公告标题</label>
              <input v-model="annForm.title" class="input" type="text" required placeholder="如：2027年浙江省各级机关单位考试录用公务员公告" />
            </div>
            <div class="field span-wide">
              <label>官网原文链接</label>
              <input v-model="annForm.source_url" class="input" type="url" placeholder="https://..." />
            </div>
            <div class="field">
              <label>报名开始</label>
              <input v-model="annForm.apply_start" class="input" type="text" placeholder="2026-11-06" />
            </div>
            <div class="field">
              <label>报名截止</label>
              <input v-model="annForm.apply_end" class="input" type="text" placeholder="2026-11-11" />
            </div>
            <div class="field">
              <label>笔试日期</label>
              <input v-model="annForm.exam_date" class="input" type="text" placeholder="2026-12-08" />
            </div>
            <div class="field">
              <label>计划招录总人数</label>
              <input v-model.number="annForm.total_recruit" class="input" type="number" min="0" />
            </div>
            <div class="field align-end">
              <button type="submit" class="btn btn-primary">发布到公告看板</button>
            </div>
          </form>
          <p v-if="annMsg" class="msg-ok">{{ annMsg }}</p>
        </div>
      </section>

      <!-- Tab 4: 官网公告自动巡检 -->
      <section v-if="tab === 'scrape'" class="admin-section">
        <div class="card panel-pad">
          <div class="panel-head">
            <div>
              <h2>9 省市官网公告低频巡检（含海南双源）</h2>
              <p class="admin-sub">后台已启用定时任务：{{ scrapeSchedule }}。抓取到的新公告自动去重写入「招考公告」看板。</p>
            </div>
            <button type="button" class="btn btn-primary" :disabled="scraping" @click="runScrapeAll()">
              {{ scraping ? '正在巡检各省官网...' : '一键巡检全部官网' }}
            </button>
          </div>
          <p v-if="scrapeMsg" class="msg-ok">{{ scrapeMsg }}</p>

          <div class="simple-table-wrap" style="margin-top: 12px;">
            <table class="simple-table">
              <thead>
                <tr>
                  <th>地区</th>
                  <th>官方来源</th>
                  <th>状态</th>
                  <th>最近巡检结果</th>
                  <th>上次巡检时间</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in scrapeSources" :key="s.source_url">
                  <td><strong>{{ s.region_name }}</strong></td>
                  <td>
                    <a :href="s.source_url" target="_blank" rel="noopener noreferrer">{{ s.source_name }} ↗</a>
                  </td>
                  <td>
                    <span v-if="s.last_status === 'ok'" class="badge badge-matched">自动抓取正常</span>
                    <span v-else-if="s.last_status === 'manual'" class="badge badge-review">需人工核对</span>
                    <span v-else-if="s.last_status === 'error'" class="badge badge-unmatched">抓取异常</span>
                    <span v-else class="badge badge-neutral">待首次巡检</span>
                  </td>
                  <td>{{ s.last_message }}</td>
                  <td>{{ s.last_run_at || '—' }}</td>
                  <td>
                    <div class="ops">
                      <button
                        v-if="s.mode === 'html'"
                        type="button"
                        class="btn btn-sm"
                        :disabled="scraping"
                        @click="runScrapeAll(s.region_code)"
                      >
                        单独抓取
                      </button>
                      <a v-else :href="s.source_url" target="_blank" rel="noopener noreferrer" class="btn btn-sm">
                        打开官网
                      </a>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- Serverless Tab 2: 云端飞书公告哨兵 -->
      <section v-if="IS_SERVERLESS && tab === 'monitor'" class="admin-section">
        <div class="card panel-pad">
          <div class="panel-head">
            <div>
              <h2>云端官网公告定时哨兵（飞书推送）</h2>
              <p class="admin-sub">
                巡检计划：{{ monitorStatus?.schedule || '每年 10月~次年3月 每天 05:00（北京时间）' }}
                · 飞书通道：
                <span :class="monitorStatus?.channels?.feishu ? 'badge badge-matched' : 'badge badge-unmatched'">
                  {{ monitorStatus?.channels?.feishu ? '已配置' : '未配置' }}
                </span>
              </p>
            </div>
            <div class="ops">
              <button type="button" class="btn btn-sm" :disabled="monitorRunning" @click="runCloudMonitor(false)">
                {{ monitorRunning ? '巡检中...' : '立即巡检' }}
              </button>
              <button type="button" class="btn btn-primary btn-sm" :disabled="monitorRunning" @click="runCloudMonitor(true)">
                发送飞书测试卡片
              </button>
            </div>
          </div>

          <p v-if="monitorMsg" class="msg-ok">{{ monitorMsg }}</p>
          <p v-if="monitorErr" class="msg-err">{{ monitorErr }}</p>

          <div v-if="monitorStatus?.last_run" class="simple-table-wrap" style="margin-top: 14px;">
            <p class="admin-sub" style="margin-bottom: 10px;">
              最近巡检时间（北京时间）：<strong>{{ monitorStatus.last_run.ran_at }}</strong>
              · 成功接入 {{ monitorStatus.last_run.sources_ok }} / {{ monitorStatus.last_run.sources_total }} 个官网
              · 本次新发现 {{ monitorStatus.last_run.new_count }} 条
            </p>
            <table class="simple-table">
              <thead>
                <tr>
                  <th>省份</th>
                  <th>官方来源</th>
                  <th>状态</th>
                  <th>说明</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in monitorStatus.last_run.sites || []" :key="s.source">
                  <td><strong>{{ s.region }}</strong></td>
                  <td>{{ s.source }}</td>
                  <td>
                    <span v-if="s.ok" class="badge badge-matched">抓取正常</span>
                    <span v-else class="badge badge-review">访问受限/超时</span>
                  </td>
                  <td>
                    {{ s.ok ? `识别到 ${s.found} 条公告，新增 ${s.added} 条` : s.error }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-else class="admin-sub" style="margin-top: 12px;">暂无巡检记录，点击右上角「立即巡检」可马上查看。</p>
        </div>
      </section>
    </template>
  </main>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { apiFetch, getAdminToken, IS_SERVERLESS, setAdminToken } from '../api/client'
import { useFormAriaSync } from '../composables/useFormAria'

defineEmits(['back'])

const REGION_OPTIONS = [
  { code: 'guokao', name: '国家公务员' },
  { code: 'zhejiang', name: '浙江省' },
  { code: 'guangdong', name: '广东省' },
  { code: 'jiangsu', name: '江苏省' },
  { code: 'shanghai', name: '上海市' },
  { code: 'shandong', name: '山东省' },
  { code: 'sichuan', name: '四川省' },
  { code: 'henan', name: '河南省' },
  { code: 'hainan', name: '海南省' },
]

const loginFormRef = ref(null)
const isDev = import.meta.env.DEV
useFormAriaSync(loginFormRef)

const loggedIn = ref(false)
const tokenInput = ref('')
const loginError = ref('')
const tab = ref(IS_SERVERLESS ? 'codes' : 'excel')
const publishing = ref(false)
const publishMsg = ref('')
const publishErr = ref('')

const codes = ref([])
const codeFilter = ref('all')
const issueToast = ref('')
const generating = ref(false)

const codeStats = computed(() => {
  const all = codes.value.length
  const unissued = codes.value.filter((c) => !c.is_issued && (c.devices_used || 0) === 0).length
  const issued = codes.value.filter((c) => c.is_issued || (c.devices_used || 0) > 0).length
  const activated = codes.value.filter((c) => (c.devices_used || 0) > 0).length
  return { all, unissued, issued, activated }
})

const filteredCodes = computed(() => {
  if (codeFilter.value === 'unissued') {
    return codes.value.filter((c) => !c.is_issued && (c.devices_used || 0) === 0)
  }
  if (codeFilter.value === 'issued') {
    return codes.value.filter((c) => c.is_issued || (c.devices_used || 0) > 0)
  }
  if (codeFilter.value === 'activated') {
    return codes.value.filter((c) => (c.devices_used || 0) > 0)
  }
  return codes.value
})

const markIssued = async (c, issued) => {
  await apiFetch(`/api/admin/codes/${encodeURIComponent(c.id)}/issue`, {
    method: 'PATCH',
    admin: true,
    body: { issued },
  })
  await loadCodes()
}

const copyAndIssue = async (c) => {
  const origin = window.location.origin
  const msg = [
    '感谢支持！您的专属选岗激活码已生成：',
    `访问网址：${origin}/`,
    `专属激活码：${c.code}`,
    '（建议复制到手机自带浏览器或电脑浏览器打开，一次验证长期免登，单码支持绑定 2 台设备，换设备解绑随时联系客服~）',
  ].join('\n')

  try {
    await navigator.clipboard.writeText(msg)
  } catch {
    // 忽略无剪贴板权限时的报错
  }

  if (!c.is_issued) {
    await markIssued(c, true)
  }
  issueToast.value = `已复制「${c.code}」发货话术并标记为「已发出」，直接切回千帆粘贴即可！`
  setTimeout(() => {
    issueToast.value = ''
  }, 4500)
}
const newlyCreated = ref([])
const copied = ref(false)
const batchForm = reactive({
  count: 5,
  prefix: 'KG',
  valid_days: 180,
  max_devices: 2,
  note: '',
})

const uploading = ref(false)
const committing = ref(false)
const bundling = ref(false)
const bundleMsg = ref('')
const zipImporting = ref(false)
const zipMsg = ref('')
const zipErr = ref('')
const zipForm = reactive({
  region_code: 'guokao',
  exam_year: 2027,
  exam_type: '国考',
  replace_existing: true,
})
const preview = ref(null)
const excelMsg = ref('')
const excelErr = ref('')
const excelConfig = reactive({
  sheet_name: '',
  header_row: 0,
  region_code: 'zhejiang',
  exam_year: 2027,
  exam_type: '省考',
  replace_existing: false,
  mapping: {},
})

const annMsg = ref('')
const scrapeSources = ref([])
const scrapeSchedule = ref('每日 09:30 / 17:30 自动低频巡检')
const scraping = ref(false)
const monitorStatus = ref(null)
const monitorRunning = ref(false)
const monitorMsg = ref('')
const monitorErr = ref('')
const scrapeMsg = ref('')

const loadScrapeStatus = async () => {
  const res = await apiFetch('/api/admin/scrapers/status', { admin: true })
  scrapeSources.value = res.sources || []
  if (res.schedule) scrapeSchedule.value = res.schedule
}

const openScrapeTab = async () => {
  tab.value = 'scrape'
  await loadScrapeStatus()
}

const runScrapeAll = async (regionCode = '') => {
  scraping.value = true
  scrapeMsg.value = ''
  try {
    const q = regionCode ? `?region_code=${encodeURIComponent(regionCode)}` : ''
    const res = await apiFetch(`/api/admin/scrapers/run${q}`, { method: 'POST', admin: true })
    scrapeSources.value = res.sources || []
    scrapeMsg.value = `巡检完成！本次共新增入库 ${res.total_inserted || 0} 条真实官网公告。`
  } finally {
    scraping.value = false
  }
}
const annForm = reactive({
  region_code: 'zhejiang',
  exam_year: 2027,
  exam_type: '省考',
  title: '',
  source_url: '',
  apply_start: '',
  apply_end: '',
  exam_date: '',
  total_recruit: 0,
  status: '报名中',
})

const loadCodes = async () => {
  const res = await apiFetch('/api/admin/codes', { admin: true })
  codes.value = res.items || []
}

const handleLogin = async () => {
  loginError.value = ''
  if (!loginFormRef.value?.reportValidity()) return
  setAdminToken(tokenInput.value.trim())
  try {
    await apiFetch('/api/admin/login', { method: 'POST', admin: true })
    loggedIn.value = true
    await loadCodes()
  } catch (err) {
    setAdminToken('')
    loginError.value = err.message || '口令验证失败'
  }
}

const logout = () => {
  setAdminToken('')
  loggedIn.value = false
  tokenInput.value = ''
}

const generateCodes = async () => {
  generating.value = true
  copied.value = false
  try {
    const res = await apiFetch('/api/admin/codes/batch', {
      method: 'POST',
      admin: true,
      body: { ...batchForm },
    })
    newlyCreated.value = res.created || []
    await loadCodes()
  } finally {
    generating.value = false
  }
}

const copyNewCodes = async () => {
  await navigator.clipboard.writeText(newlyCreated.value.join('\n'))
  copied.value = true
}

const toggleCode = async (id) => {
  await apiFetch(`/api/admin/codes/${id}/toggle`, { method: 'PATCH', admin: true })
  await loadCodes()
}

const clearDevices = async (id) => {
  await apiFetch(`/api/admin/codes/${id}/devices`, { method: 'DELETE', admin: true })
  await loadCodes()
}

const handleFileChange = async (e) => {
  const file = e.target.files?.[0]
  if (!file) return
  uploading.value = true
  excelMsg.value = ''
  excelErr.value = ''
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await apiFetch('/api/admin/excel/preview', {
      method: 'POST',
      admin: true,
      body: fd,
    })
    preview.value = res
    excelConfig.sheet_name = res.active_sheet
    excelConfig.header_row = res.header_row
    excelConfig.mapping = { ...(res.suggested_mapping || {}) }
  } catch (err) {
    excelErr.value = err.message
  } finally {
    uploading.value = false
  }
}

const reloadSheet = async () => {
  if (!preview.value) return
  const q = new URLSearchParams({
    upload_id: preview.value.upload_id,
    sheet_name: excelConfig.sheet_name,
    header_row: String(excelConfig.header_row),
  })
  const res = await apiFetch(`/api/admin/excel/sheet?${q}`, { admin: true })
  preview.value = { ...preview.value, ...res }
  excelConfig.mapping = { ...(res.suggested_mapping || {}) }
}

const commitExcel = async () => {
  if (!preview.value) return
  committing.value = true
  excelMsg.value = ''
  excelErr.value = ''
  try {
    const res = await apiFetch('/api/admin/excel/commit', {
      method: 'POST',
      admin: true,
      body: {
        upload_id: preview.value.upload_id,
        ...excelConfig,
      },
    })
    excelMsg.value = `成功导入 ${res.imported_count} 条「${res.region_name}」岗位数据！批次号：${res.batch_id}`
  } catch (err) {
    excelErr.value = err.message
  } finally {
    committing.value = false
  }
}

const handleExportServerlessBundle = async () => {
  bundling.value = true
  bundleMsg.value = ''
  try {
    const res = await apiFetch('/api/admin/serverless/export', { method: 'POST', admin: true })
    bundleMsg.value = `已导出 ${res.region_files} 个省份分片（共 ${res.total_positions} 条岗位、${res.total_announcements} 条公告）到 cloudflare/data/，执行 npm run upload:data 即可全网更新！`
  } catch (err) {
    bundleMsg.value = `打包失败：${err.message}`
  } finally {
    bundling.value = false
  }
}

const handleZipBatchImport = async (e) => {
  const file = e.target.files?.[0]
  if (!file) return
  zipImporting.value = true
  zipMsg.value = ''
  zipErr.value = ''
  try {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('region_code', zipForm.region_code)
    fd.append('exam_year', String(zipForm.exam_year))
    fd.append('exam_type', zipForm.exam_type)
    fd.append('replace_existing', String(zipForm.replace_existing))
    const res = await apiFetch('/api/admin/batch-import', { method: 'POST', admin: true, body: fd })
    zipMsg.value = `入库成功！「${res.region_name}」共扫描 ${res.files_scanned} 个表，导入 ${res.imported} 个职位（招录合计 ${res.total_recruit} 人，重复键 ${res.duplicate_keys}）。`
  } catch (err) {
    zipErr.value = err.message
  } finally {
    zipImporting.value = false
    e.target.value = ''
  }
}

const submitAnnouncement = async () => {
  annMsg.value = ''
  await apiFetch('/api/admin/announcements', {
    method: 'POST',
    admin: true,
    body: { ...annForm },
  })
  annMsg.value = '招考公告已发布到看板！'
  annForm.title = ''
}

const loadMonitorStatus = async () => {
  try {
    monitorStatus.value = await apiFetch('/api/admin/monitor/status', { admin: true })
  } catch (err) {
    monitorErr.value = err.message || '获取哨兵状态失败'
  }
}

const openMonitorTab = async () => {
  tab.value = 'monitor'
  monitorMsg.value = ''
  monitorErr.value = ''
  await loadMonitorStatus()
}

const runCloudMonitor = async (testPush = false) => {
  monitorRunning.value = true
  monitorMsg.value = ''
  monitorErr.value = ''
  try {
    const res = await apiFetch('/api/admin/monitor/run', {
      method: 'POST',
      admin: true,
      body: { test_push: testPush },
    })
    await loadMonitorStatus()
    const pushed = res.notify?.sent?.length ? `（已推送至：${res.notify.sent.join(', ')}）` : ''
    monitorMsg.value = testPush
      ? `测试卡片已发送！本次成功巡检 ${res.sources_ok}/${res.sources_total} 个官网${pushed}`
      : `巡检完成：成功 ${res.sources_ok}/${res.sources_total} 个官网，新发现 ${res.new_count} 条公告${pushed}`
  } catch (err) {
    monitorErr.value = err.message || '巡检执行失败'
  } finally {
    monitorRunning.value = false
  }
}

const publishToCloud = async () => {
  publishing.value = true
  publishMsg.value = ''
  publishErr.value = ''
  try {
    const res = await apiFetch('/api/admin/serverless/publish', {
      method: 'POST',
      admin: true,
    })
    publishMsg.value = res.message || '已成功同步到公网 Cloudflare KV，买家刷新页面即可生效！'
  } catch (err) {
    publishErr.value = err.message || '同步到公网失败，请检查网络或 Wrangler 登录状态'
  } finally {
    publishing.value = false
  }
}

onMounted(async () => {
  if (getAdminToken()) {
    try {
      await apiFetch('/api/admin/login', { method: 'POST', admin: true })
      loggedIn.value = true
      if (IS_SERVERLESS) {
        await loadCodes()
      }
    } catch {
      setAdminToken('')
    }
  }
})
</script>

<style scoped>
.admin-shell {
  min-height: 100dvh;
  max-width: 1120px;
  margin: 0 auto;
  padding: 20px 16px 40px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.admin-topbar {
  padding: 16px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.admin-topbar h1 { margin: 0; font-size: 1.2rem; }
.admin-sub { margin: 4px 0 0; font-size: 0.84rem; color: var(--text-muted); }
.admin-top-actions { display: flex; gap: 8px; }

.admin-login-card {
  max-width: 440px;
  margin: 24px auto;
  padding: 24px;
}

.login-form { display: flex; flex-direction: column; gap: 14px; }

.admin-tabs { display: flex; gap: 8px; flex-wrap: wrap; }
.admin-section { display: flex; flex-direction: column; gap: 16px; }
.panel-pad { padding: 18px 20px; }
.panel-pad h2 { margin: 0 0 12px; font-size: 1.02rem; }
.panel-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }

.inline-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(175px, 1fr));
  gap: 12px;
}

.mapping-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 10px;
}

.align-end { justify-content: flex-end; }
.sub-h3 { margin: 18px 0 10px; font-size: 0.92rem; }

.created-box {
  margin-top: 14px;
  padding: 12px 14px;
  background: var(--success-bg);
  border-radius: var(--radius-sm);
}

.created-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
.created-box pre { margin: 8px 0 0; font-family: ui-monospace, monospace; font-size: 0.9rem; }

.simple-table-wrap { overflow-x: auto; }
.simple-table { width: 100%; border-collapse: collapse; font-size: 0.86rem; min-width: 640px; }
.simple-table th, .simple-table td { padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: middle; }
.simple-table thead th { background: var(--surface-muted); color: var(--text-secondary); white-space: nowrap; }
.ops { display: inline-flex; gap: 6px; align-items: center; }

.dropzone {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 26px 16px;
  border: 2px dashed var(--border-strong);
  border-radius: var(--radius);
  background: var(--surface-muted);
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.dropzone:hover {
  border-color: var(--primary);
  background: var(--primary-soft);
}

.dropzone-title {
  font-weight: 600;
  color: var(--primary);
  font-size: 0.94rem;
}

.dropzone-hint {
  font-size: 0.8rem;
  color: var(--text-muted);
}

.span-full { grid-column: 1 / -1; }
.span-wide { grid-column: span 2; }
@media (max-width: 640px) {
  .span-wide { grid-column: 1 / -1; }
}
.commit-bar { margin-top: 18px; display: flex; justify-content: flex-end; }

.msg-ok { margin: 10px 0 0; padding: 10px 12px; border-radius: var(--radius-sm); background: var(--success-bg); color: var(--success); font-size: 0.86rem; }
.msg-err { margin: 10px 0 0; padding: 10px 12px; border-radius: var(--radius-sm); background: var(--danger-bg); color: var(--danger); font-size: 0.86rem; }
.serverless-hint { margin: 0; padding: 10px 14px; border-radius: var(--radius-sm); background: var(--primary-soft); color: var(--primary); font-size: 0.84rem; }
.publish-bar {
  padding: 14px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
</style>

<template>
  <section class="page auth-page">
    <header class="page-head">
      <div>
        <h2>数字化素材科研授权工作台</h2>
        <p class="page-desc">
          馆内数字化母版与低清衍生件分开授权：科研授权单标明具体素材范围，母版仅限馆内科研；
          低清衍生件凭独立授权书按列明用途/内容/刊物使用，撤回仅覆盖所选素材，旧稿保留原授权。
        </p>
      </div>
      <button class="btn" type="button" @click="loadAll">刷新台账</button>
    </header>

    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>

    <nav class="tab-bar" aria-label="授权工作台页签">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        class="tab-item"
        :class="{ active: activeTab === tab.key }"
        @click="activeTab = tab.key"
      >
        {{ tab.label }}
      </button>
    </nav>

    <!-- 总览 -->
    <div v-if="activeTab === 'overview'" class="tab-panel">
      <div class="stat-row">
        <article class="stat-card">
          <span class="stat-label">科研授权单（生效中）</span>
          <strong class="stat-value">{{ overview['科研授权单']?.['生效中'] ?? 0 }}/{{ overview['科研授权单']?.['总数'] ?? 0 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">衍生授权书（有效/失效）</span>
          <strong class="stat-value">{{ overview['衍生授权书']?.['有效'] ?? 0 }}/{{ overview['衍生授权书']?.['失效'] ?? 0 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">母版撤回记录</span>
          <strong class="stat-value">{{ overview['母版撤回'] ?? 0 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">取件凭据（签发/停用）</span>
          <strong class="stat-value">{{ overview['取件凭据']?.['已签发'] ?? 0 }}/{{ overview['取件凭据']?.['已停用'] ?? 0 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">停用回执</span>
          <strong class="stat-value">{{ overview['回执'] ?? 0 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">同时提交批次</span>
          <strong class="stat-value">{{ overview['批次'] ?? 0 }}</strong>
        </article>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr><th>稿件三态</th><th>数量</th><th>含义</th></tr>
          </thead>
          <tbody>
            <tr>
              <td><span class="badge badge-publish">可发表</span></td>
              <td>{{ overview['稿件']?.['可发表'] ?? 0 }}</td>
              <td>授权与确认齐备，可正式用图（确认发表后固化独立授权依据）</td>
            </tr>
            <tr>
              <td><span class="badge badge-wait">等待</span></td>
              <td>{{ overview['稿件']?.['等待'] ?? 0 }}</td>
              <td>清样/确认材料在途，暂挂，材料到达后复核</td>
            </tr>
            <tr>
              <td><span class="badge badge-block">本次不能用图</span></td>
              <td>{{ overview['稿件']?.['本次不能用图'] ?? 0 }}</td>
              <td>无有效授权、越界、撤回覆盖、首发位落选或重复申请</td>
            </tr>
            <tr>
              <td>已发表（旧稿保留原授权）</td>
              <td>{{ overview['稿件']?.['已发表'] ?? 0 }}</td>
              <td>已固化当时独立授权依据，撤回不溯及既往</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 科研授权单 -->
    <div v-if="activeTab === 'forms'" class="tab-panel">
      <div class="panel-head">
        <h3>科研授权单（标明具体素材范围）</h3>
        <button class="btn primary" type="button" @click="openCreate('form')">登记科研授权单</button>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>授权单号</th><th>数字化项目</th><th>关联藏品</th><th>素材范围</th>
              <th>许可刊物</th><th>签发日期</th><th>状态</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in tables.forms" :key="String(row.id)">
              <td>{{ row['授权单号'] }}</td>
              <td>{{ row['数字化项目'] }}</td>
              <td>{{ row['关联藏品'] }}</td>
              <td>{{ (row['素材范围'] as string[])?.join('、') }}</td>
              <td>{{ (row['许可刊物'] as string[])?.join('、') }}</td>
              <td>{{ row['签发日期'] }}</td>
              <td><span class="badge badge-info">{{ row['状态'] }}</span></td>
              <td class="row-actions">
                <button v-if="row['状态'] === '草拟'" class="link" type="button" @click="activateForm(Number(row.id))">签发生效</button>
                <button v-if="row['状态'] !== '已关闭'" class="link" type="button" @click="closeForm(Number(row.id))">关闭</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 衍生授权书 -->
    <div v-if="activeTab === 'licenses'" class="tab-panel">
      <div class="panel-head">
        <h3>低清衍生件授权书（仅限授权书列明的用途与内容，母版不向外开放）</h3>
        <button class="btn primary" type="button" @click="openCreate('license')">签发衍生授权书</button>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>授权书编号</th><th>授权单号</th><th>素材编号</th><th>素材层级</th>
              <th>授权用途</th><th>授权内容</th><th>许可刊物</th><th>状态</th><th>失效原因</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in tables.licenses" :key="String(row.id)">
              <td>{{ row['授权书编号'] }}</td>
              <td>{{ row['授权单号'] }}</td>
              <td>{{ row['素材编号'] }}</td>
              <td>{{ row['素材层级'] }}</td>
              <td>{{ (row['授权用途'] as string[])?.join('、') }}</td>
              <td>{{ (row['授权内容'] as string[])?.join('、') }}</td>
              <td>{{ (row['许可刊物'] as string[])?.join('、') }}</td>
              <td>
                <span class="badge" :class="row['状态'] === '有效' ? 'badge-publish' : 'badge-block'">{{ row['状态'] }}</span>
              </td>
              <td>{{ row['失效原因'] || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 母版撤回 -->
    <div v-if="activeTab === 'withdrawals'" class="tab-panel">
      <div class="panel-head">
        <h3>母版撤回（仅覆盖范围内衍生素材授权失效，范围外低清授权继续有效）</h3>
        <button class="btn primary" type="button" @click="openCreate('withdrawal')">登记撤回</button>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr><th>撤回单号</th><th>数字化项目</th><th>覆盖素材</th><th>撤回日期</th><th>同步失效授权书</th><th>说明</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in tables.withdrawals" :key="String(row.id)">
              <td>{{ row['撤回单号'] }}</td>
              <td>{{ row['数字化项目'] }}</td>
              <td>{{ (row['覆盖素材'] as string[])?.join('、') }}</td>
              <td>{{ row['撤回日期'] }}</td>
              <td>{{ (row['失效授权书'] as string[])?.join('、') || '无' }}</td>
              <td>{{ row['说明'] }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 取件凭据 -->
    <div v-if="activeTab === 'credentials'" class="tab-panel">
      <div class="panel-head">
        <h3>低清取件凭据（不可续办时停用并出明确回执，凭据始终可供查回）</h3>
        <button class="btn primary" type="button" @click="openCreate('credential')">签发取件凭据</button>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>凭据编号</th><th>授权书编号</th><th>素材编号</th><th>持有刊物</th>
              <th>持有编辑</th><th>签发日期</th><th>状态</th><th>回执编号</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in tables.credentials" :key="String(row.id)">
              <td>{{ row['凭据编号'] }}</td>
              <td>{{ row['授权书编号'] }}</td>
              <td>{{ row['素材编号'] }}</td>
              <td>{{ row['持有刊物'] }}</td>
              <td>{{ row['持有编辑'] }}</td>
              <td>{{ row['签发日期'] }}</td>
              <td>
                <span class="badge" :class="row['状态'] === '已签发' ? 'badge-publish' : 'badge-block'">{{ row['状态'] }}</span>
              </td>
              <td>{{ row['回执编号'] || '—' }}</td>
              <td class="row-actions">
                <button v-if="row['状态'] === '已签发'" class="link" type="button" @click="suspendCredential(Number(row.id))">停用并出回执</button>
                <button class="link" type="button" @click="traceCredential(Number(row.id))">查回</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="traceResult" class="detail-box">
        <h4>凭据查回结果</h4>
        <pre>{{ JSON.stringify(traceResult, null, 2) }}</pre>
      </div>
    </div>

    <!-- 稿件核对 -->
    <div v-if="activeTab === 'manuscripts'" class="tab-panel">
      <div class="panel-head">
        <h3>稿件用图核对（可发表 / 等待 / 本次不能用图 三态可分辨）</h3>
        <button class="btn primary" type="button" @click="openCreate('manuscript')">登记稿件</button>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>稿件编号</th><th>刊物</th><th>期号</th><th>素材编号</th><th>凭据编号</th>
              <th>确认齐备</th><th>处理结果</th><th>状态</th><th>原因说明</th><th>批次号</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in tables.manuscripts" :key="String(row.id)">
              <td>{{ row['稿件编号'] }}</td>
              <td>{{ row['刊物'] }}</td>
              <td>{{ row['期号'] }}</td>
              <td>{{ row['素材编号'] }}</td>
              <td>{{ row['凭据编号'] || '—' }}</td>
              <td>{{ row['确认材料齐备'] ? '是' : '否（在途）' }}</td>
              <td><span class="badge" :class="resultClass(String(row['处理结果']))">{{ row['处理结果'] }}</span></td>
              <td>{{ row['状态'] }}</td>
              <td class="reason-cell">{{ row['原因说明'] }}</td>
              <td>{{ row['批次号'] || '—' }}</td>
              <td class="row-actions">
                <button v-if="row['状态'] !== '已发表' && row['状态'] !== '已驳回'" class="link" type="button" @click="confirmManuscript(Number(row.id))">
                  清样/确认到达
                </button>
                <button class="link" type="button" @click="viewBasis(Number(row.id))">查授权依据</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="basisResult" class="detail-box">
        <h4>稿件独立授权依据（已发表稿件固化当时快照，旧稿保留原授权）</h4>
        <pre>{{ JSON.stringify(basisResult, null, 2) }}</pre>
      </div>
    </div>

    <!-- 同时提交与仲裁 -->
    <div v-if="activeTab === 'batches'" class="tab-panel">
      <div class="panel-head">
        <h3>主刊回传清样与副刊确认同时提交（同素材唯一首发位仲裁）</h3>
      </div>
      <div class="batch-form">
        <label class="create-field">
          <span>批次号</span>
          <input v-model="batchNo" placeholder="例如 PC-2026-1201" />
        </label>
        <p class="form-hint">{{ arbitrationRule }}</p>
        <div v-for="(item, index) in batchItems" :key="index" class="batch-item">
          <input v-model="item['稿件编号']" placeholder="稿件编号" />
          <select v-model="item['刊物']">
            <option>主刊</option>
            <option>副刊</option>
          </select>
          <input v-model="item['期号']" placeholder="期号" />
          <input v-model="item['素材编号']" placeholder="素材编号" />
          <input v-model="item['申请用途']" placeholder="申请用途" />
          <input v-model="item['申请内容']" placeholder="申请内容" />
          <input v-model="item['凭据编号']" placeholder="取件凭据编号（可空）" />
          <label class="inline-check">
            <input v-model="item['确认材料齐备']" type="checkbox" /> 确认齐备
          </label>
          <button class="btn ghost" type="button" @click="batchItems.splice(index, 1)">删除</button>
        </div>
        <div class="page-actions">
          <button class="btn" type="button" @click="addBatchItem">增加一条稿件</button>
          <button class="btn primary" type="button" :disabled="submitting" @click="submitBatchForm">
            {{ submitting ? '提交中…' : '同时提交并仲裁' }}
          </button>
        </div>
      </div>

      <div class="table-scroll" style="margin-top: 16px;">
        <table class="data-table">
          <thead>
            <tr><th>批次号</th><th>提交日期</th><th>稿件</th><th>仲裁记录</th><th>重复合并</th><th>处理明细</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in tables.batches" :key="String(row.id)">
              <td>{{ row['批次号'] }}</td>
              <td>{{ row['提交日期'] }}</td>
              <td>{{ (row['稿件编号'] as string[])?.join('、') }}</td>
              <td class="reason-cell">
                <div v-for="(arb, i) in (row['仲裁记录'] as Record<string, unknown>[])" :key="i">
                  素材 {{ arb['素材编号'] }}：{{ arb['胜出刊物'] }}《{{ arb['胜出稿件'] }}》胜出
                </div>
                <span v-if="!(row['仲裁记录'] as unknown[]).length">—</span>
              </td>
              <td class="reason-cell">
                <div v-for="(dup, i) in (row['重复合并'] as Record<string, unknown>[])" :key="i">
                  {{ dup['稿件编号'] }} 并入 {{ dup['并入稿件'] }}
                </div>
                <span v-if="!(row['重复合并'] as unknown[]).length">—</span>
              </td>
              <td class="reason-cell">
                <div v-for="(d, i) in (row['处理明细'] as Record<string, unknown>[])" :key="i">
                  {{ d['稿件编号'] }}（{{ d['刊物'] }}）：
                  <span class="badge" :class="resultClass(String(d['处理结果']))">{{ d['处理结果'] }}</span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 查证 -->
    <div v-if="activeTab === 'trace'" class="tab-panel">
      <div class="trace-grid">
        <div class="trace-card">
          <h3>刊物某期实际决定</h3>
          <div class="trace-form">
            <select v-model="traceJournal">
              <option>主刊</option>
              <option>副刊</option>
            </select>
            <input v-model="traceIssue" placeholder="期号（可空查全部）" />
            <button class="btn primary" type="button" @click="queryJournalDecisions">查询</button>
          </div>
          <pre v-if="journalResult">{{ JSON.stringify(journalResult, null, 2) }}</pre>
        </div>
        <div class="trace-card">
          <h3>素材授权与撤回状态</h3>
          <div class="trace-form">
            <input v-model="traceMaterial" placeholder="素材编号，如 MAT-003-A" />
            <button class="btn primary" type="button" @click="queryMaterial">查询</button>
          </div>
          <pre v-if="materialResult">{{ JSON.stringify(materialResult, null, 2) }}</pre>
        </div>
      </div>
    </div>

    <!-- 通用登记弹窗 -->
    <div v-if="createOpen" class="modal-backdrop" @click.self="createOpen = false">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>{{ createTitle }}</h3>
        <label v-for="field in createFields" :key="field.name" class="create-field">
          <span>{{ field.label }}</span>
          <select v-if="field.type === 'select'" v-model="createValues[field.name]">
            <option v-for="opt in field.options" :key="opt" :value="opt">{{ opt }}</option>
          </select>
          <input
            v-else-if="field.type === 'checkbox'"
            v-model="createValues[field.name]"
            type="checkbox"
          />
          <input v-else v-model="createValues[field.name]" :placeholder="field.placeholder ?? field.label" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="createOpen = false">取消</button>
          <button class="btn primary" type="submit" :disabled="submitting">确认登记</button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import {
  activateAuthForm,
  closeAuthForm,
  confirmManuscript as confirmManuscriptApi,
  createAuthForm,
  createAuthLicense,
  credentialTrace,
  fetchAuthOverview,
  issueCredential,
  journalDecisions,
  listAuthModule,
  manuscriptBasis,
  materialAuthorization,
  recordWithdrawal,
  submitBatch,
  submitManuscript,
  suspendCredential as suspendCredentialApi,
} from '@/api/authorization-service'

type Row = Record<string, unknown>
type FieldDef = {
  name: string
  label: string
  type?: 'text' | 'select' | 'checkbox'
  options?: string[]
  placeholder?: string
}

const tabs = [
  { key: 'overview', label: '总览' },
  { key: 'forms', label: '科研授权单' },
  { key: 'licenses', label: '衍生授权书' },
  { key: 'withdrawals', label: '母版撤回' },
  { key: 'credentials', label: '取件凭据' },
  { key: 'manuscripts', label: '稿件核对' },
  { key: 'batches', label: '同时提交/仲裁' },
  { key: 'trace', label: '查证' },
] as const

const activeTab = ref<string>('overview')
const errorMessage = ref('')
const submitting = ref(false)
const overview = ref<Record<string, any>>({})
const arbitrationRule = ref('同批次竞争首发位时，持馆方已发出有效取件凭据的一方优先。')

const tables = reactive<Record<string, Row[]>>({
  forms: [],
  licenses: [],
  withdrawals: [],
  credentials: [],
  manuscripts: [],
  receipts: [],
  batches: [],
})

const MODULE_TO_TABLE: Record<string, string> = {
  auth_research_form: 'forms',
  auth_derivative_license: 'licenses',
  auth_withdrawal: 'withdrawals',
  auth_credential: 'credentials',
  auth_manuscript: 'manuscripts',
  auth_receipt: 'receipts',
  auth_batch: 'batches',
}

async function loadAll() {
  errorMessage.value = ''
  try {
    const [ov, ...pages] = await Promise.all([
      fetchAuthOverview(),
      ...Object.keys(MODULE_TO_TABLE).map((module) => listAuthModule(module)),
    ])
    overview.value = ov
    Object.keys(MODULE_TO_TABLE).forEach((module, index) => {
      tables[MODULE_TO_TABLE[module]] = pages[index].items
    })
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '授权台账读取失败'
  }
}

function resultClass(result: string): string {
  if (result === '可发表') return 'badge-publish'
  if (result === '等待') return 'badge-wait'
  return 'badge-block'
}

// ── 通用登记弹窗 ───────────────────────────────────────────────
const createOpen = ref(false)
const createKind = ref('')
const createTitle = ref('')
const createValues = reactive<Record<string, unknown>>({})

const FIELD_DEFS: Record<string, { title: string; fields: FieldDef[] }> = {
  form: {
    title: '登记科研授权单',
    fields: [
      { name: '授权单号', label: '授权单号' },
      { name: '数字化项目', label: '数字化项目' },
      { name: '关联藏品', label: '关联藏品' },
      { name: '素材范围', label: '素材范围（逗号分隔，逐项列明）' },
      { name: '科研用途', label: '科研用途' },
      { name: '使用课题', label: '使用课题（可空）' },
      { name: '许可刊物', label: '许可刊物（逗号分隔）', placeholder: '主刊,副刊' },
    ],
  },
  license: {
    title: '签发低清衍生件授权书',
    fields: [
      { name: '授权书编号', label: '授权书编号' },
      { name: '授权单号', label: '所属科研授权单号' },
      { name: '素材编号', label: '素材编号（须在授权单素材范围内）' },
      { name: '素材名称', label: '素材名称（可空）' },
      { name: '授权用途', label: '授权用途（逗号分隔）' },
      { name: '授权内容', label: '授权内容（逗号分隔）' },
      { name: '许可刊物', label: '许可刊物（逗号分隔）', placeholder: '主刊,副刊' },
    ],
  },
  withdrawal: {
    title: '登记母版撤回',
    fields: [
      { name: '撤回单号', label: '撤回单号' },
      { name: '数字化项目', label: '数字化项目' },
      { name: '覆盖素材', label: '覆盖素材（逗号分隔）' },
      { name: '说明', label: '说明（可空）' },
    ],
  },
  credential: {
    title: '签发低清取件凭据',
    fields: [
      { name: '凭据编号', label: '凭据编号' },
      { name: '授权书编号', label: '授权书编号' },
      { name: '素材编号', label: '素材编号' },
      { name: '持有刊物', label: '持有刊物', type: 'select', options: ['主刊', '副刊'] },
      { name: '持有编辑', label: '持有编辑（可空）' },
    ],
  },
  manuscript: {
    title: '登记稿件用图申请',
    fields: [
      { name: '稿件编号', label: '稿件编号' },
      { name: '刊物', label: '刊物', type: 'select', options: ['主刊', '副刊'] },
      { name: '期号', label: '期号' },
      { name: '素材编号', label: '素材编号' },
      { name: '申请用途', label: '申请用途' },
      { name: '申请内容', label: '申请内容' },
      { name: '凭据编号', label: '取件凭据编号（可空）' },
      { name: '确认材料齐备', label: '清样/确认材料已齐备', type: 'checkbox' },
    ],
  },
}

const createFields = ref<FieldDef[]>([])

function openCreate(kind: string) {
  createKind.value = kind
  const def = FIELD_DEFS[kind]
  createTitle.value = def.title
  createFields.value = def.fields
  Object.keys(createValues).forEach((key) => delete createValues[key])
  def.fields.forEach((field) => {
    createValues[field.name] = field.type === 'checkbox' ? false : ''
  })
  if (kind === 'form') createValues['许可刊物'] = '主刊,副刊'
  createOpen.value = true
}

async function submitCreate() {
  submitting.value = true
  errorMessage.value = ''
  try {
    const values = { ...createValues }
    const result =
      createKind.value === 'form'
        ? await createAuthForm(values)
        : createKind.value === 'license'
          ? await createAuthLicense(values)
          : createKind.value === 'withdrawal'
            ? await recordWithdrawal(values)
            : createKind.value === 'credential'
              ? await issueCredential(values)
              : await submitManuscript(values)
    if (!result.ok) throw new Error(result.message)
    createOpen.value = false
    await loadAll()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    submitting.value = false
  }
}

async function activateForm(id: number) {
  const result = await activateAuthForm(id)
  await finishAction(result)
}

async function closeForm(id: number) {
  const result = await closeAuthForm(id)
  await finishAction(result)
}

async function suspendCredential(id: number) {
  const reason = window.prompt('请填写凭据停用原因（将写入明确回执）', '该凭据已不可继续办理')
  if (reason === null) return
  const result = await suspendCredentialApi(id, reason)
  await finishAction(result)
}

async function confirmManuscript(id: number) {
  const note = window.prompt('清样/确认材料说明', '迟到清样确认到达')
  if (note === null) return
  const result = await confirmManuscriptApi(id, note)
  await finishAction(result)
}

async function finishAction(result: { ok: boolean; message: string }) {
  if (!result.ok) {
    errorMessage.value = result.message
    return
  }
  errorMessage.value = ''
  await loadAll()
}

// ── 查证 ───────────────────────────────────────────────────────
const traceResult = ref<Record<string, unknown> | null>(null)
const basisResult = ref<Record<string, unknown> | null>(null)
const traceJournal = ref('副刊')
const traceIssue = ref('')
const journalResult = ref<Record<string, unknown> | null>(null)
const traceMaterial = ref('')
const materialResult = ref<Record<string, unknown> | null>(null)

async function traceCredential(id: number) {
  traceResult.value = await credentialTrace(id)
}

async function viewBasis(id: number) {
  basisResult.value = await manuscriptBasis(id)
}

async function queryJournalDecisions() {
  journalResult.value = await journalDecisions(traceJournal.value, traceIssue.value || undefined)
}

async function queryMaterial() {
  if (!traceMaterial.value.trim()) return
  materialResult.value = await materialAuthorization(traceMaterial.value.trim())
}

// ── 同时提交批次 ───────────────────────────────────────────────
const batchNo = ref('')
const batchItems = ref<Row[]>([])

function emptyBatchItem(): Row {
  return {
    稿件编号: '',
    刊物: '主刊',
    期号: '',
    素材编号: '',
    申请用途: '学术论文配图',
    申请内容: '',
    凭据编号: '',
    确认材料齐备: false,
  }
}

function addBatchItem() {
  batchItems.value.push(emptyBatchItem())
}

async function submitBatchForm() {
  errorMessage.value = ''
  if (!batchNo.value.trim()) {
    errorMessage.value = '请填写批次号'
    return
  }
  if (!batchItems.value.length) {
    errorMessage.value = '请至少增加一条稿件'
    return
  }
  submitting.value = true
  try {
    const result = await submitBatch(batchNo.value.trim(), batchItems.value.map((item) => ({ ...item })))
    if (!result.ok) throw new Error(result.message)
    batchNo.value = ''
    batchItems.value = []
    await loadAll()
    activeTab.value = 'batches'
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '批次提交失败'
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  addBatchItem()
  addBatchItem()
  void loadAll()
})
</script>

<style scoped>
.tab-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 12px 0 18px;
  border-bottom: 1px solid var(--border);
}
.tab-item {
  border: 1px solid var(--border);
  border-bottom: none;
  background: #fff;
  border-radius: 8px 8px 0 0;
  padding: 8px 14px;
  cursor: pointer;
  font: inherit;
  font-size: 13px;
  color: var(--muted);
}
.tab-item.active {
  background: var(--brand);
  color: #fff;
  border-color: var(--brand);
  font-weight: 700;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  gap: 12px;
  flex-wrap: wrap;
}
.panel-head h3 { margin: 0; font-size: 16px; }
.badge {
  display: inline-block;
  border-radius: 10px;
  padding: 2px 10px;
  font-size: 12px;
  white-space: nowrap;
}
.badge-publish { background: #dcfce7; color: #166534; }
.badge-wait { background: #fef3c7; color: #92400e; }
.badge-block { background: #fee2e2; color: #991b1b; }
.badge-info { background: #dbeafe; color: #1e40af; }
.reason-cell { min-width: 16em; font-size: 12px; color: var(--muted); }
.detail-box {
  margin-top: 14px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
}
.detail-box pre {
  margin: 8px 0 0;
  max-height: 320px;
  overflow: auto;
  font-size: 12px;
  background: #f8fafc;
  padding: 10px;
  border-radius: 6px;
}
.batch-form {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px;
}
.batch-item {
  display: grid;
  grid-template-columns: repeat(4, minmax(120px, 1fr)) auto;
  gap: 8px;
  margin-bottom: 8px;
  align-items: center;
}
.batch-item input,
.batch-item select {
  padding: 7px 9px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  font: inherit;
  font-size: 13px;
  min-width: 0;
}
.inline-check {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  white-space: nowrap;
}
.form-hint { font-size: 12px; color: var(--muted); margin: 6px 0 12px; }
.trace-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}
.trace-card {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px;
}
.trace-card h3 { margin: 0 0 12px; font-size: 15px; }
.trace-form { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
.trace-form input,
.trace-form select {
  padding: 7px 9px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  font: inherit;
}
.trace-card pre {
  max-height: 360px;
  overflow: auto;
  font-size: 12px;
  background: #f8fafc;
  padding: 10px;
  border-radius: 6px;
}
@media (max-width: 980px) {
  .trace-grid { grid-template-columns: 1fr; }
  .batch-item { grid-template-columns: 1fr 1fr; }
}
</style>

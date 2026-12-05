/** 数字化素材科研授权工作台接口封装：只对接 /api/authorization 固定路由。 */
import { request } from './client'

export type AuthActionResult = {
  ok: boolean
  message: string
  entry?: Record<string, unknown> | null
}

export type AuthPage = {
  items: Record<string, unknown>[]
  total: number
  page: number
  size: number
}

async function send<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await request(`/api/authorization${path}`, init)
  if (!response.ok) throw new Error(`接口返回 ${response.status}`)
  return (await response.json()) as T
}

function post(path: string, payload: unknown): Promise<AuthActionResult> {
  return send(path, { method: 'POST', body: JSON.stringify(payload) })
}

export function fetchAuthOverview(): Promise<Record<string, unknown>> {
  return send('/overview')
}

export function fetchAuthConstants(): Promise<Record<string, unknown>> {
  return send('/constants')
}

export function listAuthModule(module: string): Promise<AuthPage> {
  return send(`/module/${encodeURIComponent(module)}`)
}

export function createAuthForm(values: Record<string, unknown>): Promise<AuthActionResult> {
  return post('/forms', { values })
}

export function activateAuthForm(id: number): Promise<AuthActionResult> {
  return post(`/forms/${id}/activate`, {})
}

export function closeAuthForm(id: number): Promise<AuthActionResult> {
  return post(`/forms/${id}/close`, {})
}

export function createAuthLicense(values: Record<string, unknown>): Promise<AuthActionResult> {
  return post('/licenses', { values })
}

export function recordWithdrawal(values: Record<string, unknown>): Promise<AuthActionResult> {
  return post('/withdrawals', { values })
}

export function issueCredential(values: Record<string, unknown>): Promise<AuthActionResult> {
  return post('/credentials', { values })
}

export function suspendCredential(id: number, reason: string): Promise<AuthActionResult> {
  return post(`/credentials/${id}/suspend`, { reason })
}

export function credentialTrace(id: number): Promise<Record<string, unknown>> {
  return send(`/credentials/${id}/trace`)
}

export function submitManuscript(values: Record<string, unknown>): Promise<AuthActionResult> {
  return post('/manuscripts', { values })
}

export function confirmManuscript(id: number, note: string): Promise<AuthActionResult> {
  return post(`/manuscripts/${id}/confirm`, { note })
}

export function manuscriptBasis(id: number): Promise<Record<string, unknown>> {
  return send(`/manuscripts/${id}/basis`)
}

export function submitBatch(batchNo: string, items: Record<string, unknown>[]): Promise<AuthActionResult> {
  return post('/batches', { batch_no: batchNo, items })
}

export function journalDecisions(journal: string, issue?: string): Promise<Record<string, unknown>> {
  const query = issue ? `?issue=${encodeURIComponent(issue)}` : ''
  return send(`/journals/${encodeURIComponent(journal)}/decisions${query}`)
}

export function materialAuthorization(material: string): Promise<Record<string, unknown>> {
  return send(`/materials/${encodeURIComponent(material)}`)
}

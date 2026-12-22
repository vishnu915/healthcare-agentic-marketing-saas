import type { AgentMetric, Approval, Artifact, Clinic, KnowledgeDocumentRecord, KnowledgeSearchResult, Workflow, WorkflowTask } from '../types'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'
export function token() { return localStorage.getItem('carepilot-session') ? JSON.parse(localStorage.getItem('carepilot-session')!).token as string : null }
async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  headers.set('Content-Type', 'application/json')
  if (token()) headers.set('Authorization', `Bearer ${token()}`)
  const response = await fetch(`${API}${path}`, { ...options, headers })
  if (!response.ok) { let detail = `${response.status} ${response.statusText}`; try { const body = await response.json(); detail = body.detail || detail } catch { /* retain status */ } throw new Error(detail) }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}
export const api = {
  login: (data: { email: string; password: string }) => request<any>('/auth/login', { method: 'POST', body: JSON.stringify(data) }),
  register: (data: Record<string, unknown>) => request<any>('/auth/register', { method: 'POST', body: JSON.stringify(data) }),
  me: () => request<{ user: any; clinic: Clinic; role: string }>('/auth/me'),
  dashboard: (clinicId: string) => request<any>(`/clinics/${clinicId}/dashboard`),
  createWorkflow: (objective: string) => request<{ workflow_id: string; status: string }>('/workflows', { method: 'POST', body: JSON.stringify({ objective }) }),
  workflows: () => request<{ items: Workflow[] }>('/workflows'),
  workflow: (id: string) => request<Workflow>(`/workflows/${id}`),
  tasks: (id: string) => request<WorkflowTask[]>(`/workflows/${id}/tasks`),
  artifacts: (id: string) => request<Artifact[]>(`/workflows/${id}/artifacts`),
  approvals: (status?: string) => request<Approval[]>(`/approvals${status ? `?status=${status}` : ''}`),
  approve: (id: string, comment: string) => request<Approval>(`/approvals/${id}/approve`, { method: 'POST', body: JSON.stringify({ comment }) }),
  reject: (id: string, comment: string) => request<Approval>(`/approvals/${id}/reject`, { method: 'POST', body: JSON.stringify({ comment }) }),
  requestChanges: (id: string, comment: string) => request<any>(`/approvals/${id}/request-changes`, { method: 'POST', body: JSON.stringify({ comment }) }),
  agents: () => request<AgentMetric[]>('/agents'),
  aiProvider: () => request<{provider:string;model:string;simulation_mode:boolean;live_publishing_enabled:boolean}>('/settings/ai-provider'),
  audit: (workflowId?: string) => request<any[]>(`/audit/logs${workflowId ? `?workflow_id=${workflowId}` : ''}`),
  knowledgeDocuments: () => request<KnowledgeDocumentRecord[]>('/knowledge/documents'),
  deleteKnowledgeDocument: (id: string) => request<void>(`/knowledge/documents/${id}`, { method: 'DELETE' }),
  reindexKnowledgeDocument: (id: string) => request<any>(`/knowledge/documents/${id}/reindex`, { method: 'POST' }),
  searchKnowledge: (query: string) => request<{query:string;items:KnowledgeSearchResult[]}>('/knowledge/search', { method: 'POST', body: JSON.stringify({ query, limit: 5 }) }),
}
export async function uploadKnowledgeDocument(file: File) {
  const form = new FormData(); form.set('file', file)
  const response = await fetch(`${API}/knowledge/documents`, { method: 'POST', headers: { Authorization: `Bearer ${token()}` }, body: form })
  if (!response.ok) { let detail = `${response.status} ${response.statusText}`; try { detail = (await response.json()).detail || detail } catch { /* keep status */ } throw new Error(detail) }
  return response.json()
}
export async function streamEvents(workflowId: string, onEvent: (event: any) => void, signal: AbortSignal) {
  const response = await fetch(`${API}/workflows/${workflowId}/events`, { headers: { Authorization: `Bearer ${token()}` }, signal })
  if (!response.ok || !response.body) throw new Error('Could not connect to the workflow event stream')
  const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = ''
  while (true) {
    const { value, done } = await reader.read(); if (done) break
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n'); buffer = blocks.pop() || ''
    for (const block of blocks) {
      const data = block.split('\n').find((line) => line.startsWith('data: '))?.slice(6)
      if (data && data !== '{}') { try { onEvent(JSON.parse(data)) } catch { /* ignore malformed keep-alive */ } }
    }
  }
}

async function req<T>(method: string, url: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method, headers: {} }
  if (body instanceof FormData) init.body = body
  else if (body !== undefined) {
    init.body = JSON.stringify(body)
    ;(init.headers as Record<string, string>)['content-type'] = 'application/json'
  }
  const r = await fetch(url, init)
  const data = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error((data && (data.detail || data.message)) || `${r.status} ${r.statusText}`)
  return data as T
}

export const api = {
  get: <T,>(u: string) => req<T>('GET', u),
  post: <T,>(u: string, b?: unknown) => req<T>('POST', u, b ?? {}),
  put: <T,>(u: string, b?: unknown) => req<T>('PUT', u, b ?? {}),
}

export type Run = {
  id: number; project_id: string; stage: number; scope: string; round: number; status: string
  started_at: number; finished_at: number | null; summary: string | null; error: string | null
  revision_comment: string | null; cost_usd: number | null; provider: string | null
  tokens_in: number | null; tokens_out: number | null; tokens_cached: number | null; attention?: string | null
  log?: string; files?: string[]; approvals?: { decision: string; comment: string; at: number; content_hash: string | null; approver: string }[]
}
export type Stage = { stage: number; title: string; agent: string; approver_role: string; per_slice: boolean; status: string; run: Run | null }
export type Slice = { id: string; title: string; stories: string[];
  activity?: { stage: number; status: string; run_id: number; attention: string | null; fixing: boolean; started_at?: string } | null; depends_on: string[]; stages: Record<string, string>; done: boolean; locked: boolean; current_stage: number | null; current_status: string }
export type Question = { id: number; project_id: string; run_id: number; text: string; status: string; answer: string | null; project_name?: string
  recommendation: string | null; options: string | null; rationale: string | null }
export type Project = {
  autopilot?: boolean
  legacy_build?: boolean
  tokens?: { input: number; cached: number; output: number; runs: number }
  id: string; name: string; created_at: number; mendix_version: string | null; design_system: string; security_profiles: string
  approved_stages?: number; current?: { stage: number; title: string; status: string } | null
  stages?: Stage[]; slices?: Slice[]; questions?: Question[]; inventory?: string | null; workspace?: string
}
export type Settings = { org_name: string; platform_name: string; default_theme: string; provider: string; model_override: string; stage_timeout_minutes: string; effort: string; approval_mode: string; has_api_key: boolean; version: string }

export function ago(ts?: number | null) {
  if (!ts) return ''
  const s = Date.now() / 1000 - ts
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return `${Math.floor(s / 86400)} days ago`
}

export const fmtTokens = (n: number | null | undefined) =>
  n == null ? '—' : n >= 1_000_000 ? `${(n / 1_000_000).toFixed(1)}M` : n >= 1000 ? `${Math.round(n / 1000)}k` : String(n)

export type Story = { id: string; title: string; epic?: string | null; as_a?: string | null; acceptance: string[]; inferred?: boolean; source: string[]; path: string; text?: string }

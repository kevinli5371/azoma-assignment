import type { Category, Job, SavedPrompt, Upload } from './types'

const DEFAULT_BASE_URL = 'http://localhost:8000'

function getBaseUrl() {
  return (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? DEFAULT_BASE_URL
}

function getToken() {
  return localStorage.getItem('mock_jwt') ?? ''
}

export function setToken(token: string) {
  localStorage.setItem('mock_jwt', token)
}

export function clearToken() {
  localStorage.removeItem('mock_jwt')
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${getBaseUrl()}${path}`
  const token = getToken()

  const headers = new Headers(init?.headers ?? {})
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (!(init?.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const res = await fetch(url, { ...init, headers })
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`
    try {
      const data = (await res.json()) as { error?: { message?: string } }
      message = data?.error?.message ?? message
    } catch {
      // ignore
    }
    throw new Error(message)
  }

  // 204
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export async function mockLogin(email: string) {
  const data = await request<{ token: string; user: { id: string; email: string } }>(
    '/auth/mock-login',
    {
      method: 'POST',
      body: JSON.stringify({ email }),
    },
  )
  setToken(data.token)
  return data.user
}

export async function getMe() {
  return await request<{ id: string; email: string }>('/me')
}

export async function listCategories() {
  return await request<{ categories: Category[] }>('/categories')
}

export async function uploadFiles(files: File[]) {
  const form = new FormData()
  for (const f of files) form.append('files', f)
  return await request<{ uploads: Upload[] }>('/upload', { method: 'POST', body: form })
}

export async function generatePrompt(category_id: string, upload_ids: string[]) {
  return await request<{ job_id: string }>('/prompts/generate', {
    method: 'POST',
    body: JSON.stringify({ category_id, upload_ids }),
  })
}

export async function getJob(job_id: string) {
  return await request<{ job: Job }>(`/jobs/${encodeURIComponent(job_id)}`)
}

export async function savePrompt(category_id: string, prompt: string) {
  return await request<{ saved: SavedPrompt }>('/prompts', {
    method: 'POST',
    body: JSON.stringify({ category_id, prompt }),
  })
}

export async function loadPrompt(category_id: string) {
  return await request<{ saved: SavedPrompt | null }>(
    `/prompts?category_id=${encodeURIComponent(category_id)}`,
  )
}


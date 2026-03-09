export type Category = {
  id: string
  name: string
  template_text: string
}

export type Upload = {
  id: string
  original_filename: string
  mime_type: string
  created_at: string
}

export type JobStatus = 'queued' | 'running' | 'succeeded' | 'failed'

export type Job = {
  id: string
  status: JobStatus
  prompt?: string
  error?: string
}

export type SavedPrompt = {
  category_id: string
  prompt: string
  updated_at: string
}


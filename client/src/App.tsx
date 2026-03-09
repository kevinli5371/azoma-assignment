import './App.css'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Category, Job, Upload } from './types'
import {
  clearToken,
  generatePrompt,
  getJob,
  getMe,
  listCategories,
  loadPrompt,
  mockLogin,
  savePrompt,
  uploadFiles,
} from './api'

function App() {
  const [authEmail, setAuthEmail] = useState('demo@local')
  const [me, setMe] = useState<{ id: string; email: string } | null>(null)
  const [authError, setAuthError] = useState<string | null>(null)
  const [authBusy, setAuthBusy] = useState(false)

  const [categories, setCategories] = useState<Category[]>([])
  const [selectedCategoryId, setSelectedCategoryId] = useState<string>('')
  const selectedCategory = useMemo(
    () => categories.find((c) => c.id === selectedCategoryId) ?? null,
    [categories, selectedCategoryId],
  )

  const [uploads, setUploads] = useState<Upload[]>([])
  const [pickedFiles, setPickedFiles] = useState<File[]>([])
  const [uploadBusy, setUploadBusy] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)

  const [job, setJob] = useState<Job | null>(null)
  const [generateBusy, setGenerateBusy] = useState(false)
  const [generateError, setGenerateError] = useState<string | null>(null)

  const [promptText, setPromptText] = useState('')
  const [savedStatus, setSavedStatus] = useState<string | null>(null)
  const [saveBusy, setSaveBusy] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)

  const pollTimer = useRef<number | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    ;(async () => {
      try {
        const m = await getMe()
        setMe(m)
        setAuthError(null)
      } catch {
        setMe(null)
      }
    })()
    return () => {
      if (pollTimer.current) window.clearInterval(pollTimer.current)
    }
  }, [])

  useEffect(() => {
    if (!me) return
    ;(async () => {
      const { categories } = await listCategories()
      setCategories(categories)
      if (!selectedCategoryId && categories.length > 0) setSelectedCategoryId(categories[0]!.id)
    })().catch((e) => {
      console.error(e)
    })
  }, [me, selectedCategoryId])

  useEffect(() => {
    if (!me || !selectedCategoryId) return
    setSavedStatus(null)
    setSaveError(null)
    ;(async () => {
      try {
        const { saved } = await loadPrompt(selectedCategoryId)
        if (saved?.prompt) setPromptText(saved.prompt)
        else setPromptText('')
      } catch (e) {
        console.error(e)
      }
    })()
  }, [me, selectedCategoryId])

  async function onMockLogin() {
    setAuthBusy(true)
    setAuthError(null)
    try {
      const user = await mockLogin(authEmail.trim() || 'demo@local')
      setMe(user)
    } catch (e) {
      setAuthError(e instanceof Error ? e.message : 'Login failed')
    } finally {
      setAuthBusy(false)
    }
  }

  function onLogout() {
    clearToken()
    setMe(null)
    setCategories([])
    setSelectedCategoryId('')
    setUploads([])
    setPickedFiles([])
    setJob(null)
    setPromptText('')
  }

  async function onUpload() {
    if (!me) return
    if (pickedFiles.length === 0) return
    setUploadBusy(true)
    setUploadError(null)
    try {
      const { uploads } = await uploadFiles(pickedFiles)
      setUploads(uploads)
      setGenerateError(null)
      setJob(null)
    } catch (e) {
      setUploadError(e instanceof Error ? e.message : 'Upload failed')
    } finally {
      setUploadBusy(false)
    }
  }

  async function onGenerate() {
    if (!selectedCategoryId) return
    setGenerateBusy(true)
    setGenerateError(null)
    setSavedStatus(null)
    try {
      const upload_ids = uploads.map((u) => u.id)
      const { job_id } = await generatePrompt(selectedCategoryId, upload_ids)
      setJob({ id: job_id, status: 'queued' })

      if (pollTimer.current) window.clearInterval(pollTimer.current)
      pollTimer.current = window.setInterval(async () => {
        try {
          const { job } = await getJob(job_id)
          setJob(job)
          if (job.status === 'succeeded') {
            if (job.prompt != null) setPromptText(job.prompt)
            if (pollTimer.current) window.clearInterval(pollTimer.current)
            pollTimer.current = null
          }
          if (job.status === 'failed') {
            if (pollTimer.current) window.clearInterval(pollTimer.current)
            pollTimer.current = null
          }
        } catch (e) {
          console.error(e)
        }
      }, 800)
    } catch (e) {
      setGenerateError(e instanceof Error ? e.message : 'Generate failed')
    } finally {
      setGenerateBusy(false)
    }
  }

  async function onSave() {
    if (!selectedCategoryId) return
    setSaveBusy(true)
    setSaveError(null)
    setSavedStatus(null)
    try {
      await savePrompt(selectedCategoryId, promptText)
      setSavedStatus('Saved.')
    } catch (e) {
      setSaveError(e instanceof Error ? e.message : 'Save failed')
    } finally {
      setSaveBusy(false)
    }
  }

  return (
    <div className="page">
      <header className="topbar">
        <div className="logo-wordmark">Prompt Builder</div>
        <div className="auth">
          {me ? (
            <>
              <div className="auth__me">
                Signed in as <span className="mono">{me.email}</span>
              </div>
              <button className="btn btn--ghost" onClick={onLogout}>
                Logout
              </button>
            </>
          ) : (
            <>
              <input
                className="input input--compact"
                value={authEmail}
                onChange={(e) => setAuthEmail(e.target.value)}
                placeholder="you@brand.com"
              />
              <button className="btn btn--primary" onClick={onMockLogin} disabled={authBusy}>
                {authBusy ? 'Signing in…' : 'Mock login'}
              </button>
            </>
          )}
        </div>
      </header>

      {authError ? <div className="banner banner--error layout">{authError}</div> : null}

      <main className="layout">
        <section className="hero">
          <div className="hero__left">
            <h1 className="hero__title">Turn raw context into reusable system prompts.</h1>
            <p className="hero__subtitle">
              Upload brand docs, choose an agent category, and generate consistent system prompts your teams
              can reuse across agents.
            </p>
            <div className="hero__actions">
              <button
                className="btn btn--primary"
                onClick={onGenerate}
                disabled={!me || !selectedCategoryId || generateBusy || uploads.length === 0}
              >
                {generateBusy ? 'Generating…' : 'Generate prompt'}
              </button>
              <button
                className="btn btn--secondary"
                onClick={onSave}
                disabled={!me || !selectedCategoryId || saveBusy}
              >
                {saveBusy ? 'Saving…' : 'Save prompt'}
              </button>
              {job ? (
                <span className="pill">
                  Job <span className="mono">{job.id}</span> · <b>{job.status}</b>
                </span>
              ) : (
                <span className="muted">Upload files, then generate a prompt.</span>
              )}
              {savedStatus ? <span className="pill pill--ok">{savedStatus}</span> : null}
            </div>
            <div className="prompt-card card">
              <div className="card__title">Generated agent system prompt</div>
              <div className="card__body">
                {generateError ? <div className="banner banner--error">{generateError}</div> : null}
                {job?.status === 'failed' && job.error ? (
                  <div className="banner banner--error">{job.error}</div>
                ) : null}
                {saveError ? <div className="banner banner--error">{saveError}</div> : null}

                <label className="label">
                  Prompt
                  <textarea
                    className="textarea"
                    value={promptText}
                    onChange={(e) => setPromptText(e.target.value)}
                    placeholder="Generated prompt will appear here…"
                  />
                </label>
              </div>
            </div>
          </div>

          <div className="hero__right">
            <div className="card">
              <div className="card__section">
                <div className="card__section-header">
                  <span className="card__eyebrow">Step 1</span>
                  <span className="card__title-sm">Select agent category</span>
                </div>
                {!me ? (
                  <div className="muted">Sign in to load categories.</div>
                ) : categories.length === 0 ? (
                  <div className="muted">Loading categories…</div>
                ) : (
                  <>
                    <label className="label">
                      Category
                      <select
                        className="input"
                        value={selectedCategoryId}
                        onChange={(e) => setSelectedCategoryId(e.target.value)}
                      >
                        {categories.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    {selectedCategory ? (
                      <div className="hint">
                        <div className="hint__title">Template</div>
                        <pre className="pre">{selectedCategory.template_text}</pre>
                      </div>
                    ) : null}
                  </>
                )}
              </div>
            </div>

            <div className="card card--spaced">
              <div className="card__section">
                <div className="card__section-header">
                  <span className="card__eyebrow">Step 2</span>
                  <span className="card__title-sm">Upload context (PDF or TXT)</span>
                </div>
                <div className="muted">
                  Upload one or more brand or product files. TXT and PDFs are fully supported; large PDFs are
                  truncated safely.
                </div>
                <input
                  ref={fileInputRef}
                  className="file-input-hidden"
                  type="file"
                  multiple
                  onChange={(e) => setPickedFiles(Array.from(e.target.files ?? []))}
                />
                <div className="row row--wrap file-picker-row">
                  <button
                    type="button"
                    className="btn btn--ghost-sm"
                    onClick={() => fileInputRef.current?.click()}
                  >
                    Choose files
                  </button>
                  <div className="muted">
                    {pickedFiles.length ? `${pickedFiles.length} file(s) selected` : 'No files selected'}
                  </div>
                </div>
                <div className="row row--wrap file-actions">
                  <button
                    className="btn btn--primary-outline"
                    onClick={onUpload}
                    disabled={!me || pickedFiles.length === 0 || uploadBusy}
                  >
                    {uploadBusy ? 'Uploading…' : 'Upload selected'}
                  </button>
                </div>
                {uploadError ? <div className="banner banner--error">{uploadError}</div> : null}
                {uploads.length ? (
                  <div className="list">
                    {uploads.map((u) => (
                      <div key={u.id} className="list__item">
                        <div className="list__title">{u.original_filename}</div>
                        <div className="list__meta">
                          <span className="mono">{u.mime_type}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="muted">No uploads yet.</div>
                )}
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App

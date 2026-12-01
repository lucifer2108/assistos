import { type FormEvent, type ReactNode, useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity, ArrowUpRight, Boxes, Brain, Check, ChevronRight, CircleHelp,
  Command, Database, FileUp, Gauge, KeyRound, LayoutDashboard,
  LogIn, LogOut, MessageSquareText, Play, RefreshCw, Search, Settings,
  ShieldCheck, Sparkles, Workflow, X,
} from 'lucide-react'

const API = 'http://127.0.0.1:8000'
const TOKEN_KEY = 'assist_token'
const LEDGER_KEY = 'assist_ryaag_ledger'

type Health = {
  status: string
  version?: string
  best_provider?: string
  available_providers?: string[]
  mounted_routers?: string[]
}

type ProviderInfo = { configured?: boolean; available?: boolean; model?: string }
type UserInfo = { first_name: string; username: string; email: string; role: string }
type Ledger = { sales: number; purchases: number; upi: number; orders: number }

class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(`${API}${path}`, { ...init, headers })
  } catch {
    throw new Error(`Cannot reach the API at ${API}. Start the backend and retry.`)
  }

  const raw = await response.text()
  let data: unknown = null
  if (raw) {
    try { data = JSON.parse(raw) } catch { data = raw }
  }
  if (!response.ok) {
    const detail = typeof data === 'object' && data !== null && 'detail' in data
      ? String((data as { detail: unknown }).detail)
      : typeof data === 'string' && data
        ? data
        : `Request failed (${response.status})`
    throw new ApiError(detail, response.status)
  }
  return data as T
}

function show(value: unknown): string {
  return typeof value === 'string' ? value : JSON.stringify(value, null, 2)
}

const navigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard, group: 'Workspace' },
  { id: 'assistant', label: 'AI assistant', icon: MessageSquareText, group: 'Workspace' },
  { id: 'knowledge', label: 'Knowledge', icon: Brain, group: 'Workspace' },
  { id: 'workflows', label: 'Workflows', icon: Workflow, group: 'Operations' },
  { id: 'ryaag', label: 'RYAAG operations', icon: Boxes, group: 'Operations' },
  { id: 'settings', label: 'Settings', icon: Settings, group: 'System' },
]

function App() {
  const [section, setSection] = useState('overview')
  const [health, setHealth] = useState<Health | null>(null)
  const [healthError, setHealthError] = useState('')
  const [lastChecked, setLastChecked] = useState<Date | null>(null)
  const [providers, setProviders] = useState<Record<string, ProviderInfo>>({})
  const [user, setUser] = useState<UserInfo | null>(null)
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY) || '')
  const [authError, setAuthError] = useState('')
  const [authBusy, setAuthBusy] = useState(false)

  const title = useMemo(() => navigation.find((item) => item.id === section)?.label ?? 'Overview', [section])

  const refreshHealth = useCallback(async () => {
    try {
      const current = await api<Health>('/health')
      setHealth(current)
      setHealthError('')
      setLastChecked(new Date())
    } catch (error) {
      setHealth(null)
      setHealthError(error instanceof Error ? error.message : 'Backend is unavailable')
    }
  }, [])

  useEffect(() => {
    void refreshHealth()
    const timer = window.setInterval(() => { void refreshHealth() }, 10000)
    return () => window.clearInterval(timer)
  }, [refreshHealth])

  useEffect(() => {
    let active = true
    let providerTimer: number | undefined
    if (!token) {
      setUser(null)
      setProviders({})
      return () => { active = false }
    }
    api<UserInfo>('/auth/me').then((profile) => {
      if (!active) return
      setUser(profile)
      setAuthError('')
      const refreshProviders = () => {
        void api<{ llm_providers?: Record<string, ProviderInfo> }>('/registry/providers')
          .then((status) => { if (active) setProviders(status.llm_providers || {}) })
          .catch((error: unknown) => {
            if (active) setAuthError(error instanceof Error ? error.message : 'Provider status unavailable')
          })
      }
      refreshProviders()
      providerTimer = window.setInterval(refreshProviders, 30000)
    }).catch((error: unknown) => {
      if (!active) return
      const message = error instanceof Error ? error.message : 'Could not load account status'
      if (error instanceof ApiError && error.status === 401) {
        localStorage.removeItem(TOKEN_KEY)
        setToken('')
        setUser(null)
        setProviders({})
        setAuthError('Your session expired. Please sign in again.')
      } else {
        setAuthError(message)
      }
    })
    return () => {
      active = false
      if (providerTimer !== undefined) window.clearInterval(providerTimer)
    }
  }, [token])

  async function signIn(username: string, password: string) {
    setAuthBusy(true)
    setAuthError('')
    try {
      const body = new URLSearchParams({ username, password })
      const result = await api<{ access_token: string }>('/auth/token', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body,
      })
      localStorage.setItem(TOKEN_KEY, result.access_token)
      setToken(result.access_token)
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Sign-in failed')
    } finally {
      setAuthBusy(false)
    }
  }

  async function register(input: { first_name: string; username: string; email: string; password: string; age: number }) {
    setAuthBusy(true)
    setAuthError('')
    try {
      await api('/auth/users', { method: 'POST', body: JSON.stringify(input) })
      await signIn(input.email, input.password)
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Account creation failed')
    } finally {
      setAuthBusy(false)
    }
  }

  function signOut() {
    localStorage.removeItem(TOKEN_KEY)
    setToken('')
    setUser(null)
    setProviders({})
    setSection('overview')
  }

  const needsAuth = section !== 'overview' && section !== 'settings' && !token
  const sectionView = () => {
    if (needsAuth) return <AuthGate error={authError} busy={authBusy} onSignIn={signIn} onRegister={register} />
    switch (section) {
      case 'assistant': return token ? <Assistant /> : <AuthGate error={authError} busy={authBusy} onSignIn={signIn} onRegister={register} />
      case 'knowledge': return token ? <Knowledge /> : <AuthGate error={authError} busy={authBusy} onSignIn={signIn} onRegister={register} />
      case 'workflows': return token ? <Workflows user={user} /> : <AuthGate error={authError} busy={authBusy} onSignIn={signIn} onRegister={register} />
      case 'ryaag': return token ? <Ryaag /> : <AuthGate error={authError} busy={authBusy} onSignIn={signIn} onRegister={register} />
      case 'settings': return <SettingsPanel user={user} providers={providers} token={token} authError={authError} authBusy={authBusy} onSignIn={signIn} onRegister={register} onSignOut={signOut} />
      default: return <Overview health={health} healthError={healthError} lastChecked={lastChecked} providers={providers} user={user} onRefresh={refreshHealth} onNavigate={setSection} onSignIn={signIn} onRegister={register} authError={authError} authBusy={authBusy} />
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" onClick={(event) => { event.preventDefault(); setSection('overview') }}>
          <span className="brand-mark"><Command size={19} /></span>
          <span className="brand-name">ASSIST<span>OS</span></span>
        </a>
        <div className="workspace-picker"><div className="workspace-avatar">A</div><div><strong>Personal workspace</strong><small>Local instance</small></div><ChevronRight size={15} /></div>
        {['Workspace', 'Operations', 'System'].map((group) => (
          <nav className="nav-group" key={group} aria-label={group}>
            <div className="nav-label">{group}</div>
            {navigation.filter((item) => item.group === group).map((item) => {
              const Icon = item.icon
              return <button key={item.id} className={`nav-button ${section === item.id ? 'active' : ''}`} onClick={() => setSection(item.id)} title={item.label} aria-label={item.label}>
                <Icon size={17} strokeWidth={1.8} /><span>{item.label}</span>{section === item.id && <span className="nav-active-mark" />}
              </button>
            })}
          </nav>
        ))}
        <div className="sidebar-bottom">
          <a className="help-link" href={`${API}/docs`} target="_blank" rel="noreferrer"><CircleHelp size={16} /> API documentation <ArrowUpRight size={13} /></a>
          <div className="account-summary">
            <div className={`avatar ${user ? 'online' : ''}`}>{user?.first_name?.[0]?.toUpperCase() || 'U'}</div>
            <div className="account-copy"><strong>{user?.first_name || 'Not signed in'}</strong><small>{user?.role || 'Local access'}</small></div>
            {token && <button className="icon-button" aria-label="Sign out" onClick={signOut}><LogOut size={15} /></button>}
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div className="breadcrumbs"><span>ASSIST OS</span><ChevronRight size={14} /><strong>{title}</strong></div>
          <div className="topbar-right">
            <span className={`connection-pill ${health ? 'connected' : 'disconnected'}`}><span className="status-dot" />{health ? 'API connected' : 'API disconnected'}</span>
            <button className="icon-button refresh-button" aria-label="Refresh API health" title="Refresh status" onClick={() => void refreshHealth()}><RefreshCw size={16} /></button>
            <button className="profile-button" onClick={() => setSection('settings')} aria-label="Open account settings"><span className="avatar small">{user?.first_name?.[0]?.toUpperCase() || 'U'}</span></button>
          </div>
        </header>
        <div className="page-heading">
          <div><div className="eyebrow">{section === 'overview' ? 'SYSTEM CONTROL CENTER' : 'ASSIST OS WORKSPACE'}</div><h1>{title}</h1>
            <p>{sectionSubtitle(section)}</p></div>
          {section === 'overview' && <button className="button secondary" onClick={() => void refreshHealth()}><RefreshCw size={15} /> Refresh</button>}
        </div>
        <div className="content">{sectionView()}</div>
        <footer className="footer"><span>ASSIST OS <span className="footer-version">{health?.version || 'local'}</span></span><span>{lastChecked ? `Last health check ${lastChecked.toLocaleTimeString()}` : 'Waiting for API'}</span></footer>
      </main>
    </div>
  )
}

function sectionSubtitle(section: string) {
  const descriptions: Record<string, string> = {
    overview: 'Live health, provider availability, and system activity at a glance.',
    assistant: 'Chat with the configured model providers through the backend router.',
    knowledge: 'Add documents to persistent memory and search them when you need them.',
    workflows: 'Run supervised tasks, inspect public pages, and execute admin diagnostics.',
    ryaag: 'Track a lightweight operational ledger and save business blueprints to memory.',
    settings: 'Manage your session and inspect backend provider configuration.',
  }
  return descriptions[section] || ''
}

function Overview(props: {
  health: Health | null; healthError: string; lastChecked: Date | null; providers: Record<string, ProviderInfo>;
  user: UserInfo | null; onRefresh: () => Promise<void>; onNavigate: (id: string) => void;
  onSignIn: (email: string, password: string) => Promise<void>;
  onRegister: (input: { first_name: string; username: string; email: string; password: string; age: number }) => Promise<void>;
  authError: string; authBusy: boolean
}) {
  const sprint = useProtectedStatus<Record<string, unknown>>('/sprint-a/status', Boolean(props.user))
  const available = props.health?.available_providers || []
  return <>
    {!props.user && <AuthGate error={props.authError} busy={props.authBusy} onSignIn={props.onSignIn} onRegister={props.onRegister} compact />}
    <section className="hero-panel">
      <div className="hero-copy"><div className="hero-kicker"><Activity size={14} /> LIVE SYSTEM OVERVIEW</div><h2>{props.health ? 'Your workspace is online.' : 'Waiting for your backend.'}</h2><p>{props.health ? 'Service health is checked automatically every 10 seconds.' : props.healthError || 'Start the backend to connect this workstation.'}</p>
        <div className="hero-actions"><button className="button primary" onClick={() => props.onNavigate('assistant')}><Sparkles size={16} /> Open assistant</button><button className="button secondary" onClick={() => props.onNavigate('knowledge')}><Database size={16} /> Explore memory</button></div>
      </div>
      <div className="hero-orbit"><div className="orbit-ring orbit-ring-outer" /><div className="orbit-ring orbit-ring-inner" /><div className="orbit-core"><Command size={27} /></div><span className="orbit-node node-one" /><span className="orbit-node node-two" /><span className="orbit-node node-three" /></div>
    </section>
    <section className="metric-grid">
      <Metric icon={Activity} label="API status" value={props.health?.status || 'Offline'} detail={props.health ? `Checked ${props.lastChecked?.toLocaleTimeString() || 'just now'}` : 'Backend unavailable'} tone={props.health ? 'green' : 'red'} />
      <Metric icon={Gauge} label="Backend version" value={props.health?.version || '—'} detail={`${props.health?.mounted_routers?.length || 0} routers mounted`} />
      <Metric icon={Sparkles} label="Preferred model" value={props.health?.best_provider || '—'} detail="Selected from configured providers" tone="blue" />
      <Metric icon={Database} label="Configured providers" value={`${available.length}`} detail={available.length ? available.join(' · ') : 'None reported'} />
    </section>
    <section className="dashboard-grid">
      <div className="panel provider-panel">
        <PanelHeading icon={Sparkles} title="Model providers" action={<span className="subtle-count">{Object.keys(props.providers).length || available.length} detected</span>} />
        {Object.keys(props.providers).length ? <div className="provider-list">{Object.entries(props.providers).map(([name, item]) => <ProviderRow key={name} name={name} item={item} />)}</div>
          : <div className="empty-state"><div className="empty-icon"><KeyRound size={19} /></div><strong>{props.user ? 'Provider status unavailable' : 'Sign in to inspect providers'}</strong><p>{props.user ? 'The API returned health, but provider details could not be loaded.' : 'Provider keys are never displayed; only configuration status is shown.'}</p></div>}
      </div>
      <div className="panel sprint-panel">
        <PanelHeading icon={ShieldCheck} title="Sprint A status" action={<span className={`tiny-status ${sprint.data ? 'ok' : ''}`}><span />{sprint.data ? 'Live' : sprint.loading ? 'Checking' : 'Sign in required'}</span>} />
        {sprint.data ? <pre className="output compact-output">{show(sprint.data)}</pre> : <div className="empty-state"><div className="empty-icon"><ShieldCheck size={19} /></div><strong>{props.user ? 'Sprint status unavailable' : 'Protected system details'}</strong><p>{props.user ? sprint.error || 'Could not load the status endpoint.' : 'Sign in to view governance, browser, and event-bus status.'}</p></div>}
      </div>
    </section>
    <section className="quick-actions">
      <div className="section-title"><div><div className="eyebrow">GET STARTED</div><h2>Quick actions</h2></div></div>
      <div className="quick-grid">
        <QuickAction icon={MessageSquareText} title="Ask the assistant" detail="Send a prompt through provider fallback." onClick={() => props.onNavigate('assistant')} />
        <QuickAction icon={FileUp} title="Ingest knowledge" detail="Store text or a supported document." onClick={() => props.onNavigate('knowledge')} />
        <QuickAction icon={Workflow} title="Run a workflow" detail="Start a supervised task or a scrape." onClick={() => props.onNavigate('workflows')} />
      </div>
    </section>
  </>
}

function Metric({ icon: Icon, label, value, detail, tone = '' }: { icon: typeof Activity; label: string; value: string; detail: string; tone?: string }) {
  return <div className="metric-card"><div className={`metric-icon ${tone}`}><Icon size={17} /></div><div className="metric-label">{label}</div><div className="metric-value">{value}</div><div className="metric-detail">{detail}</div></div>
}

function PanelHeading({ icon: Icon, title, action }: { icon: typeof Activity; title: string; action?: React.ReactNode }) {
  return <div className="panel-heading"><div className="panel-title"><span className="panel-title-icon"><Icon size={16} /></span><h2>{title}</h2></div>{action}</div>
}

function ProviderRow({ name, item }: { name: string; item: ProviderInfo }) {
  const configured = Boolean(item.configured || item.available)
  return <div className="provider-row"><div className="provider-brand"><span className={`provider-logo ${name}`}>{name.slice(0, 1).toUpperCase()}</span><div><strong>{prettyName(name)}</strong><small>{item.model || 'Model not reported'}</small></div></div><span className={`provider-state ${configured ? 'ready' : ''}`}><span />{configured ? 'Configured' : 'Not configured'}</span></div>
}

function prettyName(value: string) { return value.replace(/[_-]/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()) }

function QuickAction({ icon: Icon, title, detail, onClick }: { icon: typeof Activity; title: string; detail: string; onClick: () => void }) {
  return <button className="quick-card" onClick={onClick}><span className="quick-icon"><Icon size={18} /></span><span className="quick-copy"><strong>{title}</strong><small>{detail}</small></span><ArrowUpRight size={16} className="quick-arrow" /></button>
}

function AuthGate(props: {
  error: string; busy: boolean; compact?: boolean;
  onSignIn: (username: string, password: string) => Promise<void>;
  onRegister: (input: { first_name: string; username: string; email: string; password: string; age: number }) => Promise<void>;
}) {
  const [mode, setMode] = useState<'signin' | 'register'>('signin')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [firstName, setFirstName] = useState('')
  const [email, setEmail] = useState('')
  const [age, setAge] = useState('18')
  const [localError, setLocalError] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    setLocalError('')
    if (mode === 'signin') return props.onSignIn(username, password)
    if (password.length < 8) { setLocalError('Use a password with at least 8 characters.'); return }
    const parsedAge = Number(age)
    if (!Number.isInteger(parsedAge) || parsedAge < 18) { setLocalError('Registration is available for adults (18+).'); return }
    await props.onRegister({ first_name: firstName, username, email, password, age: parsedAge })
  }

  return <div className={`auth-card ${props.compact ? 'auth-card-compact' : ''}`}>
    <div className="auth-intro"><div className="auth-icon"><ShieldCheck size={19} /></div><div><div className="eyebrow">SECURE WORKSPACE</div><h2>{mode === 'signin' ? 'Sign in to continue' : 'Create your account'}</h2><p>{mode === 'signin' ? 'Your API is live. Authenticate to use protected workspace tools.' : 'Create a local operator account to unlock workspace features.'}</p></div></div>
    <div className="auth-tabs"><button className={mode === 'signin' ? 'selected' : ''} onClick={() => { setMode('signin'); setLocalError('') }}><LogIn size={14} /> Sign in</button><button className={mode === 'register' ? 'selected' : ''} onClick={() => { setMode('register'); setLocalError('') }}>Create account</button></div>
    <form className="auth-form" onSubmit={(event) => void submit(event)}>
      {mode === 'register' && <><Field label="Full name"><input required value={firstName} onChange={(event) => setFirstName(event.target.value)} autoComplete="name" placeholder="Your name" /></Field><Field label="Email"><input type="email" required value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" placeholder="you@example.com" /></Field></>}
      <Field label={mode === 'signin' ? 'Email address' : 'Username'}><input required value={username} onChange={(event) => setUsername(event.target.value)} autoComplete={mode === 'signin' ? 'email' : 'username'} placeholder={mode === 'signin' ? 'you@example.com' : 'Choose a username'} /></Field>
      {mode === 'register' && <Field label="Age"><input required type="number" min="18" value={age} onChange={(event) => setAge(event.target.value)} /></Field>}
      <Field label="Password"><input required type="password" minLength={8} value={password} onChange={(event) => setPassword(event.target.value)} autoComplete={mode === 'signin' ? 'current-password' : 'new-password'} placeholder={mode === 'signin' ? 'Your password' : 'At least 8 characters'} /></Field>
      {(props.error || localError) && <div className="inline-error"><X size={15} />{localError || props.error}</div>}
      <button className="button primary auth-submit" type="submit" disabled={props.busy}>{props.busy ? <span className="spinner" /> : mode === 'signin' ? <LogIn size={16} /> : <Check size={16} />}{props.busy ? 'Please wait…' : mode === 'signin' ? 'Sign in to workspace' : 'Create account & sign in'}</button>
    </form>
    <div className="auth-footnote"><ShieldCheck size={13} /> Credentials are sent only to your local ASSIST OS backend.</div>
  </div>
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>
}

function useProtectedStatus<T>(path: string, enabled: boolean) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const reload = useCallback(() => {
    if (!enabled) return
    setLoading(true)
    api<T>(path).then((value) => { setData(value); setError('') })
      .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : 'Request failed'))
      .finally(() => setLoading(false))
  }, [enabled, path])
  useEffect(() => { reload() }, [reload])
  return { data, error, loading, reload }
}

function Assistant() {
  const [prompt, setPrompt] = useState('')
  const [system, setSystem] = useState('')
  const [provider, setProvider] = useState('auto')
  const [result, setResult] = useState<{ response?: string; provider?: string; error?: boolean } | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function send(event: FormEvent) {
    event.preventDefault()
    if (!prompt.trim()) return
    setBusy(true); setError(''); setResult(null)
    try {
      const response = await api<{ response?: string; provider?: string; error?: boolean }>('/models/chat', {
        method: 'POST', body: JSON.stringify({ prompt: prompt.trim(), system, provider }),
      })
      setResult(response)
      if (response.error) setError(response.response || 'No model provider completed the request.')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Assistant request failed') }
    finally { setBusy(false) }
  }

  return <div className="assistant-layout">
    <section className="panel assistant-panel">
      <PanelHeading icon={Sparkles} title="New conversation" action={<span className="live-tag"><span /> Routed by backend</span>} />
      <form onSubmit={(event) => void send(event)}>
        <Field label="Your prompt"><textarea className="assistant-prompt" value={prompt} onChange={(event) => setPrompt(event.target.value)} placeholder="Ask a question, draft a plan, or get help with a task…" rows={6} /></Field>
        <div className="assistant-options"><Field label="Model routing"><select value={provider} onChange={(event) => setProvider(event.target.value)}><option value="auto">Automatic fallback</option><option value="ollama">Ollama</option><option value="gemini">Gemini</option><option value="groq">Groq</option><option value="openrouter">OpenRouter</option></select></Field><Field label="System guidance (optional)"><input value={system} onChange={(event) => setSystem(event.target.value)} placeholder="e.g. Be concise and use bullet points" /></Field></div>
        <div className="form-actions"><span className="muted-hint">Requests use the providers configured by your backend.</span><button className="button primary" type="submit" disabled={busy || !prompt.trim()}>{busy ? <span className="spinner" /> : <Sparkles size={15} />}{busy ? 'Generating…' : 'Send prompt'}</button></div>
      </form>
    </section>
    <section className="panel response-panel">
      <PanelHeading icon={MessageSquareText} title="Response" action={result?.provider ? <span className="provider-chip">{prettyName(result.provider)}</span> : undefined} />
      {busy ? <div className="response-wait"><span className="spinner" />Contacting provider…</div> : error ? <div className="response-error"><X size={17} /><div><strong>Request failed</strong><p>{error}</p></div></div> : result ? <div className="assistant-answer">{result.response}</div> : <div className="empty-state"><div className="empty-icon"><MessageSquareText size={19} /></div><strong>Your response will appear here</strong><p>Choose automatic routing or select an available provider to start a conversation.</p></div>}
    </section>
  </div>
}

function Knowledge() {
  const [collection, setCollection] = useState('default')
  const [source, setSource] = useState('manual')
  const [text, setText] = useState('')
  const [query, setQuery] = useState('')
  const [output, setOutput] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [file, setFile] = useState<File | null>(null)

  async function ingestText() {
    if (!text.trim()) { setError('Enter some text before ingesting.'); return }
    setError(''); setBusy('ingest'); setOutput('')
    try { setOutput(show(await api('/connectors/text/ingest', { method: 'POST', body: JSON.stringify({ text: text.trim(), source, collection }) }))) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Ingestion failed') }
    finally { setBusy('') }
  }
  async function ingestFile() {
    if (!file) { setError('Choose a .txt or .md file first.'); return }
    const form = new FormData()
    form.append('file', file)
    form.append('collection', collection)
    setError(''); setBusy('file'); setOutput('')
    try { setOutput(show(await api('/memory/ingest/file', { method: 'POST', body: form }))) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'File ingestion failed') }
    finally { setBusy('') }
  }
  async function search() {
    if (!query.trim()) { setError('Enter a search query.'); return }
    setError(''); setBusy('search'); setOutput('')
    try { setOutput(show(await api('/memory/search', { method: 'POST', body: JSON.stringify({ collection, query: query.trim(), n_results: 5 }) }))) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Search failed') }
    finally { setBusy('') }
  }

  return <>
    <div className="toolbar-panel panel"><div className="toolbar-copy"><span className="toolbar-icon"><Database size={17} /></span><div><strong>Knowledge collection</strong><small>Documents are stored by the backend and can be retrieved later.</small></div></div><Field label="Collection"><input value={collection} onChange={(event) => setCollection(event.target.value)} /></Field></div>
    <div className="knowledge-grid">
      <section className="panel">
        <PanelHeading icon={FileUp} title="Add knowledge" />
        <div className="form-stack">
          <Field label="Source label"><input value={source} onChange={(event) => setSource(event.target.value)} placeholder="manual, meeting-notes…" /></Field>
          <Field label="Text to store"><textarea className="knowledge-text" value={text} onChange={(event) => setText(event.target.value)} placeholder="Paste notes, reference material, or business information…" /></Field>
          <div className="form-actions"><span className="muted-hint">Text is saved to your selected collection.</span><button className="button primary" onClick={() => void ingestText()} disabled={Boolean(busy)}>{busy === 'ingest' ? <span className="spinner" /> : <Database size={15} />}{busy === 'ingest' ? 'Saving…' : 'Ingest text'}</button></div>
        </div>
        <div className="divider-label"><span>OR UPLOAD A FILE</span></div>
        <div className="file-upload"><input type="file" accept=".txt,.md,text/plain,text/markdown" onChange={(event) => setFile(event.target.files?.[0] || null)} /><button className="button secondary" onClick={() => void ingestFile()} disabled={Boolean(busy)}>{busy === 'file' ? <span className="spinner" /> : <FileUp size={15} />}{busy === 'file' ? 'Uploading…' : 'Upload file'}</button></div>
        <p className="fine-print">Supported file types: .txt and .md.</p>
      </section>
      <section className="panel search-panel">
        <PanelHeading icon={Search} title="Search memory" />
        <div className="search-control"><input value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') void search() }} placeholder="Search stored knowledge…" /><button className="button primary" onClick={() => void search()} disabled={Boolean(busy)} aria-label="Search memory">{busy === 'search' ? <span className="spinner" /> : <Search size={16} />}</button></div>
        <div className="result-area">{error ? <div className="inline-error"><X size={15} />{error}</div> : output ? <pre className="output">{output}</pre> : <div className="empty-state"><div className="empty-icon"><Search size={19} /></div><strong>Search your collection</strong><p>Results will include the matching stored text and source metadata.</p></div>}</div>
      </section>
    </div>
  </>
}

function Workflows({ user }: { user: UserInfo | null }) {
  const [goal, setGoal] = useState('')
  const [provider, setProvider] = useState('auto')
  const [command, setCommand] = useState('pwd')
  const [active, setActive] = useState<'supervisor' | 'terminal' | ''>('')
  const [result, setResult] = useState('')
  const [error, setError] = useState('')

  async function execute(kind: 'supervisor' | 'terminal') {
    setActive(kind); setResult(''); setError('')
    try {
      let data: unknown
      if (kind === 'supervisor') {
        if (!goal.trim()) throw new Error('Describe the outcome for the supervisor.')
        data = await api('/workflows/supervisor', { method: 'POST', body: JSON.stringify({ goal: goal.trim(), provider }) })
      } else {
        data = await api(`/workflows/terminal?command=${encodeURIComponent(command)}`, { method: 'POST' })
      }
      setResult(show(data))
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Workflow failed') }
    finally { setActive('') }
  }

  return <>
    <div className="notice-banner"><ShieldCheck size={16} /><span><strong>Protected operations.</strong> Workflow endpoints require sign-in. Terminal diagnostics are restricted to administrator accounts and a read-only allowlist.</span></div>
    <div className="workflow-grid">
      <section className="panel workflow-card">
        <PanelHeading icon={Sparkles} title="Supervisor workflow" action={<span className="endpoint-label">POST /workflows/supervisor</span>} />
        <p className="panel-description">Describe a task and the supervisor will route it through the configured AI provider.</p>
        <div className="form-stack"><Field label="Desired outcome"><textarea value={goal} onChange={(event) => setGoal(event.target.value)} placeholder="What should the supervisor help you accomplish?" /></Field><Field label="Provider"><select value={provider} onChange={(event) => setProvider(event.target.value)}><option value="auto">Automatic fallback</option><option value="ollama">Ollama</option><option value="gemini">Gemini</option><option value="groq">Groq</option><option value="openrouter">OpenRouter</option></select></Field><button className="button primary" onClick={() => void execute('supervisor')} disabled={Boolean(active)}>{active === 'supervisor' ? <span className="spinner" /> : <Play size={15} />}{active === 'supervisor' ? 'Running…' : 'Run supervisor'}</button></div>
      </section>
      <section className="panel workflow-card">
        <PanelHeading icon={Command} title="Read-only diagnostics" action={<span className="endpoint-label">ADMIN ONLY</span>} />
        <p className="panel-description">Run a command from the backend’s restricted diagnostic allowlist. No shell is exposed.</p>
        <div className="form-stack"><Field label="Allowlisted diagnostic"><input value={command} onChange={(event) => setCommand(event.target.value)} placeholder="pwd" /></Field><button className="button secondary" onClick={() => void execute('terminal')} disabled={Boolean(active) || user?.role !== 'admin'}>{active === 'terminal' ? <span className="spinner" /> : <Play size={15} />}{active === 'terminal' ? 'Running…' : 'Run diagnostic'}</button>{user?.role !== 'admin' && <span className="fine-print">An administrator account is required; the API enforces this too.</span>}</div>
      </section>
      <section className="panel workflow-output">
        <PanelHeading icon={Activity} title="Execution result" action={active ? <span className="live-tag"><span /> Running</span> : undefined} />
        {error ? <div className="response-error"><X size={17} /><div><strong>Execution failed</strong><p>{error}</p></div></div> : result ? <pre className="output">{result}</pre> : <div className="empty-state"><div className="empty-icon"><Activity size={19} /></div><strong>Ready when you are</strong><p>Choose a workflow to see its real backend result here.</p></div>}
      </section>
    </div>
  </>
}

function readLedger(): Ledger {
  try {
    const saved = localStorage.getItem(LEDGER_KEY)
    if (saved) return { sales: 0, purchases: 0, upi: 0, orders: 0, ...JSON.parse(saved) as Partial<Ledger> }
  } catch { /* Invalid local state falls back to empty ledger. */ }
  return { sales: 0, purchases: 0, upi: 0, orders: 0 }
}

function Ryaag() {
  const [ledger, setLedger] = useState<Ledger>(readLedger)
  const [blueprint, setBlueprint] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { localStorage.setItem(LEDGER_KEY, JSON.stringify(ledger)) }, [ledger])
  const gstDue = Math.max((ledger.sales - ledger.purchases) * 0.18, 0)
  function update(key: keyof Ledger, value: string) {
    const number = Math.max(0, Number(value) || 0)
    setLedger((current) => ({ ...current, [key]: number }))
  }
  async function ingestBlueprint() {
    if (!blueprint.trim()) { setError('Add blueprint details before saving.'); return }
    setBusy(true); setError(''); setMessage('')
    try {
      const response = await api('/connectors/text/ingest', { method: 'POST', body: JSON.stringify({ text: blueprint.trim(), source: 'ryaag-blueprint', collection: 'ryaag_ops' }) })
      setMessage(`Blueprint saved to backend memory: ${show(response)}`)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not save blueprint') }
    finally { setBusy(false) }
  }
  return <>
    <div className="notice-banner local-banner"><Boxes size={16} /><span><strong>Local operations ledger.</strong> Values below are saved in this browser only. Use backend ingestion to persist your business blueprint.</span></div>
    <div className="ledger-grid">
      <section className="panel ledger-panel"><PanelHeading icon={Database} title="GST & UPI snapshot" action={<span className="local-tag">BROWSER SAVED</span>} />
        <div className="ledger-fields">
          <Field label="Taxable sales (INR)"><input type="number" min="0" value={ledger.sales} onChange={(event) => update('sales', event.target.value)} /></Field>
          <Field label="Taxable purchases (INR)"><input type="number" min="0" value={ledger.purchases} onChange={(event) => update('purchases', event.target.value)} /></Field>
          <Field label="UPI volume (INR)"><input type="number" min="0" value={ledger.upi} onChange={(event) => update('upi', event.target.value)} /></Field>
          <Field label="Order count"><input type="number" min="0" step="1" value={ledger.orders} onChange={(event) => update('orders', event.target.value)} /></Field>
        </div>
        <div className="ledger-summary"><div><span>Estimated net GST</span><strong>₹{gstDue.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</strong><small>Illustrative 18% rate · not tax advice</small></div><div><span>UPI volume</span><strong>₹{ledger.upi.toLocaleString('en-IN')}</strong><small>{ledger.orders} tracked orders</small></div></div>
      </section>
      <section className="panel blueprint-panel"><PanelHeading icon={Boxes} title="Business blueprint" action={<span className="endpoint-label">PERSISTENT MEMORY</span>} />
        <p className="panel-description">Save operating notes to the backend collection <code>ryaag_ops</code>.</p>
        <Field label="Blueprint or storefront notes"><textarea value={blueprint} onChange={(event) => setBlueprint(event.target.value)} placeholder="Describe products, order handling, ledger rules, or operational steps…" /></Field>
        <button className="button primary" style={{ marginTop: 14 }} onClick={() => void ingestBlueprint()} disabled={busy}>{busy ? <span className="spinner" /> : <Database size={15} />}{busy ? 'Saving blueprint…' : 'Save to backend memory'}</button>
        {error && <div className="inline-error" style={{ marginTop: 12 }}><X size={15} />{error}</div>}
        {message && <pre className="output" style={{ marginTop: 12 }}>{message}</pre>}
      </section>
    </div>
  </>
}

function SettingsPanel(props: {
  user: UserInfo | null; providers: Record<string, ProviderInfo>; token: string; authError: string; authBusy: boolean;
  onSignIn: (username: string, password: string) => Promise<void>;
  onRegister: (input: { first_name: string; username: string; email: string; password: string; age: number }) => Promise<void>;
  onSignOut: () => void
}) {
  return <div className="settings-grid">
    <section className="panel"><PanelHeading icon={KeyRound} title="Provider configuration" action={<span className="subtle-count">Secrets hidden</span>} />
      <p className="panel-description">Status comes directly from the authenticated backend. Secret values are never sent to or rendered by this interface.</p>
      {Object.keys(props.providers).length ? <div className="provider-list settings-provider-list">{Object.entries(props.providers).map(([name, item]) => <ProviderRow key={name} name={name} item={item} />)}</div> : <div className="empty-state"><div className="empty-icon"><KeyRound size={19} /></div><strong>{props.token ? 'Provider status unavailable' : 'Sign in to inspect configuration'}</strong><p>{props.token ? props.authError || 'The provider registry did not return status.' : 'Only configured/not-configured state and model names are shown.'}</p></div>}
      <div className="api-address"><span>Backend API</span><code>{API}</code><a href={`${API}/docs`} target="_blank" rel="noreferrer" aria-label="Open API docs"><ArrowUpRight size={15} /></a></div>
    </section>
    <section className="panel"><PanelHeading icon={ShieldCheck} title="Account & session" />
      {props.token && props.user ? <><div className="profile-card"><div className="avatar large">{props.user.first_name[0]?.toUpperCase()}</div><div><strong>{props.user.first_name}</strong><span>{props.user.email}</span><small>{prettyName(props.user.role)} account</small></div></div><p className="panel-description">This session uses a local bearer token stored in this browser.</p><button className="button danger" onClick={props.onSignOut}><LogOut size={15} /> Sign out</button></>
        : <AuthGate error={props.authError} busy={props.authBusy} onSignIn={props.onSignIn} onRegister={props.onRegister} compact />}
    </section>
  </div>
}

export default App

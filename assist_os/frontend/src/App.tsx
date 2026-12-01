import { useEffect, useMemo, useState } from 'react'
import { Brain, Boxes, Gauge, KeyRound, LogIn, Play, Search, Settings, ShieldCheck, Workflow } from 'lucide-react'

const API = 'http://127.0.0.1:8000'

type Health = {
  status: string
  version: string
  best_provider: string
  available_providers: string[]
  mounted_routers: string[]
}

type ProviderStatus = Record<string, { available?: boolean; configured?: boolean; model?: string }>

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const token = localStorage.getItem('assist_token')
  const headers = new Headers(init?.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init?.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const response = await fetch(`${API}${path}`, { ...init, headers })
  const text = await response.text()
  let data: unknown = {}
  if (text) data = JSON.parse(text)
  if (!response.ok) throw new Error(typeof data === 'object' && data && 'detail' in data ? String((data as { detail: unknown }).detail) : `HTTP ${response.status}`)
  return data as T
}

const sections = [
  { id: 'overview', label: 'Overview', icon: Gauge },
  { id: 'memory', label: 'Knowledge', icon: Brain },
  { id: 'workflows', label: 'Workflows', icon: Workflow },
  { id: 'ryaag', label: 'RYAAG Ops', icon: Boxes },
  { id: 'settings', label: 'Settings', icon: Settings },
]

function App() {
  const [section, setSection] = useState('overview')
  const [health, setHealth] = useState<Health | null>(null)
  const [providers, setProviders] = useState<ProviderStatus>({})
  const [authError, setAuthError] = useState('')
  const [token, setToken] = useState(localStorage.getItem('assist_token') || '')

  useEffect(() => {
    api<Health>('/health').then(setHealth).catch(() => setHealth(null))
  }, [])

  useEffect(() => {
    if (!token) return
    api<{ providers: ProviderStatus }>('/models/status')
      .then((data) => setProviders(data.providers))
      .catch(() => setProviders({}))
  }, [token])

  const title = useMemo(() => sections.find((item) => item.id === section)?.label || 'Overview', [section])

  async function login(username: string, password: string) {
    setAuthError('')
    try {
      const body = new URLSearchParams({ username, password })
      const data = await api<{ access_token: string }>('/auth/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body })
      localStorage.setItem('assist_token', data.access_token)
      setToken(data.access_token)
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Authentication failed')
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">A</span><span>ASSIST OS</span></div>
        <nav className="nav">
          {sections.map((item) => {
            const Icon = item.icon
            return <button key={item.id} className={`nav-button ${section === item.id ? 'active' : ''}`} onClick={() => setSection(item.id)}><Icon size={18} /><span>{item.label}</span></button>
          })}
        </nav>
        <div className="account"><ShieldCheck size={14} /> {token ? 'Authenticated' : 'Signed out'}</div>
      </aside>

      <main className="main">
        <header className="topbar">
          <h1>{title}</h1>
          <div className="actions"><span className={`status-dot ${health ? '' : 'offline'}`} />{health?.status || 'API offline'}</div>
        </header>
        <div className="content">
          {!token && section !== 'settings' && <LoginPanel onLogin={login} error={authError} />}
          {section === 'overview' && <Overview health={health} providers={providers} />}
          {section === 'memory' && token && <Knowledge />}
          {section === 'workflows' && token && <Workflows />}
          {section === 'ryaag' && token && <Ryaag />}
          {section === 'settings' && <SettingsPanel token={token} providers={providers} onLogout={() => { localStorage.removeItem('assist_token'); setToken('') }} onLogin={login} error={authError} />}
        </div>
      </main>
    </div>
  )
}

function LoginPanel({ onLogin, error }: { onLogin: (username: string, password: string) => void; error: string }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  return <div className="panel" style={{ marginBottom: 16 }}>
    <div className="panel-header"><h2><LogIn size={16} /> Authenticate</h2></div>
    <form className="grid grid-2" onSubmit={(event) => { event.preventDefault(); onLogin(username, password) }}>
      <div className="field"><label>Email or username</label><input value={username} onChange={(event) => setUsername(event.target.value)} /></div>
      <div className="field"><label>Password</label><input type="password" value={password} onChange={(event) => setPassword(event.target.value)} /></div>
      <div className="actions"><button className="button primary" type="submit">Sign in</button>{error && <span className="notice">{error}</span>}</div>
    </form>
  </div>
}

function Overview({ health, providers }: { health: Health | null; providers: ProviderStatus }) {
  const [sprint, setSprint] = useState<Record<string, unknown> | null>(null)
  useEffect(() => { api<Record<string, unknown>>('/sprint-a/status').then(setSprint).catch(() => setSprint(null)) }, [])
  const providerEntries = Object.entries(providers)
  return <>
    <div className="grid grid-4">
      <div className="panel"><div className="metric-label">API status</div><div className="metric-value">{health?.status || 'Offline'}</div></div>
      <div className="panel"><div className="metric-label">Backend</div><div className="metric-value">v{health?.version || '--'}</div></div>
      <div className="panel"><div className="metric-label">Best provider</div><div className="metric-value">{health?.best_provider || '--'}</div></div>
      <div className="panel"><div className="metric-label">Mounted routers</div><div className="metric-value">{health?.mounted_routers?.length || 0}</div></div>
    </div>
    <div className="grid grid-2" style={{ marginTop: 16 }}>
      <div className="panel"><div className="panel-header"><h2>LLM providers</h2></div><div className="provider-list">{providerEntries.map(([name, details]) => <div className="provider-row" key={name}><div><strong>{name}</strong><br/><small>{details.model || 'No model reported'}</small></div><span>{details.available || details.configured ? 'Configured' : 'Missing'}</span></div>)}</div></div>
      <div className="panel"><div className="panel-header"><h2>Sprint A</h2></div><pre className="output">{sprint ? JSON.stringify(sprint, null, 2) : 'Authentication required or Sprint status unavailable.'}</pre></div>
    </div>
  </>
}

function Knowledge() {
  const [text, setText] = useState('')
  const [source, setSource] = useState('manual')
  const [collection, setCollection] = useState('default')
  const [query, setQuery] = useState('')
  const [output, setOutput] = useState('')

  async function ingest() {
    setOutput('')
    try { setOutput(JSON.stringify(await api('/connectors/text/ingest', { method: 'POST', body: JSON.stringify({ text, source, collection }) }), null, 2)) } catch (error) { setOutput(error instanceof Error ? error.message : 'Ingest failed') }
  }
  async function search() {
    setOutput('')
    try { setOutput(JSON.stringify(await api('/memory/search', { method: 'POST', body: JSON.stringify({ collection, query, n_results: 5 }) }), null, 2)) } catch (error) { setOutput(error instanceof Error ? error.message : 'Search failed') }
  }
  return <div className="grid grid-2"><div className="panel"><div className="panel-header"><h2>Knowledge ingest</h2></div><div className="grid" style={{ gap: 12 }}><div className="field"><label>Collection</label><input value={collection} onChange={(e) => setCollection(e.target.value)} /></div><div className="field"><label>Source</label><input value={source} onChange={(e) => setSource(e.target.value)} /></div><div className="field"><label>Text</label><textarea value={text} onChange={(e) => setText(e.target.value)} /></div><div className="actions"><button className="button primary" onClick={ingest}>Ingest text</button></div></div></div><div className="panel"><div className="panel-header"><h2>Search</h2></div><div className="field"><label>Query</label><input value={query} onChange={(e) => setQuery(e.target.value)} /></div><div className="actions" style={{ marginTop: 12 }}><button className="button" onClick={search}><Search size={16} />Search memory</button></div><pre className="output" style={{ marginTop: 12 }}>{output || 'No result.'}</pre></div></div>
}

function Workflows() {
  const [goal, setGoal] = useState('')
  const [provider, setProvider] = useState('auto')
  const [command, setCommand] = useState('pwd')
  const [output, setOutput] = useState('')
  async function runSupervisor() { try { setOutput(JSON.stringify(await api('/workflows/supervisor', { method: 'POST', body: JSON.stringify({ goal, provider }) }), null, 2)) } catch (error) { setOutput(error instanceof Error ? error.message : 'Workflow failed') } }
  async function runTerminal() { try { setOutput(JSON.stringify(await api(`/workflows/terminal?command=${encodeURIComponent(command)}`, { method: 'POST' }), null, 2)) } catch (error) { setOutput(error instanceof Error ? error.message : 'Terminal check failed') } }
  return <div className="grid grid-2"><div className="panel"><div className="panel-header"><h2>Supervisor</h2></div><div className="grid" style={{ gap: 12 }}><div className="field"><label>Goal</label><textarea value={goal} onChange={(e) => setGoal(e.target.value)} /></div><div className="field"><label>Provider</label><select value={provider} onChange={(e) => setProvider(e.target.value)}><option value="auto">Automatic fallback</option><option value="ollama">Ollama</option><option value="gemini">Gemini</option><option value="groq">Groq</option><option value="openrouter">OpenRouter</option></select></div><button className="button primary" onClick={runSupervisor}><Play size={16} />Run supervisor</button></div></div><div className="panel"><div className="panel-header"><h2>Read-only terminal</h2></div><div className="field"><label>Allowlisted command</label><input value={command} onChange={(e) => setCommand(e.target.value)} /></div><button className="button" style={{ marginTop: 12 }} onClick={runTerminal}>Run check</button><pre className="output" style={{ marginTop: 12 }}>{output || 'No result.'}</pre></div></div>
}

function Ryaag() {
  const [gstSales, setGstSales] = useState(0)
  const [gstPurchases, setGstPurchases] = useState(0)
  const [upiVolume, setUpiVolume] = useState(0)
  const [orderCount, setOrderCount] = useState(0)
  const [blueprint, setBlueprint] = useState('')
  const [output, setOutput] = useState('')
  const gstDue = Math.max(gstSales * 0.18 - gstPurchases * 0.18, 0)
  async function ingestBlueprint() { try { setOutput(JSON.stringify(await api('/connectors/text/ingest', { method: 'POST', body: JSON.stringify({ text: blueprint, source: 'ryaag-blueprint', collection: 'ryaag_ops' }) }), null, 2)) } catch (error) { setOutput(error instanceof Error ? error.message : 'Ingest failed') } }
  return <div className="grid grid-2"><div className="panel"><div className="panel-header"><h2>GST / UPI ledger</h2></div><div className="grid" style={{ gap: 12 }}><div className="field"><label>Taxable sales</label><input type="number" value={gstSales} onChange={(e) => setGstSales(Number(e.target.value))} /></div><div className="field"><label>Taxable purchases</label><input type="number" value={gstPurchases} onChange={(e) => setGstPurchases(Number(e.target.value))} /></div><div className="field"><label>UPI volume</label><input type="number" value={upiVolume} onChange={(e) => setUpiVolume(Number(e.target.value))} /></div><div className="field"><label>Order count</label><input type="number" value={orderCount} onChange={(e) => setOrderCount(Number(e.target.value))} /></div><div className="provider-row"><span>Estimated GST net</span><strong>₹{gstDue.toFixed(2)}</strong></div></div></div><div className="panel"><div className="panel-header"><h2>Blueprint / storefront tasks</h2></div><div className="field"><label>Operational blueprint</label><textarea value={blueprint} onChange={(e) => setBlueprint(e.target.value)} /></div><button className="button primary" style={{ marginTop: 12 }} onClick={ingestBlueprint}>Ingest blueprint</button><pre className="output" style={{ marginTop: 12 }}>{output || `UPI volume ₹${upiVolume.toFixed(2)} · ${orderCount} orders`}</pre></div></div>
}

function SettingsPanel({ token, providers, onLogout, onLogin, error }: { token: string; providers: ProviderStatus; onLogout: () => void; onLogin: (username: string, password: string) => void; error: string }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  return <div className="grid grid-2"><div className="panel"><div className="panel-header"><h2><KeyRound size={16} /> API status</h2></div>{Object.keys(providers).length ? <div className="provider-list">{Object.entries(providers).map(([name, details]) => <div className="provider-row" key={name}><div><strong>{name}</strong><br/><small>{details.model}</small></div><span>{details.available || details.configured ? 'Configured' : 'Missing'}</span></div>)}</div> : <div className="notice">Sign in to load protected provider status.</div>}</div><div className="panel"><div className="panel-header"><h2>Account</h2></div>{token ? <button className="button danger" onClick={onLogout}>Sign out</button> : <form className="grid" style={{ gap: 12 }} onSubmit={(event) => { event.preventDefault(); onLogin(username, password) }}><div className="field"><label>Email or username</label><input value={username} onChange={(e) => setUsername(e.target.value)} /></div><div className="field"><label>Password</label><input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></div><button className="button primary" type="submit">Sign in</button>{error && <div className="notice">{error}</div>}</form>}</div></div>
}

export default App

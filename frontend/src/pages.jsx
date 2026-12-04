import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { request } from './api.js'
import { scanDetails } from './validation.js'

function FieldError({ message }) {
  return message && <span className="field-error">{message}</span>
}

export function AuthPage({ register, onLogin, expired }) {
  const navigate = useNavigate()
  const { state } = useLocation()
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const username = form.get('username').trim()
    const password = form.get('password')
    const fields = {}
    if (!username) fields.username = 'Enter your username.'
    else if (register && !/^[A-Za-z0-9_]{3,30}$/.test(username)) {
      fields.username = 'Use 3–30 letters, numbers, or underscores.'
    }
    if (!password) fields.password = 'Enter your password.'
    else if (register && (password.length < 6 || password.length > 128)) {
      fields.password = 'Use 6–128 characters.'
    }
    if (register && (!form.get('confirm') || password !== form.get('confirm'))) {
      fields.confirm = 'Enter the same password again.'
    }
    if (Object.keys(fields).length) {
      setError({ fields })
      return
    }

    setError(null)
    setBusy(true)
    try {
      const body = { username, password }
      if (register) {
        await request('/register/', { method: 'POST', body })
        navigate('/login', { replace: true, state: { registered: true } })
      } else {
        const data = await request('/token/', { method: 'POST', body })
        if (!data.access) throw new Error('The server did not return a login token.')
        onLogin(data.access)
        navigate('/', { replace: true })
      }
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel narrow-panel">
      <h1>{register ? 'Create an account' : 'Sign in'}</h1>
      {state?.registered && <p role="status">Account created. Sign in to continue.</p>}
      {expired && <p role="status">Your session expired. Sign in again.</p>}
      <form onSubmit={submit} noValidate>
        <label className="field">Username
          <input name="username" autoComplete="username" required />
          <FieldError message={error?.fields?.username} />
        </label>
        <label className="field">Password
          <input name="password" type="password" required
            autoComplete={register ? 'new-password' : 'current-password'} />
          <FieldError message={error?.fields?.password} />
        </label>
        {register && <label className="field">Confirm password
          <input name="confirm" type="password" autoComplete="new-password" required />
          <FieldError message={error?.fields?.confirm} />
        </label>}
        {error?.message && <p className="error" role="alert">{error.message}</p>}
        <button type="submit" className="button" disabled={busy}>
          {busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}
        </button>
      </form>
      <Link className="inline-link" to={register ? '/login' : '/register'}>
        {register ? 'Already have an account? Sign in' : 'New to NeuroScan? Create an account'}
      </Link>
    </section>
  )
}

export function ScanFields({ scan, errors, disabled }) {
  return <>
    <label className="field">Patient name (optional)
      <input name="patient_name" maxLength={100} disabled={disabled} defaultValue={scan?.patient_name} />
      <FieldError message={errors?.patient_name} />
    </label>
    <label className="field">Notes (optional)
      <textarea name="notes" rows={3} maxLength={1000} disabled={disabled} defaultValue={scan?.notes} />
      <FieldError message={errors?.notes} />
    </label>
  </>
}

function useData(api, path) {
  const [state, setState] = useState({})
  useEffect(() => {
    const controller = new AbortController()
    api(path, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setState({ data }) })
      .catch(error => { if (!controller.signal.aborted) setState({ error }) })
    return () => controller.abort()
  }, [api, path])
  return state
}

export function NotFound() {
  return (
    <section className="panel narrow-panel">
      <h1>Page not found</h1>
      <p>The page or scan you requested is unavailable.</p>
      <Link className="inline-link" to="/">Back to dashboard</Link>
    </section>
  )
}

function LoadState({ error }) {
  if (error?.status === 404) return <NotFound />
  if (error) return <p className="error" role="alert">{error.message}</p>
  return <p role="status">Loading…</p>
}

export function DashboardStats({ api }) {
  const { data, error } = useData(api, '/stats/')
  const { data: user } = useData(api, '/me/')
  return (
    <section className="section">
      <h2>{user ? `Welcome, ${user.username}` : 'Scan dashboard'}</h2>
      {!data ? <LoadState error={error} /> : (
        <div className="panel dashboard-stats">
          <h3>{data.total} {data.total === 1 ? 'scan' : 'scans'}</h3>
          <p>Results by predicted class</p>
          <ul className="scores">
            {Object.entries(data.by_type).map(([label, count]) => (
              <li key={label}>
                <div><span>{label}</span><strong>{count}</strong></div>
                <progress aria-label={label} value={count} max={data.total || 1} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

export function History({ api, percent }) {
  const { data: scans, error } = useData(api, '/scans/')
  return (
    <section className="panel">
      <div className="panel-heading">
        <h1>Scan history</h1>
        <Link className="button" to="/analyze">Analyze a scan</Link>
      </div>
      {!scans ? <LoadState error={error} /> : scans.length === 0 ? (
        <p className="empty">Your saved scans will appear here.</p>
      ) : (
        <ul className="history-list">
          {scans.map(scan => (
            <li key={scan.id}>
              <Link to={`/scans/${scan.id}`}>
                <img src={scan.original} alt="" loading="lazy" />
                <div><strong>{scan.patient_name || 'Unnamed scan'}</strong>
                  <span>{new Date(scan.created_at).toLocaleString()}</span>
                </div>
                <div><strong>{scan.prediction}</strong>
                  <span>{percent(scan.confidence)} confidence</span>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export function ScanPage({ api, Result, edit }) {
  const { id } = useParams()
  const path = `/scans/${id}/`
  const { data: scan, error: loadError } = useData(api, path)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const body = scanDetails(new FormData(event.currentTarget))
      await api(path, { method: 'PATCH', body })
      navigate(`/scans/${id}`)
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!window.confirm('Delete this scan from your history?')) return
    setBusy(true)
    setError(null)
    try {
      await api(path, { method: 'DELETE' })
      navigate('/history', { replace: true })
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  if (!scan || error?.status === 404) return <LoadState error={loadError || error} />
  const errorMessage = error?.message && <p className="error" role="alert">{error.message}</p>

  if (edit) return (
    <section className="panel narrow-panel">
      <h1>Edit scan details</h1>
      <form onSubmit={save}>
        <ScanFields scan={scan} errors={error?.fields} disabled={busy} />
        {errorMessage}
        <div className="scan-actions">
          <button className="button" type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save details'}</button>
          <Link to={`/scans/${id}`}>Cancel</Link>
        </div>
      </form>
    </section>
  )

  return (
    <div className="saved-scan">
      <Result result={scan} />
      <section className="panel">
        <h2>Scan details</h2>
        <dl className="scan-details">
          <dt>Patient</dt><dd>{scan.patient_name || '—'}</dd>
          <dt>Notes</dt><dd>{scan.notes || '—'}</dd>
          <dt>Date</dt><dd>{new Date(scan.created_at).toLocaleString()}</dd>
        </dl>
        {errorMessage}
        <div className="scan-actions">
          <Link className="button" to={`/scans/${id}/edit`}>Edit details</Link>
          <button type="button" className="text-button delete-button" onClick={remove} disabled={busy}>
            {busy ? 'Deleting…' : 'Delete scan'}
          </button>
          <Link to="/history">Back to history</Link>
        </div>
      </section>
    </div>
  )
}

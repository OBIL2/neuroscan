import { useCallback, useEffect, useRef, useState } from 'react'
import {
  BrowserRouter,
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useParams,
} from 'react-router-dom'
import './App.css'
import './features.css'
import { scanDetails } from './validation.js'

import { request } from './api.js'
import { AuthPage, DashboardStats, History, NotFound, ScanFields, ScanPage } from './pages.jsx'

const classes = [
  { name: 'Glioma', color: '#6753a5', description: 'A tumor that originates in glial cells.' },
  { name: 'Meningioma', color: '#a55b2e', description: 'A tumor that arises from the membranes surrounding the brain.' },
  { name: 'Pituitary Tumor', color: '#356c99', description: 'A tumor in the pituitary gland region.' },
  { name: 'No Tumor', color: '#217760', description: 'The model’s category for images classified as having no tumor.' },
]

const specs = [
  ['VGG16', 'Model architecture'],
  ['5,600', 'Training images'],
  ['1,600', 'Test images'],
  ['224 × 224', 'Input size in pixels'],
]

const workflow = [
  ['Prepare the image', 'The backend converts the image to RGB, resizes it to 224 × 224 pixels, and scales the pixel values.'],
  ['Extract features and classify', 'VGG16 extracts image features. The classifier uses those features to assign a score to each of the four classes.'],
  ['Visualize the prediction', 'Grad-CAM highlights regions that influenced the prediction. The app shows the visualization alongside the original MRI.'],
]

const percent = value => `${(value * 100).toFixed(1)}%`

function ScrollToTop() {
  const { pathname, hash } = useLocation()

  useEffect(() => {
    const target = hash ? document.getElementById(hash.slice(1)) : null

    if (target) {
      target.scrollIntoView()
    } else {
      window.scrollTo(0, 0)
    }
  }, [pathname, hash])

  return null
}

function ModelSpecs() {
  return (
    <dl className="specs" aria-label="Model specifications">
      {specs.map(([value, label]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}

function ClassCards() {
  return (
    <ul className="class-grid">
      {classes.map(item => (
        <li key={item.name} style={{ '--class-color': item.color }}>
          <h3><span className="dot" aria-hidden="true" />{item.name}</h3>
          <p>{item.description}</p>
        </li>
      ))}
    </ul>
  )
}

function Result({ result, busy }) {
  const category = classes.find(item => item.name === result?.prediction)

  return (
    <section className="panel result-panel" aria-labelledby="result-title">
      <div className="panel-heading">
        <h2 id="result-title">Analysis result</h2>
        {result && <span className="pill">Model result</span>}
      </div>

      <div aria-live="polite" aria-busy={busy}>
        {busy && <p className="empty">Analyzing the MRI…</p>}

        {!busy && !result && (
          <p className="empty">Select an MRI to see the prediction, confidence, and class scores here.</p>
        )}

        {result && (
          <>
            <div className="prediction" style={{ '--class-color': category?.color }}>
              <div>
                <span>Predicted class</span>
                <h3>{result.prediction}</h3>
              </div>
              <div>
                <span>Model confidence</span>
                <strong>{percent(result.confidence)}</strong>
              </div>
            </div>

            {result.status === 'low_confidence' && (
              <p className="notice">The model reported low confidence for this image.</p>
            )}

            {result.description && <p className="result-description">{result.description}</p>}

            <div className="scan-grid">
              <figure>
                <img src={result.original} alt="Original brain MRI" />
                <figcaption>Original MRI</figcaption>
              </figure>
              <figure>
                {result.heatmap ? (
                  <img src={result.heatmap} alt={
                    result.prediction === 'No Tumor'
                      ? 'MRI without an overlay'
                      : 'Brain MRI with Grad-CAM overlay'
                  } />
                ) : (
                  <div className="image-placeholder">
                    Heatmap unavailable
                  </div>
                )}
                <figcaption>
                  {result.heatmap && result.prediction === 'No Tumor'
                    ? 'MRI without overlay'
                    : 'Grad-CAM heatmap'}
                </figcaption>
              </figure>
            </div>

            <h3 className="scores-title">Class probabilities</h3>
            <ul className="scores">
              {classes.map(item => {
                const value = result.probabilities[item.name] ?? 0
                return (
                  <li key={item.name} style={{ '--class-color': item.color }}>
                    <div>
                      <span><i className="dot" aria-hidden="true" />{item.name}</span>
                      <strong>{percent(value)}</strong>
                    </div>
                    <progress aria-label={item.name} value={value} max="1" />
                  </li>
                )
              })}
            </ul>
          </>
        )}
      </div>
      <p className="screening-note">Screening aid only. Not a medical diagnosis.</p>
    </section>
  )
}

function Analyzer({ api }) {
  const navigate = useNavigate()
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState('')
  const [dimensions, setDimensions] = useState('')
  const [error, setError] = useState('')
  const [fields, setFields] = useState({})
  const [busy, setBusy] = useState(false)
  const input = useRef(null)
  const request = useRef(null)


  useEffect(() => {
    if (!file) return

    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  useEffect(() => () => request.current?.abort(), [])

  function selectFile(nextFile) {
    setFile(null)
    setPreview('')
    setDimensions('')
    setFields({})
    setError('')

    if (!nextFile) return

    if (!/\.(jpe?g|png|bmp|webp)$/i.test(nextFile.name)) {
      setError('Choose a JPG, PNG, BMP, or WEBP image.')
      return
    }

    if (nextFile.size === 0 || nextFile.size >= 10 * 1024 * 1024) {
      setError('Choose a non-empty image smaller than 10 MB.')
      return
    }

    setFile(nextFile)
  }

  async function analyze(event) {
    event.preventDefault()
    if (!file || !dimensions || busy) return

    setError('')
    setFields({})
    const controller = new AbortController()
    request.current = controller
    setBusy(true)

    try {
      const form = new FormData(event.currentTarget)
      const details = scanDetails(form)
      const body = new FormData()
      body.append('image', file)
      body.append('patient_name', details.patient_name)
      body.append('notes', details.notes)

      // Open the saved result by ID so it can also be reached from history.
      const scan = await api('/predict/', { method: 'POST', body, signal: controller.signal })
      if (!scan.id) throw new Error('The server did not return a saved scan.')
      navigate(`/scans/${scan.id}`)
    } catch (failure) {
      if (!controller.signal.aborted) {
        setFields(failure.fields || {})
        setError(failure.fields?.image || failure.message || '')
      }
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <section id="analyze" className="analyzer" aria-label="MRI analyzer">
      <section className="panel upload-panel" aria-labelledby="upload-title">
        <div className="panel-heading">
          <h2 id="upload-title">Upload a brain MRI</h2>
          <span className="pill">Live analysis</span>
        </div>
        <p>Choose a grayscale brain MRI image.</p>

        <form onSubmit={analyze}>
          <input
            ref={input}
            type="file"
            accept=".jpg,.jpeg,.png,.bmp,.webp"
            hidden
            onChange={event => {
              const chosen = event.currentTarget.files[0]
              if (chosen) selectFile(chosen)
              event.currentTarget.value = ''
            }}
          />

          <button
            type="button"
            className="dropzone"
            disabled={busy}
            onClick={() => input.current?.click()}
            onDragOver={event => {
              event.preventDefault()
              event.dataTransfer.dropEffect = busy ? 'none' : 'copy'
            }}
            onDrop={event => {
              event.preventDefault()
              if (!busy && event.dataTransfer.files[0]) {
                selectFile(event.dataTransfer.files[0])
              }
            }}
          >
            <span className="upload-symbol" aria-hidden="true">↑</span>
            <strong>{file ? 'Choose another image' : 'Drop an MRI or browse files'}</strong>
            <span>JPG, PNG, BMP, or WEBP · Under 10 MB</span>
          </button>

          {file && preview && (
            <div className="preview">
              <img
                src={preview}
                alt="Selected MRI preview"
                onLoad={event => {
                  const image = event.currentTarget
                  setDimensions(`${image.naturalWidth} × ${image.naturalHeight} px`)
                }}
                onError={() => {
                  selectFile(null)
                  setError('This image could not be opened. Choose another file.')
                }}
              />
              <div>
                <strong>{file.name}</strong>
                <span>{dimensions || 'Loading preview…'}</span>
                <button type="button" className="text-button" disabled={busy} onClick={() => selectFile(null)}>
                  Remove
                </button>
              </div>
            </div>
          )}

          <ScanFields errors={fields} disabled={busy} />
          {error && <p className="error" role="alert">{error}</p>}

          <button className="button" disabled={!dimensions || busy} type="submit">
            {busy ? 'Analyzing…' : 'Analyze scan'}
          </button>
        </form>
      </section>

      <Result busy={busy} />
    </section>
  )
}

function Home({ api }) {
  return (
    <>
      <section className="hero">
        <div>
          <p className="eyebrow">NeuroScan AI</p>
          <h1>Brain MRI classification</h1>
          <p className="intro">
            Upload a brain MRI to explore its predicted class, confidence scores,
            and the regions highlighted by the model.
          </p>
          <a className="button" href="#analyze">Go to MRI analyzer <span aria-hidden="true">↓</span></a>
        </div>
        <dl className="hero-summary">
          <div><dt>Architecture</dt><dd>VGG16</dd></div>
          <div><dt>Classification</dt><dd>Four MRI classes</dd></div>
          <div><dt>Visualization</dt><dd>Grad-CAM</dd></div>
        </dl>
      </section>

      <Analyzer api={api} />

      <DashboardStats api={api} />

      <section className="section">
        <h2>About NeuroScan</h2>
        <p className="section-copy">
          NeuroScan started as a deep learning project for brain MRI classification.
          We extended it into a web application that lets users upload a scan and inspect
          the model’s output. The result view brings together the original image,
          confidence scores for all four classes, and a Grad-CAM visualization.
        </p>
        <Link className="inline-link" to="/model">Explore the model and method →</Link>
      </section>

      <section className="section">
        <h2>Model at a glance</h2>
        <ModelSpecs />
      </section>

      <section className="section">
        <h2>What the model classifies</h2>
        <ClassCards />
      </section>
    </>
  )
}

function ModelPage() {
  return (
    <>
      <section className="hero model-hero">
        <div>
          <p className="eyebrow">NeuroScan AI</p>
          <h1>Model &amp; method</h1>
          <p className="intro">
            How NeuroScan turns a brain MRI into a classification result and
            a visual explanation.
          </p>
          <Link className="button" to="/">Back to MRI analyzer <span aria-hidden="true">↗</span></Link>
        </div>
      </section>

      <section className="section">
        <h2>Model specifications</h2>
        <ModelSpecs />
        <p className="section-copy">
          The project uses VGG16 transfer learning. The dataset consists of
          7,200 images across the training and test sets.
        </p>
      </section>

      <section className="section">
        <h2>From image to prediction</h2>
        <ol className="steps">
          {workflow.map(([title, description]) => (
            <li key={title}><h3>{title}</h3><p>{description}</p></li>
          ))}
        </ol>
      </section>

      <section className="section">
        <h2>Reading the result</h2>
        <p className="section-copy">
          The confidence score is the model’s score for its highest-ranked class.
          If the score falls below 60%, NeuroScan displays a low-confidence warning.
          Heatmap colors indicate where the model focused during prediction.
          They should be interpreted as an approximate visualization.
        </p>
        <ClassCards />
      </section>
    </>
  )
}

function ScanRoute({ api, edit = false }) {
  const { id } = useParams()
  return <ScanPage key={`${id}-${edit}`} api={api} Result={Result} edit={edit} />
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem('neuroscan-token'))
  const [expired, setExpired] = useState(false)

  function signIn(access) {
    sessionStorage.setItem('neuroscan-token', access)
    setToken(access)
    setExpired(false)
  }

  function signOut() {
    sessionStorage.removeItem('neuroscan-token')
    setToken(null)
  }

  // All private API calls share the same token and expiry handling.
  const api = useCallback(async (path, options) => {
    try {
      return await request(path, { ...options, token })
    } catch (error) {
      if (error.status === 401 && token === sessionStorage.getItem('neuroscan-token')) {
        signOut()
        setExpired(true)
      }
      throw error
    }
  }, [token])

  const protect = element => token ? element : <Navigate to="/login" replace />

  return (
    <BrowserRouter>
      <ScrollToTop />
      <header className="site-header">
        <nav className="shell navigation" aria-label="Main navigation">
          <Link className="brand" to="/">NeuroScan <span>AI</span></Link>
          <div className="nav-links">
            {token ? <>
              <NavLink end to="/">Dashboard</NavLink>
         
              <NavLink to="/history">History</NavLink>
              <NavLink to="/model">Model &amp; Method</NavLink>
              <button type="button" className="text-button" onClick={signOut}>Logout</button>
            </> : <NavLink to="/login">Sign in</NavLink>}
          </div>
        </nav>
      </header>

      <main className="shell main">
        <Routes>
          <Route path="/login" element={token ? <Navigate to="/" replace /> :
            <AuthPage key="login" onLogin={signIn} expired={expired} />} />
          <Route path="/register" element={token ? <Navigate to="/" replace /> :
            <AuthPage key="register" register />} />
          <Route path="/" element={protect(<Home api={api} />)} />
          <Route path="/analyze" element={<Navigate to="/#analyze" replace />} />
          <Route path="/model" element={protect(<ModelPage />)} />
          <Route path="/history" element={protect(<History api={api} percent={percent} />)} />
          <Route path="/scans/:id" element={protect(<ScanRoute api={api} />)} />
          <Route path="/scans/:id/edit" element={protect(<ScanRoute api={api} edit />)} />
          <Route path="*" element={protect(<NotFound />)} />
        </Routes>
      </main>

      <footer className="shell footer">
        <div>
          <strong>NeuroScan AI</strong>
          <p>Academic project · For educational use</p>
        </div>
        
      </footer>
    </BrowserRouter>
  )
}

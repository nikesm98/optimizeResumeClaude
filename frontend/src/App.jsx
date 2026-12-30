import { useEffect, useState } from 'react'
import { api, runJob, useAction } from './api.js'
import Application from './Application.jsx'
import { Profile, Scan } from './Profile.jsx'

export const STATUSES = ['analyzed', 'drafted', 'applied', 'interview', 'offer', 'rejected', 'withdrawn']
const PAGES = [['', 'New resume'], ['jobs', 'Applications'], ['profile', 'My profile'], ['scan', 'Scan my work'], ['settings', 'Settings']]

export function Feedback({ action }) {
  return (
    <>
      {action.busy && <p className="note" role="status">{action.busy} {action.seconds}s</p>}
      {action.error && <p className="note bad" role="alert">{action.error}</p>}
    </>
  )
}

export default function App() {
  const [route, setRoute] = useState(location.hash.slice(2))
  useEffect(() => {
    const update = () => { setRoute(location.hash.slice(2)); window.scrollTo(0, 0) }
    addEventListener('hashchange', update)
    return () => removeEventListener('hashchange', update)
  }, [])
  const [page, id] = route.split('/')
  return (
    <>
      <header>
        <strong>Resume Builder</strong>
        <nav>
          {PAGES.map(([key, label]) => (
            <a key={key} href={'#/' + key} aria-current={page === key ? 'page' : undefined}>{label}</a>
          ))}
        </nav>
      </header>
      <main>
        {page === '' && <NewResume />}
        {page === 'jobs' && (id ? <Application key={id} id={id} /> : <Applications />)}
        {page === 'profile' && <Profile />}
        {page === 'scan' && <Scan />}
        {page === 'settings' && <Settings />}
      </main>
    </>
  )
}

function NewResume() {
  const [value, setValue] = useState('')
  const action = useAction()
  const submit = (e) => {
    e.preventDefault()
    const text = value.trim()
    const isLink = /^https?:\/\/\S+$/i.test(text)
    action.run('Reading the job description and checking your fit.', async (here) => {
      const id = await runJob('POST', '/applications', isLink ? { url: text } : { text })
      if (here()) location.hash = '#/jobs/' + id
    })
  }
  return (
    <form onSubmit={submit} className="narrow">
      <h1>Build a resume for a job</h1>
      <label htmlFor="jd">Paste the job description, or a link to it</label>
      <textarea id="jd" rows={16} value={value} onChange={(e) => setValue(e.target.value)} disabled={!!action.busy} />
      <div className="row"><button className="primary" disabled={!value.trim() || !!action.busy}>Analyze job</button>
        <span className="muted">You will see the fit score and gaps before anything is written.</span></div>
      <Feedback action={action} />
    </form>
  )
}

function Applications() {
  const [rows, setRows] = useState(null)
  const action = useAction()
  const load = () => action.run('', async () => setRows(await api('GET', '/applications')))
  useEffect(() => { load() }, [])
  const change = (id, status) => action.run('', async () => {
    await api('PATCH', '/applications/' + id, { status })
    setRows(await api('GET', '/applications'))
  })
  return (
    <>
      <h1>Applications</h1>
      <Feedback action={action} />
      {rows?.length === 0 && <p>No applications yet. <a href="#/">Build your first resume</a>.</p>}
      {rows?.length > 0 && (
        <div className="scroll"><table>
          <thead><tr><th>Company</th><th>Role</th><th className="num">Fit</th><th>Date</th><th>Status</th></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.id}>
              <td><a href={'#/jobs/' + r.id}>{r.company}</a></td><td>{r.role}</td><td className="num">{r.score ?? ''}</td><td>{r.date}</td>
              <td><select aria-label={'Status of ' + r.company} value={r.status} onChange={(e) => change(r.id, e.target.value)}>
                {STATUSES.map((s) => <option key={s}>{s}</option>)}</select></td>
            </tr>))}
          </tbody>
        </table></div>
      )}
    </>
  )
}

function Settings() {
  const [form, setForm] = useState(null)
  const [saved, setSaved] = useState(false)
  const action = useAction()
  useEffect(() => { action.run('', async () => setForm(await api('GET', '/settings'))) }, [])
  if (!form) return <Feedback action={action} />
  const set = (key) => (e) => { setSaved(false); setForm({ ...form, [key]: e.target.value }) }
  const save = (e) => {
    e.preventDefault()
    const { codex_found, ...body } = form
    action.run('', async () => { setForm(await api('PUT', '/settings', body)); setSaved(true) })
  }
  return (
    <form onSubmit={save} className="narrow">
      <h1>Settings</h1>
      <fieldset><legend>Which AI writes your resume</legend>
        <label className="check"><input type="radio" name="ai" value="codex" checked={form.provider === 'codex'} onChange={set('provider')} />
          <span>Codex CLI <span className="muted">{form.codex_found ? 'Installed on this computer' : 'Not found on this computer'}</span></span></label>
        <label className="check"><input type="radio" name="ai" value="ollama" checked={form.provider === 'ollama'} onChange={set('provider')} />
          <span>Local model with Ollama <span className="muted">Free and private, usually less polished</span></span></label>
      </fieldset>
      {form.provider === 'codex' ? (
        <><label htmlFor="cm">Codex model (optional)</label>
          <input id="cm" value={form.codex_model} onChange={set('codex_model')} placeholder="Leave empty for the CLI default" />
          <p className="muted">Run <code>codex login</code> in Terminal before first use. Codex receives your job posting and profile evidence for analysis and drafting.</p></>
      ) : (
        <><label htmlFor="om">Ollama model name</label>
          <input id="om" value={form.ollama_model} onChange={set('ollama_model')} required placeholder="As shown by: ollama list" />
          <label htmlFor="ou">Ollama address</label><input id="ou" value={form.ollama_url} onChange={set('ollama_url')} /></>
      )}
      <div className="row"><button className="primary">Save settings</button>{saved && <span role="status">Saved</span>}</div>
      <Feedback action={action} />
    </form>
  )
}

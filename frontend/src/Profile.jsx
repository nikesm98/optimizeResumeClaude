import { useEffect, useState } from 'react'
import { api, runJob, useAction } from './api.js'
import { Feedback } from './App.jsx'

export const entryName = (e) => [e.title, e.org].filter(Boolean).join(', ')

function EntrySelect({ profile, value, onChange, general, ...rest }) {
  return <select value={value} onChange={(e) => onChange(e.target.value)} required {...rest}>
    <option value="">Choose a job or project</option>
    {general && <option value="general">About me (not tied to a job)</option>}
    {profile.entries.map((e) => <option key={e.id} value={e.id}>{entryName(e)}</option>)}
  </select>
}

export function Profile() {
  const [saved, setSaved] = useState(false)
  const [p, setP] = useState(null)
  const [fact, setFact] = useState({ entry: '', text: '' })
  const [skill, setSkill] = useState({ name: '', entry: '' })
  const action = useAction()
  const call = (method, path, body, after) => action.run('', async () => { setP(await api(method, '/profile' + path, body)); after?.() })
  useEffect(() => { call('GET', '') }, [])
  if (!p) return <Feedback action={action} />
  const pending = p.facts.filter((f) => f.status === 'pending')
  const groups = [{ id: 'general', title: 'About me' }, ...p.entries]
  return (
    <>
      <h1>My profile</h1>
      <p>The app may only write about approved facts. Keep them true and specific.</p>
      <Feedback action={action} />
      <form onSubmit={(e) => {
        e.preventDefault()
        call('PUT', '/identity', Object.fromEntries(new FormData(e.currentTarget)), () => setSaved(true))
      }} onChange={() => setSaved(false)}>
        <h2>Contact details</h2>
        <p className="muted">Added locally to your documents. These fields stay out of AI prompts.</p>
        {Object.entries({ name: 'Full name', email: 'Email', phone: 'Phone', location: 'Location', linkedin: 'LinkedIn (without https://)', github: 'GitHub (without https://)' }).map(([key, label]) =>
          <label key={key}>{label}<input name={key} defaultValue={p.identity[key]} required={key === 'name'} type={key === 'email' ? 'email' : 'text'} /></label>)}
        <button>Save contact details</button> {saved && <span role="status">Saved</span>}
      </form>
      {pending.length > 0 && <section className="pending"><h2>Waiting for your approval ({pending.length})</h2>
        {pending.map((f) => <Fact key={f.id} fact={f} call={call} where={entryName(p.entries.find((e) => e.id === f.entry) || { title: f.entry })} />)}</section>}
      <form onSubmit={(e) => { e.preventDefault(); call('POST', '/facts', fact, () => setFact({ ...fact, text: '' })) }}>
        <h2>Add a fact</h2>
        <label>Where it belongs<EntrySelect profile={p} general value={fact.entry} onChange={(entry) => setFact({ ...fact, entry })} /></label>
        <label>What you did, in one sentence<textarea rows={2} required minLength={5} value={fact.text} onChange={(e) => setFact({ ...fact, text: e.target.value })} /></label>
        <button className="primary">Add fact</button>
      </form>
      {groups.map((g) => { const facts = p.facts.filter((f) => f.entry === g.id && f.status === 'approved')
        return <section key={g.id}><h2>{entryName(g)}</h2>{g.dates && <p className="muted">{g.dates} · {g.stack.join(', ') || 'No technologies listed'}</p>}
          {facts.map((f) => <Fact key={f.id} fact={f} call={call} />)}</section> })}
      <NewEntry add={(body, done) => call('POST', '/entries', body, done)} />
      <section><h2>Skills</h2>
        <ul className="chips">{p.skills.map((s) => <li key={s.name}>{s.name}<button aria-label={'Remove ' + s.name} onClick={() => confirm(`Remove ${s.name} from your skills?`) && call('DELETE', '/skills/' + encodeURIComponent(s.name))}>×</button></li>)}</ul>
        <form className="row" onSubmit={(e) => { e.preventDefault(); call('POST', '/skills', skill, () => setSkill({ ...skill, name: '' })) }}>
          <input aria-label="Skill name" placeholder="Skill" required value={skill.name} onChange={(e) => setSkill({ ...skill, name: e.target.value })} />
          <EntrySelect aria-label="Where you used it" profile={p} value={skill.entry} onChange={(entry) => setSkill({ ...skill, entry })} />
          <button>Add skill</button>
        </form></section>
      <section><h2>Never claimed</h2><ul>{[...p.known_gaps.map((g) => `${g} (not used)`), ...p.do_not_claim].map((x) => <li key={x}>{x}</li>)}</ul></section>
    </>
  )
}

function Fact({ fact, call, where }) {
  const [text, setText] = useState(null)
  const path = '/facts/' + fact.id
  if (text !== null) return <div className="fact"><textarea rows={3} aria-label="Fact" value={text} onChange={(e) => setText(e.target.value)} />
    <div className="row"><button className="primary" onClick={() => call('PATCH', path, { text, status: 'approved' }, () => setText(null))}>{fact.status === 'pending' ? 'Save and approve' : 'Save'}</button>
      <button onClick={() => setText(null)}>Cancel</button></div></div>
  return <div className="fact"><p>{fact.text}{where && <span className="muted"> {where}. {fact.source}</span>}</p>
    <div className="row">{fact.status === 'pending' && <button className="primary" onClick={() => call('PATCH', path, { status: 'approved' })}>Approve</button>}
      <button onClick={() => setText(fact.text)}>Edit</button>
      <button onClick={() => (fact.status === 'pending' || confirm('Delete this fact?')) && call('DELETE', path)}>{fact.status === 'pending' ? 'Reject' : 'Delete'}</button></div></div>
}

function NewEntry({ add }) {
  const empty = { type: 'project', title: '', org: '', subtitle: '', location: '', dates: '', stack: '' }
  const [e, setE] = useState(empty)
  const input = (key, label, more) => <label>{label}<input value={e[key]} onChange={(ev) => setE({ ...e, [key]: ev.target.value })} {...more} /></label>
  return <details><summary>Add a job or project</summary>
    <form onSubmit={(ev) => { ev.preventDefault(); add({ ...e, stack: e.stack.split(',').map((x) => x.trim()).filter(Boolean) }, () => setE(empty)) }}>
      <label>Type<select value={e.type} onChange={(ev) => setE({ ...e, type: ev.target.value })}><option value="project">Project</option><option value="job">Job</option><option value="internship">Internship</option><option value="student">Student role</option></select></label>
      {input('title', e.type === 'project' ? 'Project name' : 'Job title', { required: true, minLength: 2 })}
      {e.type === 'project' ? input('subtitle', 'What it is, in a few words') : <>{input('org', 'Company', { required: true })}{input('location', 'Location')}</>}
      {input('dates', 'Dates', { required: true, placeholder: 'May 2026 - Jul 2026' })}{input('stack', 'Technologies, separated by commas')}
      <button className="primary">Add</button>
    </form></details>
}

export function Scan() {
  const [p, setP] = useState(null)
  const [folder, setFolder] = useState('')
  const [entry, setEntry] = useState('')
  const [found, setFound] = useState(null)
  const [result, setResult] = useState(null)
  const action = useAction()
  useEffect(() => { action.run('', async () => setP(await api('GET', '/profile'))) }, [])
  const read = (author) => action.run('Reading the Git history.', async () => { setResult(null); setFound(await api('POST', '/scan/preview', { folder, author })) })
  const send = () => action.run('Looking for facts worth adding.', async (here) => { const r = await runJob('POST', '/scan/suggest', { text: found.text, entry }); if (here()) setResult(r) })
  if (!p) return <Feedback action={action} />
  return (
    <div className="narrow">
      <h1>Scan my work</h1>
      <p>Point the app at a Git project you worked on. It reads your commit messages, file types, dependencies and the README, not your source code.</p>
      <form onSubmit={(e) => { e.preventDefault(); read('') }}>
        <label>Project folder<input required value={folder} onChange={(e) => { setFolder(e.target.value); setFound(null) }} placeholder="C:\Users\you\projects\my-app" /></label>
        <button className="primary" disabled={!!action.busy}>Read project</button>
      </form>
      {found && <>
        <label>Which author is you?<select value={found.author} onChange={(e) => e.target.value && read(e.target.value)}><option value="">Choose your email</option>
          {found.authors.map((a) => <option key={a.email} value={a.email}>{a.email} ({a.commits} commits)</option>)}</select></label>
        {found.text && <>
          <label>This text will be sent to the AI. Remove anything private.<textarea rows={14} value={found.text} onChange={(e) => setFound({ ...found, text: e.target.value })} /></label>
          <p className="note">For company code, make sure your employer allows this before you send it.</p>
          <label>This work belongs to<EntrySelect profile={p} value={entry} onChange={setEntry} /></label>
          <button className="primary" disabled={!entry || !!action.busy} onClick={send}>Send and suggest facts</button></>}
      </>}
      <Feedback action={action} />
      {result && <p className="note" role="status">{result.added === 0 ? 'Nothing new was found.' : <>{result.added} suggestions are waiting in <a href="#/profile">My profile</a>.</>}
        {result.skills.length > 0 && ` Skills you may want to add yourself: ${result.skills.join(', ')}.`}</p>}
    </div>
  )
}

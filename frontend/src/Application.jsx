import { useEffect, useState } from 'react'
import { api, runJob, useAction } from './api.js'
import { Feedback, STATUSES } from './App.jsx'

const FIT = { have: 'You have it', partial: 'Partly', gap: 'Gap' }
const PARTS = [['technical', 'Technical skills'], ['experience', 'Experience'], ['working_style', 'Working style'], ['career', 'Career goals']]
const verdict = (n) => (n >= 75 ? 'Strong fit' : n >= 60 ? 'Good fit' : n >= 45 ? 'Moderate fit' : 'Weak fit')

export default function Application({ id }) {
  const [app, setApp] = useState(null)
  const [tab, setTab] = useState('fit')
  const [letter, setLetter] = useState(true)
  const [version, setVersion] = useState(0)
  const action = useAction()
  const reload = async () => { const data = await api('GET', '/applications/' + id); setApp(data); setVersion((n) => n + 1); return data }
  useEffect(() => { action.run('', async () => { const a = await reload(); if (a.files.includes('cv.pdf')) setTab('cv.pdf') }) }, [])
  if (!app) return <Feedback action={action} />

  const has = (name) => app.files.includes(name)
  const work = (label, method, path, body, next) => action.run(label, async (here) => {
    await runJob(method, `/applications/${id}${path}`, body)
    if (here()) { const data = await reload(); setTab(data.pdf_error && next === 'cv.pdf' ? 'edit' : next) }
  })
  const patch = (body) => action.run('', async () => setApp(await api('PATCH', '/applications/' + id, body)))
  const tabs = [['fit', 'Fit'], has('cv.pdf') && ['cv.pdf', 'Resume'], has('letter.pdf') && ['letter.pdf', 'Cover letter'],
    app.draft && ['edit', 'Edit'], app.draft && ['checks', 'Checks'], ['posting', 'Job description']].filter(Boolean)
  const errors = (app.issues || []).filter((i) => i.level === 'error').length

  return (
    <>
      <div className="head">
        <div><h1>{app.role}</h1><p className="muted">{[app.company, app.location, app.deadline && 'Apply by ' + app.deadline].filter(Boolean).join(' · ')}</p></div>
        <label>Status <select value={app.status} onChange={(e) => patch({ status: e.target.value })}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></label>
      </div>
      {app.posting.suspicious?.length > 0 && (
        <div className="note bad"><strong>This posting contains text that tries to give instructions to an AI.</strong> Check that it is genuine before applying.
          <ul>{app.posting.suspicious.slice(0, 5).map((s, i) => <li key={i}>{typeof s === 'string' ? s : s.excerpt || s.text || JSON.stringify(s)}</li>)}</ul></div>
      )}
      <div className="row">
        {app.analysis
          ? <button className={app.draft ? '' : 'primary'} disabled={!!action.busy} onClick={() => {
              if (!app.draft || confirm('This replaces the current resume, including your edits. Continue?')) work('Writing and checking your resume. This can take a few minutes.', 'POST', '/draft', { letter }, 'cv.pdf')
            }}>{app.draft ? 'Write it again' : 'Write my resume'}</button>
          : <button className="primary" disabled={!!action.busy} onClick={() => work('Checking your fit.', 'POST', '/analyze', undefined, 'fit')}>Analyze this job</button>}
        {app.analysis && <label className="check"><input type="checkbox" checked={letter} onChange={(e) => setLetter(e.target.checked)} /> Include a cover letter</label>}
        {has('cv.pdf') && <a className="button" href={`/api/applications/${id}/files/cv.pdf?download=true`}>Download resume</a>}
        {has('letter.pdf') && <a className="button" href={`/api/applications/${id}/files/letter.pdf?download=true`}>Download cover letter</a>}
      </div>
      <Feedback action={action} />
      {app.pdf_error && <p className="note" role="status">Draft saved. {app.pdf_error} PDF checks are pending. After fixing this, save from Edit to retry without another AI request.</p>}
      <div className="tabs" role="tablist">{tabs.map(([key, label]) => (
        <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{label}{key === 'checks' && errors > 0 && ` (${errors})`}</button>))}</div>

      {tab === 'fit' && <Fit app={app} busy={!!action.busy} again={() => work('Checking your fit.', 'POST', '/analyze', undefined, 'fit')} />}
      {tab.endsWith('.pdf') && <iframe className="pdf" title={tab === 'cv.pdf' ? 'Resume' : 'Cover letter'} src={`/api/applications/${id}/files/${tab}?v=${version}`} />}
      {tab === 'edit' && <Editor key={version} app={app} busy={!!action.busy} save={(d) => work('Rebuilding the PDFs.', 'PUT', '/draft', d, 'cv.pdf')} />}
      {tab === 'checks' && <Checks app={app} />}
      {tab === 'posting' && <><pre className="posting">{app.posting.text}</pre></>}
      <Notes key={'n' + id} value={app.notes} save={(notes) => patch({ notes })} />
    </>
  )
}

function Fit({ app, again, busy }) {
  const a = app.analysis
  if (!a) return <p>{app.score != null && <>Your earlier score was <strong>{app.score}</strong>. </>}This job came from your old project. Analyze it to see the details here.</p>
  const list = (title, items) => items.length > 0 && <section><h2>{title}</h2><ul>{items.map((x, i) => <li key={i}>{x}</li>)}</ul></section>
  return (
    <>
      <p className="score"><strong>{a.score}</strong> {verdict(a.score)}</p>
      <p>{a.summary}</p>
      {a.dealbreakers.length > 0 && <div className="note bad"><strong>Possible blockers</strong><ul>{a.dealbreakers.map((x, i) => <li key={i}>{x}</li>)}</ul></div>}
      <div className="scroll"><table><tbody>{PARTS.map(([k, label]) => <tr key={k}><th scope="row">{label}</th><td className="num">{a[k].score}</td><td>{a[k].note}</td></tr>)}</tbody></table></div>
      <div className="two">{list('Strengths', a.strengths)}{list('Gaps', a.gaps)}</div>
      {a.questions.length > 0 && <section><h2>Questions for you</h2><ul>{a.questions.map((x, i) => <li key={i}>{x}</li>)}</ul>
        <p className="muted">Add the answers as facts in <a href="#/profile">My profile</a>, then check the fit again.</p></section>}
      <h2>Keywords</h2>
      <div className="scroll"><table>
        <thead><tr><th>Keyword</th><th>Priority</th><th>Your profile</th><th>Note</th></tr></thead>
        <tbody>{a.keywords.map((k, i) => <tr key={i}><td>{k.term}</td><td>{k.priority}</td><td><span className={'tag ' + k.status}>{FIT[k.status]}</span></td><td>{k.note}</td></tr>)}</tbody>
      </table></div>
      <button disabled={busy} onClick={again}>Check the fit again</button>
    </>
  )
}

function Checks({ app }) {
  const label = { error: 'Fix', warning: 'Check', long: 'Long line' }
  return (
    <>
      <h2>Resume and letter</h2>
      {app.issues.length === 0 ? <p>No problems found. Every number and named tool traces back to your approved facts.</p>
        : <ul className="plain">{app.issues.map((i, n) => <li key={n}><span className={'tag ' + (i.level === 'error' ? 'gap' : 'partial')}>{label[i.level]}</span> <strong>{i.where}</strong> {i.message}</li>)}</ul>}
      <p className="muted">These checks cover numbers, named tools, sources, page length and ATS text. Still read both documents yourself before sending.</p>
      {app.notes_auto?.length > 0 && <><h2>Changed automatically</h2><ul>{app.notes_auto.map((n, i) => <li key={i}>{n}</li>)}</ul></>}
      <h2>{app.pdf_error ? "Keyword coverage pending PDF export" : "Keywords in the resume"}</h2>
      <div className="scroll"><table><thead><tr><th>Keyword</th><th>Priority</th><th>In resume</th><th>Your profile</th></tr></thead>
        <tbody>{app.coverage.map((c, i) => <tr key={i}><td>{c.term}</td><td>{c.priority}</td><td>{c.in_cv ? 'Yes' : 'No'}</td><td>{FIT[c.status]}</td></tr>)}</tbody></table></div>
    </>
  )
}

function Editor({ app, save, busy }) {
  const [d, setD] = useState(() => structuredClone(app.draft))
  const edit = (change) => setD((old) => { const next = structuredClone(old); change(next); return next })
  const issues = (where) => app.issues.filter((i) => i.where === where).map((i, n) => <p key={n} className={i.level === 'error' ? 'hint bad' : 'hint'}>{i.message}</p>)
  const names = Object.fromEntries((app.entry_names || []).map((e) => [e.id, e.name]))
  const list = (text) => text.split(',').map((x) => x.trim()).filter(Boolean)
  const field = (label, value, set, where, rows = 3) => <div><label>{label}<textarea rows={rows} value={value} onChange={(e) => set(e.target.value)} /></label>{issues(where)}</div>
  return (
    <form onSubmit={(e) => { e.preventDefault(); save(d) }}>
      {field('Headline', d.headline, (v) => edit((x) => { x.headline = v }), 'headline', 1)}
      {field('Summary', d.summary, (v) => edit((x) => { x.summary = v }), 'summary', 4)}
      {d.entries.map((entry, e) => (
        <section key={entry.entry_id}><h2>{names[entry.entry_id] || entry.entry_id}</h2>
          {entry.bullets.map((b, i) => (
            <div key={i} className="bullet">
              <div><textarea rows={2} aria-label={`Line ${i + 1}`} value={b.text} onChange={(ev) => edit((x) => { x.entries[e].bullets[i].text = ev.target.value })} />{issues(`${entry.entry_id}.${i}`)}</div>
              <button type="button" disabled={i === 0} aria-label={`Move line ${i + 1} up`} onClick={() => edit((x) => { const r = x.entries[e].bullets; [r[i - 1], r[i]] = [r[i], r[i - 1]] })}>Up</button>
              <button type="button" aria-label={`Delete line ${i + 1}`} onClick={() => edit((x) => { x.entries[e].bullets.splice(i, 1) })}>Delete</button>
            </div>))}
          <label>Technologies<input defaultValue={entry.tech.join(', ')} onChange={(ev) => edit((x) => { x.entries[e].tech = list(ev.target.value) })} /></label>{issues(entry.entry_id + '.tech')}
        </section>))}
      <section><h2>Skills</h2>{d.skills.map((g, i) => <label key={i}>{g.label}<input defaultValue={g.items.join(', ')} onChange={(ev) => edit((x) => { x.skills[i].items = list(ev.target.value) })} /></label>)}{issues('skills')}</section>
      {d.letter && <section><h2>Cover letter</h2>
        {field('Opening', d.letter.opening, (v) => edit((x) => { x.letter.opening = v }), 'letter.opening')}
        {field('Motivation', d.letter.motivation, (v) => edit((x) => { x.letter.motivation = v }), 'letter.motivation', 5)}
        {d.letter.bullets.map((b, i) => <div key={i}>{field(b.label, b.text, (v) => edit((x) => { x.letter.bullets[i].text = v }), `letter.bullets.${i}`, 2)}</div>)}
        {field('Gaps', d.letter.gaps, (v) => edit((x) => { x.letter.gaps = v }), 'letter.gaps', 4)}
        {field('Closing', d.letter.closing, (v) => edit((x) => { x.letter.closing = v }), 'letter.closing', 2)}
      </section>}
      <div className="row sticky"><button className="primary" disabled={busy}>Save and rebuild</button><span className="muted">Your rewrites also teach the app your style.</span></div>
    </form>
  )
}

function Notes({ value, save }) {
  const [text, setText] = useState(value || '')
  return <section><label>Notes<textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} /></label>
    {text !== (value || '') && <button onClick={() => save(text)}>Save notes</button>}</section>
}

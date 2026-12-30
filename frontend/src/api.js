import { useEffect, useRef, useState } from 'react'

export async function api(method, path, body) {
  let res
  try {
    res = await fetch('/api' + path, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-Resume-App': '1' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new Error('The app is not running. Start it again with start.command on Mac or start.bat on Windows.')
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Check what you entered and try again.')
  }
  return data
}

// Slow work runs as a background job on the server; wait for its result.
export async function runJob(method, path, body) {
  const { job } = await api(method, path, body)
  for (;;) {
    await new Promise((done) => setTimeout(done, 1200))
    const state = await api('GET', '/jobs/' + job)
    if (state.state === 'done') return state.result
    if (state.state === 'failed') throw new Error(state.error)
  }
}

// One action at a time: tracks what is running, for how long, and the last error.
export function useAction() {
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [seconds, setSeconds] = useState(0)
  const mounted = useRef(true)
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => {
    if (!busy) return
    setSeconds(0)
    const timer = setInterval(() => setSeconds((n) => n + 1), 1000)
    return () => clearInterval(timer)
  }, [busy])
  const run = async (label, work) => {
    setBusy(label)
    setError('')
    try {
      return await work(() => mounted.current)
    } catch (e) {
      if (mounted.current) setError(e.message)
    } finally {
      if (mounted.current) setBusy('')
    }
  }
  return { busy, error, seconds, run }
}

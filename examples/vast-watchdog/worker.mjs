import { monitor } from './heartbeat.mjs'

// Scheduled only. No HTTP entry point, provisioning API or volume operations.
const validId = id => Number.isSafeInteger(id) && id > 0

export function vast(key, send = fetch) {
  async function call(method, path) {
    if (!key) throw Error()
    const response = await send('https://console.vast.ai/api' + path, {
      method, redirect: 'manual', signal: AbortSignal.timeout(8000),
      headers: { Authorization: 'Bearer ' + key },
    })
    if (!response.ok || (method === 'GET' &&
        (response.status !== 200 || response.headers.has('Link') || response.headers.has('Content-Range'))))
      throw Error()
    const body = await response.json()
    if (body.success !== true) throw Error()
    return body
  }
  return {
    async inventory() {
      const started = Date.now()
      const query = new URLSearchParams({select_cols: '["id","label"]'})
      const seen = new Set(), rows = []
      let total
      for (let page = 0; page < 8; page++) {
        const data = await call('GET', '/v1/instances/?' + query)
        if (Date.now() - started > 40000) throw Error()
        total ??= data.total_instances
        if (!Number.isSafeInteger(total) || total < 0 || data.total_instances !== total ||
            !Array.isArray(data.instances) || data.instances_found !== data.instances.length) throw Error()
        rows.push(...data.instances)
        const token = data.next_token
        if (token === null && rows.length === total) return rows
        if (!token || typeof token !== 'string' || seen.has(token) ||
            !data.instances.length || rows.length >= total) throw Error()
        seen.add(token)
        query.set('after_token', token)
      }
      throw Error()
    },
    async destroy(id) {
      if (!validId(id)) throw Error()
      await call('DELETE', '/v0/instances/' + id + '/')
    },
  }
}

function fixture(db) {
  return {
    async inventory() { return (await db.prepare('SELECT * FROM fixture').all()).results },
    async destroy(id) {
      const result = await db.prepare('DELETE FROM fixture WHERE id=?').bind(id).run()
      if (result.meta.changes !== 1) throw Error()
    },
  }
}

export async function tick(env, now = Math.floor(Date.now()/1000), send = fetch) {
  const db = env.DB
  const row = await db.prepare('SELECT * FROM lease WHERE slot=1').first()
  if (!row || row.state === 'instance_absent') return
  const {mode, label, receipt, deadline, armed} = row
  if (!validId(now) || mode !== env.MODE || !['fixture','observe','destroy'].includes(mode) ||
      typeof label !== 'string' || !/^v1-[a-f0-9]{32}$/.test(label) ||
      !validId(armed) || !validId(deadline) || armed > now ||
      deadline < armed+60 || deadline > armed+900 ||
      (receipt !== null && !validId(receipt))) throw Error('Invalid watchdog intent')

  // Compare-and-swap before any destructive action, including after a slow list.
  async function save(state, extra = '') {
    const result = await db.prepare(
      'UPDATE lease SET state=?,checked=?,revision=revision+1' + extra +
      ' WHERE slot=1 AND revision=? AND receipt IS ? AND checked IS NOT DISTINCT FROM ? RETURNING revision'
    ).bind(state, now, row.revision, receipt, row.checked).first()
    if (result?.revision !== row.revision + 1) throw Error('Concurrent watchdog tick')
    row.revision++
    row.checked = now
    return state
  }
  if (row.checked !== null && now <= row.checked) return
  // Give an in-flight request a full tick to persist its acknowledgement.
  if (row.state === 'deleting' && now - row.attempted < 90) return
  const api = mode === 'fixture' ? fixture(env.PROVIDER ?? db) : vast(env.VAST_API_KEY, send)
  let matches
  try {
    const rows = await api.inventory()
    const ids = new Set()
    for (const item of rows) {
      if (!validId(item.id) || ids.has(item.id) ||
          !(item.label === null || typeof item.label === 'string')) throw Error()
      ids.add(item.id)
    }
    matches = rows.filter(item => item.label === label || item.id === receipt)
  } catch {
    return save('inventory_error', ',absent=NULL')
  }
  if (receipt === null) return save(matches.length ? 'missing_receipt' : now >= deadline ? 'unresolved' : 'ready')
  if (!matches.length) {
    if (row.acknowledged === null) return save('unconfirmed_absence')
    if (row.absent === null) return save('checking_absence', ',absent=' + now)
    if (now - row.absent >= 60) return save('instance_absent')
    return save('checking_absence')
  }
  if (matches.length !== 1 || matches[0].id !== receipt || matches[0].label !== label)
    return save('identity_conflict', ',absent=NULL')
  if (now < deadline) return save('watching', ',absent=NULL')
  if (mode === 'observe') return save('would_destroy')
  await save('deleting', ',absent=NULL,attempted=' + now)
  try {
    await api.destroy(receipt)
  } catch {
    return save('delete_uncertain')
  }
  return save('acknowledged', ',acknowledged=' + now)
}

async function check(event, env) {
  const state = await tick(env)
  // A scheduled invocation is the only source of readiness. Never gate cleanup on it.
  if (!state && env.MODE === 'fixture' && event.cron === '* * * * *') {
    const scheduled = Math.floor(event.scheduledTime / 1000)
    if (!validId(scheduled)) throw Error('Missing scheduled time')
    const pulse = await env.DB.prepare(
      'INSERT OR IGNORE INTO pulse(scheduled,seen) SELECT ?,unixepoch() ' +
      'WHERE NOT EXISTS(SELECT 1 FROM lease) AND NOT EXISTS(SELECT 1 FROM fixture)'
    ).bind(scheduled).run()
    if (pulse.meta.changes === 1) return 'pulse'
    const lease = await env.DB.prepare('SELECT state FROM lease WHERE slot=1').first()
    if (lease?.state === 'instance_absent') return lease.state
    if (!lease && await env.DB.prepare('SELECT 1 FROM pulse WHERE scheduled=?').bind(scheduled).first())
      return 'duplicate_pulse'
  }
  if (state && !['ready','watching','acknowledged','checking_absence','instance_absent'].includes(state))
    throw Error('Watchdog needs attention: ' + state)
  if (env.ALERTS === 'healthchecks' && ['acknowledged','checking_absence'].includes(state)) {
    const row = await env.DB.prepare('SELECT checked,deadline FROM lease WHERE slot=1').first()
    if (!row || row.checked > row.deadline + 240) throw Error('Cleanup still unresolved')
  }
  return state
}

export default {
  async scheduled(event, env) {
    if (env.ALERTS === 'healthchecks') {
      return monitor(event, env, () => check(event, env))
    }
    await check(event, env)
  },
}

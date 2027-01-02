// Only the dedicated alert drill uses this transport. Never include a lease or diagnostic payload.
export async function ping(url, ok, send = fetch) {
  if (typeof url !== 'string' ||
      !/^https:\/\/hc-ping\.com\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(url))
    throw Error('Invalid Healthchecks secret')
  try {
    const response = await send(ok ? url : url + '/fail', {
      method:'POST', redirect:'manual', signal:AbortSignal.timeout(5000),
    })
    if (response.status === 200 && (await response.text()).trim() === 'OK') return
  } catch {
    // Network exceptions can contain the secret URL.
  }
  throw Error('Healthchecks delivery failed')
}

export async function monitor(event, env, run, send = fetch, clock = Date.now) {
  async function notify(healthy) {
    await ping(env.HC_PING_URL, healthy, send)
    if (env.DB && Number.isSafeInteger(event.scheduledTime)) {
      await env.DB.prepare(
        'INSERT OR IGNORE INTO alert_delivery VALUES(?,unixepoch(),?)'
      ).bind(Math.floor(event.scheduledTime/1000), Number(healthy)).run()
    }
  }
  let state
  try {
    state = await run()
  } catch {
    await notify(false)
    throw Error('Watchdog check failed')
  }
  if (state === 'duplicate_pulse') return
  const age = clock() - event.scheduledTime
  const healthy = event.cron === '* * * * *' && Number.isSafeInteger(event.scheduledTime) &&
    age >= 0 && age <= 45000 && ['pulse','watching','checking_absence','acknowledged','instance_absent'].includes(state)
  await notify(healthy)
  if (!healthy) throw Error('Watchdog heartbeat overdue or unresolved')
}

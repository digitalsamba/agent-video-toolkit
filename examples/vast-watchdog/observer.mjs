// Private scheduled observer. Only the trusted reader knows how to contact Vast.
function requireValid(value) {
  if (!value) throw new Error('Review required')
}
const id = n => Number.isSafeInteger(n) && n > 0
function keys(x, expected) {
  requireValid(x && Object.keys(x).sort().join(' ') === expected)
}
function event(e, created) {
  keys(e, 'account at contract created key seq user_agent')
  requireValid(e.created === created && id(e.seq) && id(e.account) && id(e.contract)
    && Number.isFinite(e.at) && e.at > 0 && (id(e.key) || (!created && e.key === null)))
}
export function validate(x, pin, challenge, before, now) {
  keys(x, 'challenge evidence finished pin started')
  requireValid(x.pin === pin && x.challenge === challenge && id(x.started) && id(x.finished)
    && before - 5000 <= x.started && x.started <= x.finished && x.finished <= now + 5000
    && x.finished - x.started <= 30000 && now - x.finished <= 8000 && now >= before && now - before <= 35000)
  keys(x.evidence, 'creation deletion label')
  const {creation:c, deletion:d, label} = x.evidence
  event(c, true)
  requireValid(typeof c.user_agent === 'string' && /^studio-v1\/1 dispatch-[0-9a-f]{32}$/.test(c.user_agent)
    && c.at * 1000 <= x.started - 60000)
  if (d === null) {
    requireValid(typeof label === 'string' && /^v1-[0-9a-f]{32}$/.test(label))
  } else {
    event(d, false)
    requireValid(label === null && d.account === c.account && d.contract === c.contract
      && d.seq > c.seq && d.at >= c.at && d.at * 1000 <= x.started && d.user_agent === null)
  }
}

// Re-read all persisted samples. A conflict or failed read invalidates the whole run.
export function report(rows, pin, now, receipt) {
  try {
    requireValid(id(now) && typeof pin === 'string' && /^[0-9a-f]{64}$/.test(pin) && rows.length > 0 && rows.length <= 20)
    let first, previous
    const seen = new Set()
    for (const row of rows) {
      const x = JSON.parse(row.sample)
      requireValid(row.pin === pin && id(row.tick) && id(row.recorded)
        && row.tick <= x.started + 5000 && x.finished <= row.tick + 60000
        && Math.abs(row.recorded * 1000 - x.finished) <= 10000
        && typeof x.challenge === 'string' && /^[a-f0-9]{32}$/.test(x.challenge) && !seen.has(x.challenge))
      validate(x, pin, x.challenge, x.started, x.finished)
      seen.add(x.challenge)
      first ??= x
      requireValid(JSON.stringify(x.evidence) === JSON.stringify(first.evidence))
      if (previous) requireValid(previous.finished < x.started && previous.tick < row.tick && row.tick - previous.tick <= 70000)
      previous = {...x, tick:row.tick}
    }
    requireValid(now >= previous.finished - 5000 && now <= previous.finished + 120000)
    if (previous.started - first.finished < 60000) return 'waiting'
    if (receipt !== undefined) requireValid(receipt === String(first.evidence.creation.contract))
    return first.evidence.deletion ? 'historical' : 'candidate'
  } catch {
    return 'review'
  }
}

export default {
  async scheduled(controller, {DB, READER, PIN}) {
    controller.noRetry()
    try {
      requireValid(typeof PIN === 'string' && /^[a-f0-9]{64}$/.test(PIN))
      const tick = controller.scheduledTime
      const before = Date.now()
      // Reserve before I/O. A crash leaves a permanent review marker.
      const claim = await DB.prepare(
        'INSERT INTO samples(pin,tick) SELECT ?,? WHERE (SELECT count(*) FROM samples) < 20 RETURNING id'
      ).bind(PIN,tick).first()
      requireValid(id(claim?.id))
      let sample = null
      try {
        requireValid(id(tick) && before >= tick && before - tick <= 20000)
        const challenge = crypto.randomUUID().replaceAll('-', '')
        const response = await READER.fetch('https://reader.invalid/v1/sample', {
          method:'GET', redirect:'manual', headers:{'X-Challenge':challenge},
          signal:AbortSignal.timeout(35000),
        })
        requireValid(response.status === 200 && !response.redirected)
        const x = await response.json()
        validate(x, PIN, challenge, before, Date.now())
        sample = JSON.stringify(x)
      } catch {
        // Persist a failure marker without recording response data or exception details.
      }
      requireValid(sample)
      const saved = await DB.prepare(
        'UPDATE samples SET sample=?, recorded=unixepoch() WHERE id=? AND sample IS NULL RETURNING id'
      ).bind(sample,claim.id).first()
      requireValid(saved?.id === claim.id)
      const {results} = await DB.prepare('SELECT * FROM samples ORDER BY id LIMIT 21').all()
      requireValid(report(results, PIN, Date.now()) !== 'review')
    } catch {
      throw new Error('Observer requires private review')
    }
  },
}

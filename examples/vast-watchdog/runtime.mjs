// Run from this directory with Miniflare 5 available. All outbound requests are intercepted.
import { Miniflare, convertV4MiniflareOptions } from 'miniflare'
import fs from 'node:fs'
import assert from 'node:assert/strict'

for (const variant of ['fixture', 'destroy', 'alert']) {
  const mode = variant === 'alert' ? 'fixture' : variant
  const alert = variant === 'alert' ? {ALERTS:'healthchecks',
    HC_PING_URL:'https://hc-ping.com/00000000-0000-0000-0000-000000000000'} : {}
  let rows
  const calls = []
  const mf = new Miniflare(convertV4MiniflareOptions({
    modules: ['worker.mjs','heartbeat.mjs'].map(path=>({type:'ESModule',path})), compatibilityDate: '2026-12-01',
    bindings: { ...alert, MODE: mode, VAST_API_KEY: 'synthetic' }, d1Databases: ['DB'],
    outboundService: async req => {
      calls.push(req.method)
      if (req.method === 'POST') {
        assert.equal(req.url,alert.HC_PING_URL)
        assert.equal(await req.text(),'')
        return new Response('OK')
      }
      if (req.method === 'DELETE') rows = []
      return Response.json({ success: true, instances: rows, instances_found: rows.length,
        total_instances: rows.length, next_token: null })
    },
  }))
  try {
    const db = await mf.getD1Database('DB')
    for (const sql of fs.readFileSync('schema.sql','utf8').split(/\n(?=CREATE )/)) {
      if (sql.startsWith('CREATE')) await db.prepare(sql).run()
    }
    const worker = await mf.getWorker()
    if (mode === 'fixture') {
      await db.prepare('INSERT INTO pulse VALUES(unixepoch()-60,unixepoch()-60)').run()
      const event = {cron:'* * * * *', scheduledTime: Date.now()}
      await worker.scheduled(event)
      await worker.scheduled(event)
      assert.equal((await db.prepare('SELECT ready FROM readiness').first()).ready, 1)
    }
    const drill = fs.readFileSync('drill.sql','utf8')
      .replaceAll("'fixture'", "'" + mode + "'")
      .replace('unixepoch(),unixepoch()+120','unixepoch()-130,unixepoch()-10')
    for (const sql of drill.split(';')) if (sql.trim()) await db.prepare(sql).run()
    rows = (await db.prepare('SELECT receipt AS id,label FROM lease').all()).results
    await worker.scheduled({cron:'* * * * *', scheduledTime: Date.now()})
    const result = await db.prepare('SELECT state FROM lease').first()
    assert.equal(result.state, 'acknowledged')
    const report = await db.prepare('SELECT count(*) AS n FROM alert_delivery WHERE healthy=1').first()
    assert.equal(report.n > 0, variant === 'alert')
    assert.deepEqual(calls, variant === 'alert' ? ['POST','POST'] : mode === 'fixture' ? [] : ['GET','DELETE'])
    console.log(variant, 'passed', calls)
  } finally {
    await mf.dispose()
  }
}

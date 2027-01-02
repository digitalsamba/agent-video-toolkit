// Run from this directory with Miniflare 5 available. All outbound requests are intercepted.
import { Miniflare, convertV4MiniflareOptions } from 'miniflare'
import fs from 'node:fs'
import assert from 'node:assert/strict'

for (const mode of ['fixture', 'destroy']) {
  let rows
  const calls = []
  const mf = new Miniflare(convertV4MiniflareOptions({
    modules: true, scriptPath: 'worker.mjs', compatibilityDate: '2026-12-01',
    bindings: { MODE: mode, VAST_API_KEY: 'synthetic' }, d1Databases: ['DB'],
    outboundService: async req => {
      calls.push(req.method)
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
      await worker.scheduled({cron:'* * * * *', scheduledTime: Date.now()})
      assert.equal((await db.prepare('SELECT ready FROM readiness').first()).ready, 1)
    }
    const drill = fs.readFileSync('drill.sql','utf8')
      .replaceAll("'fixture'", "'" + mode + "'")
      .replace('unixepoch(),unixepoch()+120','unixepoch()-130,unixepoch()-10')
    for (const sql of drill.split(';')) if (sql.trim()) await db.prepare(sql).run()
    rows = (await db.prepare('SELECT receipt AS id,label FROM lease').all()).results
    await worker.scheduled({cron:'* * * * *'})
    const result = await db.prepare('SELECT state FROM lease').first()
    assert.equal(result.state, 'acknowledged')
    assert.deepEqual(calls, mode === 'fixture' ? [] : ['GET','DELETE'])
    console.log(mode, 'passed', calls)
  } finally {
    await mf.dispose()
  }
}

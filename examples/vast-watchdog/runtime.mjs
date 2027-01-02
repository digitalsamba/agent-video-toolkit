// Run from this directory with Miniflare 5 available. All outbound requests are intercepted.
import { Miniflare, convertV4MiniflareOptions } from 'miniflare'
import fs from 'node:fs'
import assert from 'node:assert/strict'

for (const variant of ['fixture', 'destroy', 'alert', 'loss', 'receipt']) {
  const mode = variant === 'destroy' ? 'destroy' : 'fixture'
  const alert = variant === 'alert' ? {ALERTS:'healthchecks',
    HC_PING_URL:'https://hc-ping.com/00000000-0000-0000-0000-000000000000'} : {}
  let rows
  const calls = []
  const modules = ['worker.mjs','heartbeat.mjs'].map(path=>({type:'ESModule',path}))
  if (variant === 'loss') {
    // The test entry alone advances the clock after the scheduled claim.
    modules.unshift({type:'ESModule',path:'loss.mjs'})
    modules.unshift({type:'ESModule',path:'test-clock.mjs',contents:`
      import loss from './loss.mjs'
      import { tick } from './worker.mjs'
      export default {
        async scheduled(event,env) {
          if (event.cron === 'advance') return tick(env,event.scheduledTime/1000)
          return loss.scheduled(event,env)
        },
      }`})
  }
  if (variant === 'receipt') {
    modules.unshift({type:'ESModule',path:'receipt.mjs'})
    modules.unshift({type:'ESModule',path:'test-receipt-clock.mjs',contents:`
      import handler, {step} from './receipt.mjs'
      export default {
        async scheduled(event,env) {
          const now = event.scheduledTime/1000
          if (event.cron === 'advance') {
            const DB={prepare(sql) {
              if (sql.startsWith('INSERT INTO observation')) sql=sql.replace('unixepoch()',String(now))
              return env.DB.prepare(sql)
            }}
            return step({DB,MODE:env.MODE,PROVIDER:env.PROVIDER},now,now)
          }
          return handler.scheduled(event,env)
        },
      }`})
  }
  const mf = new Miniflare(convertV4MiniflareOptions({
    modules, compatibilityDate: '2026-12-01',
    bindings: { ...alert, MODE: mode, VAST_API_KEY: 'synthetic' }, d1Databases: variant === 'receipt' ? ['DB','PROVIDER'] : ['DB'],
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
    if (variant === 'loss') {
      for (const file of ['loss-schema.sql','loss-schedule.sql']) {
        for (const sql of fs.readFileSync(file,'utf8').split(/\n(?=CREATE )/)) {
          if (sql.startsWith('CREATE')) await db.prepare(sql).run()
        }
      }
    }
    if (variant === 'receipt') {
      for (const [binding,file] of [['DB','receipt-schema.sql'],['DB','receipt-evidence.sql'],['PROVIDER','receipt-provider.sql']]) {
        const target = await mf.getD1Database(binding)
        for (const sql of fs.readFileSync(file,'utf8').split(/\n(?=CREATE )/)) {
          if (sql.startsWith('CREATE')) await target.prepare(sql).run()
        }
      }
    }
    const worker = await mf.getWorker()
    if (mode === 'fixture') {
      const scheduled = Math.floor(Date.now() / 1000)
      await db.prepare('INSERT INTO pulse VALUES(?,?)').bind(scheduled-60, scheduled-60).run()
      const event = {cron:'* * * * *', scheduledTime: scheduled*1000}
      await worker.scheduled(event)
      await worker.scheduled(event)
      assert.equal((await db.prepare('SELECT ready FROM readiness').first()).ready, 1)
    }
    if (variant === 'receipt') {
      const provider = await mf.getD1Database('PROVIDER')
      await db.prepare(fs.readFileSync('receipt-intent.sql','utf8')).run()
      const {armed} = await db.prepare('SELECT armed FROM lease').first()
      const advance = delta=>worker.scheduled({cron:'advance', scheduledTime:(armed+delta)*1000})
      await advance(0)
      assert.equal((await db.prepare('SELECT receipt FROM lease').first()).receipt,null)
      assert.equal((await provider.prepare('SELECT count(*) n FROM fixture').first()).n,1)
      for (const delta of [60,120,180,240,300,360,420]) await advance(delta)
      const report = await db.prepare(fs.readFileSync('receipt-report.sql','utf8')).first()
      assert.equal(report.controller_passed,1)
      assert.deepEqual(await provider.prepare(fs.readFileSync('receipt-provider-report.sql','utf8')).first(),
        {requests:1,creations:1,remaining:0})
      assert.deepEqual(calls,[])
      console.log('independent dispatch and receipt recovery passed')
      continue
    }
    if (variant === 'loss') {
      await db.prepare(fs.readFileSync('loss-intent.sql','utf8')).run()
      await db.prepare(fs.readFileSync('loss-dispatch.sql','utf8')).run()
      assert.equal((await db.prepare('SELECT receipt FROM lease').first()).receipt,null)
      await worker.scheduled({cron:'* * * * *', scheduledTime: Date.now()})
      assert.equal((await db.prepare('SELECT state FROM lease').first()).state,'watching')
      const {deadline} = await db.prepare('SELECT deadline FROM lease').first()
      const report = db.prepare(fs.readFileSync('loss-report.sql','utf8'))
      for (const delta of [0,60,120]) {
        await worker.scheduled({cron:'advance', scheduledTime:(deadline+delta)*1000})
        assert.equal((await report.first()).loss_passed,Number(delta===120))
      }
      assert.deepEqual(calls,[])
      console.log('loss handoff and cleanup passed')
      continue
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

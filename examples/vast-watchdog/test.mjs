import { test } from 'node:test'
import assert from 'node:assert/strict'
import { DatabaseSync } from 'node:sqlite'
import { readFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { spawnSync } from 'node:child_process'
import worker, { tick } from './worker.mjs'

const sql = name => readFileSync(new URL(name + '.sql', import.meta.url), 'utf8')
function setup(mode = 'destroy', pending = false, lossDrill = false) {
  const db = new DatabaseSync(':memory:')
  db.exec(sql('schema'))
  db.exec('INSERT INTO pulse VALUES(unixepoch()-60,unixepoch()-60),(unixepoch(),unixepoch())')
  if (lossDrill) {
    db.exec(sql('loss-schema'))
    db.exec(sql('loss-schedule'))
    db.exec(sql('loss-intent'))
  } else db.exec(sql('drill').replace(',123);',pending ? ',NULL);' : ',123);').replace("1,'fixture'", "1,'" + mode + "'"))
  return connection(db,mode)
}
function connection(db,mode) {
  const read = () => db.prepare('SELECT * FROM lease').get()
  const { deadline: t, label, receipt: id } = read()
  const env = {MODE:mode, VAST_API_KEY:'fake', DB:{
    prepare(query) {
      const stmt = db.prepare(query)
      let args = []
      return {
        bind(...values) { args = values; return this },
        first: () => stmt.get(...args),
        all: () => ({results:stmt.all(...args)}),
        run: () => ({meta:stmt.run(...args)}),
      }
    },
  }}
  const item = {id,label}
  const actions = []
  let rows = [item]
  const send = async (url, opts) => {
    assert.equal(opts.redirect,'manual')
    if (opts.method === 'DELETE') {
      actions.push(url)
      rows = []
      return Response.json({success:true})
    }
    return page(rows)
  }
  return {env, db, read, t, item, actions, send, run:(at, transport=send)=>tick(env,at,transport)}
}
function page(rows, overrides={}) {
  return Response.json({success:true,instances:rows,instances_found:rows.length,
    total_instances:rows.length,next_token:null,...overrides})
}

test('fixture cannot reach Vast, even with credentials',async()=>{
  const {run,t,read} = setup('fixture')
  for (const delta of [-60,0,60,90,120]) await run(t+delta,()=>assert.fail())
  assert.equal(read().state,'instance_absent')
})
test('receipt + exact label, deadline and two later confirmations',async()=>{
  const {run,t,actions,read} = setup()
  assert.equal(await run(t-1),'watching')
  assert.deepEqual(actions,[])
  assert.equal(await run(t),'acknowledged')
  assert.equal(await run(t+60),'checking_absence')
  assert.equal(await run(t+120),'instance_absent')
  assert.deepEqual(actions,['https://console.vast.ai/api/v0/instances/123/'])
  assert.equal(read().attempted,t)
})
test('no receipt never authorises deletion',async()=>{
  const {run,t,actions,item} = setup("destroy", true)
  assert.equal(await run(t-30,()=>page([])),"ready")
  assert.equal(await run(t,()=>page([{...item,id:123}])),"missing_receipt")
  assert.equal(await run(t+2,()=>page([])),"unresolved")
  assert.deepEqual(actions,[])
})
test('immutable receipt and deadline',()=>{
  const {db} = setup()
  for (const change of ['deadline=deadline+1','receipt=42','mode=\'fixture\'','label=\'a\''])
    assert.throws(()=>db.exec('UPDATE lease SET '+change),/Immutable/)
})
test('observe mode never sends delete',async()=>{
  const {run,t,actions} = setup('observe')
  assert.equal(await run(t),'would_destroy')
  assert.deepEqual(actions,[])
})
test('invalid, incomplete or ambiguous inventory fails closed',async()=>{
  const {run,t,item,actions,send} = setup()
  let at=t
  for (const response of [page([]),page([{...item,id:1}]),page([{...item,label:null}]),
    page([item,{...item,id:1}]),page([item,item]),page([item],{total_instances:2}),
    page([item],{success:false}),new Response('',{status:401})]) {
    assert.match(await run(at++,(url,opts)=>opts.method==='GET'?response:send(url,opts)),
      /^(identity_conflict|inventory_error|unconfirmed_absence)$/)
  }
  assert.deepEqual(actions,[])
})
test('later page can veto an exact match',async()=>{
  const {run,t,item} = setup()
  assert.equal(await run(t,url=>url.includes('after_token=next')?
    page([{...item,id:42}],{total_instances:2}):page([item],{total_instances:2,next_token:'next'})),
    'identity_conflict')
})
test('uncertain deletion stays open and can retry a matching instance',async()=>{
  const {run,t,send} = setup()
  assert.equal(await run(t,(url,opts)=>opts.method==='GET'?send(url,opts):Promise.reject(Error())),'delete_uncertain')
  assert.equal(await run(t+60,()=>page([])),'unconfirmed_absence')
  assert.equal(await run(t+120),'acknowledged')
})
test('overlapping ticks cannot both delete',async()=>{
  const {run,t,actions} = setup()
  await Promise.allSettled([run(t),run(t)])
  assert.equal(actions.length,1)
})
test('mode mismatch never runs the transport',async()=>{
  const {env} = setup()
  env.MODE='fixture'
  await assert.rejects(worker.scheduled({},env),/Invalid/)
})
test('slot cannot be recycled',()=>{
  const {db} = setup()
  assert.throws(()=>db.exec('DELETE FROM lease'),/Retain/)
  assert.throws(()=>db.exec('INSERT OR REPLACE INTO lease SELECT * FROM lease'),/Consumed/)
})
test('lagging list and failed repeat preserve prior acknowledgment',async()=>{
  const {run,t,item} = setup()
  assert.equal(await run(t),'acknowledged')
  assert.equal(await run(t+60,(_,opts)=>opts.method==='GET'?page([item]):new Response('',{status:404})),'delete_uncertain')
  assert.equal(await run(t+120),'checking_absence')
  assert.equal(await run(t+180),'instance_absent')
})
test('redirect blocks credential forwarding',async()=>{
  const {run,t} = setup()
  assert.equal(await run(t,()=>Response.redirect('https://example.com/')),'inventory_error')
})
test('receipt arriving during inventory forces a fresh check',async()=>{
  const {db,run,t,actions} = setup('destroy',true)
  await assert.rejects(run(t,()=>{
    db.exec('UPDATE lease SET receipt=123')
    return page([])
  }),/Concurrent/)
  assert.deepEqual(actions,[])
})
test('a later tick leaves an outstanding deletion alone',async()=>{
  const {run,t,send,read} = setup()
  await run(t,async(url,opts)=>{
    const response = await send(url,opts)
    if (opts.method==='DELETE') assert.equal(await run(t+60),undefined)
    return response
  })
  assert.equal(read().state,'acknowledged')
})
test('a crashed deletion can retry after the grace period',async()=>{
  const {run,t,db} = setup()
  db.prepare("UPDATE lease SET state='deleting', attempted=?").run(t)
  assert.equal(await run(t+120),'acknowledged')
})
test('cold, single, missed, late, future and stale checks cannot arm the drill',()=>{
  for (const pair of [[],[0],[120,0],[60,0],[110,50],[55,-5]]) {
    const db = new DatabaseSync(':memory:')
    db.exec(sql('schema'))
    for (const seconds of pair) {
      const late = pair[0]===60 && seconds===0 ? 20 : 0
      db.prepare('INSERT INTO pulse VALUES(unixepoch()-?,unixepoch()-?+?)').run(seconds,seconds,late)
    }
    assert.throws(()=>db.exec(sql('drill')), /fresh scheduled checks/)
    assert.equal(db.prepare('SELECT COUNT(*) AS n FROM lease').get().n,0)
  }
})
test('a fresh pair can arm exactly once and expiry never gates cleanup',async()=>{
  const {db,t,run} = setup('fixture')
  assert.equal(db.prepare('SELECT ready FROM readiness').get().ready,0)
  db.exec('DELETE FROM pulse')
  assert.equal(await run(t),'acknowledged')
})
test('the first observation survives later confirmation ticks', async()=>{
  const {db,t,run} = setup('fixture')
  for (const delta of [-80,-20,40,100,160]) await run(t+delta)
  const first = db.prepare('SELECT * FROM first_check').get()
  assert.equal(first.checked,t-80)
  assert.equal(first.state,'watching')
})
test('late first activation is visible even if deletion succeeds', async()=>{
  const {db,t,run} = setup('fixture')
  await run(t+300)
  assert.equal(db.prepare('SELECT state FROM first_check').get().state,'deleting')
})
test('an aging pulse rolls back both rows',()=>{
  const db = new DatabaseSync(':memory:')
  db.exec(sql('schema'))
  db.exec('INSERT INTO pulse VALUES(unixepoch()-96,unixepoch()-96),(unixepoch()-36,unixepoch()-36)')
  assert.throws(()=>db.exec(sql('drill')), /fresh scheduled checks/)
  for(const name of ['lease','fixture'])
    assert.equal(db.prepare('SELECT count(*) AS n FROM '+name).get().n,0)
})
test('report requires an on-time first check, timely delete and two confirmations', async()=>{
  for (const [first,delay,pass] of [[60,60,1],[76,60,0],[60,76,0],[120,0,0]]) {
    const {db,t,run} = setup('fixture')
    const report = () => db.prepare(sql('report')).get().drill_passed
    await run(t-120+first)
    await run(t+delay)
    await run(t+delay+60)
    assert.equal(report(),0)
    await run(t+delay+120)
    assert.equal(report(),pass)
  }
})
test('late receipt can resolve only the matching resource', async()=>{
  const {db,t,run,item,actions,send} = setup('destroy',true)
  const transport = (url,opts) => opts.method==='GET'?page([{...item,id:123}]):send(url,opts)
  assert.equal(await run(t,transport),'missing_receipt')
  assert.deepEqual(actions,[])
  db.exec('UPDATE lease SET receipt=123')
  assert.equal(await run(t+60,transport),'acknowledged')
  assert.equal(actions.length,1)
})

import { createHmac } from 'node:crypto'
import { inspectCreation } from './creation-event.mjs'

const now = 1800000000
const expected = {secret:'fixture only', account:123, label:'v1-'+'a'.repeat(32),
  armed:now-30, deadline:now+90}
const details = {instance_id:1234,label:expected.label}
function eventFixture(fields={}, stamp=now) {
  const raw = Buffer.from(JSON.stringify({event_id:'example',user_id:123,
    notif_type:'instance_created',timestamp:now-0.1,data:details,data_truncated:false,
    message:'ignored ☘',...fields}))
  const mac = createHmac('sha256',expected.secret).update(stamp+'.').update(raw).digest('hex')
  return [new Headers({'X-Vast-Timestamp':String(stamp),'X-Vast-Signature-256':'sha256='+mac,
    'X-Vast-Event-Id':'example'}),raw,expected,now]
}
test('signed synthetic creation can only flag a candidate, even on redelivery', async()=>{
  const args = eventFixture()
  for (let n=0;n<2;n++) assert.equal(await inspectCreation(...args),'candidate_only')
})
test('optional and truncated creation details provide no receipt',async()=>{
  for (const fields of [{data:null},{data_truncated:true},{data:{}},
    {data:{...details,instance_id:'1234'}},{data:{instance_id:1234}}])
    assert.equal(await inspectCreation(...eventFixture(fields)),'incomplete')
})
test('mismatched identity, wrong event or expired request is rejected',async()=>{
  for (const fields of [{user_id:42},{event_id:'other'},{notif_type:'webhook_test'},
    {data:{...details,label:'other'}},{timestamp:now-31},{timestamp:now+100}])
    assert.equal(await inspectCreation(...eventFixture(fields)),'reject')
  for (const stamp of [now-301,now+301])
    assert.equal(await inspectCreation(...eventFixture({},stamp)),'reject')
})
test('changing any signed bytes or using another secret invalidates the event',async()=>{
  const args=eventFixture()
  args[1][args[1].indexOf('ignored')] = 73
  assert.equal(JSON.parse(args[1]).message,'Ignored ☘')
  assert.equal(await inspectCreation(...args),'reject')
  const altered=eventFixture()
  altered[0].set('X-Vast-Timestamp',String(now-1))
  assert.equal(await inspectCreation(...altered),'reject')
  const [headers,raw]=eventFixture()
  assert.equal(await inspectCreation(headers,raw,{...expected,secret:'other'},now),'reject')
})
test('late delivery preserves only events created before expiry',async()=>{
  for (const offset of [-1,0]) {
    const received = expected.deadline+5
    const [headers,raw] = eventFixture({timestamp:expected.deadline+offset},received)
    assert.equal(await inspectCreation(headers,raw,expected,received),
      offset < 0 ? 'candidate_only' : 'reject')
  }
})

import { monitor, ping } from './heartbeat.mjs'

const alertURL = 'https://hc-ping.com/11111111-2222-3333-4444-555555555555'
const alertEnv = {HC_PING_URL:alertURL}
const event = {cron:'* * * * *', scheduledTime:now*1000}

test('heartbeats carry no payload and errors signal failure',async()=>{
  for (const [result,age,healthy] of [['watching',10,true],['pulse',2,true],
    ['instance_absent',1,true],['pulse',46,false],['missing_receipt',1,false],
    [undefined,0,false],['exception',0,false]]) {
    const calls = []
    const run = async()=>{ if (result==='exception') throw Error('private'); return result }
    const task = monitor(event,alertEnv,run,async (url,opts)=>{
      calls.push([url,opts.method,opts.redirect,opts.body])
      return new Response('OK')
    },()=>event.scheduledTime+age*1000)
    if (healthy) await task
    else await assert.rejects(task,/Watchdog/)
    assert.deepEqual(calls,[[alertURL+(healthy?'':'/fail'),'POST','manual',undefined]])
  }
})
test('untrusted destinations, redirects and secret-bearing errors are blocked',async()=>{
  for(const url of ['',alertURL+'/log',alertURL+'?x=1',alertURL.replace('hc-ping.com','example.org')])
    await assert.rejects(ping(url,true,()=>assert.fail()),/Invalid Healthchecks secret/)
  for(const send of [()=>Response.redirect('https://example.com/'),()=>{throw Error(alertURL)}])
    await assert.rejects(ping(alertURL,true,send),{message:'Healthchecks delivery failed'})
})
test('failed external delivery never prevents or undoes local cleanup',async()=>{
  const {run,read,t}=setup('fixture')
  await assert.rejects(monitor(event,alertEnv,()=>run(t),()=>new Response('',{status:500}),()=>now*1000))
  assert.equal(read().state,'acknowledged')
})
test('a 200 response can still mean the external monitor ignored the ping',async()=>{
  for (const body of ['OK (not found)','OK (rate limited)',''])
    await assert.rejects(ping(alertURL,true,()=>new Response(body)),/delivery failed/)
})
test('a duplicate idle tick neither pages nor refreshes the external monitor',async()=>{
  let calls = 0
  await monitor(event,alertEnv,async()=> 'duplicate_pulse',()=>{calls++})
  assert.equal(calls,0)
})

import loss from './loss.mjs'

function disconnected() {
  const {db,env,read,t,run} = setup('fixture',true,true)
  const check = () => loss.scheduled({cron:'* * * * *', scheduledTime:Date.now()},env)
  return {db,env,read,t,run,check}
}

test('independent handoff survives loss of the controller before receipt attachment',async()=>{
  const {db,read,check} = disconnected()
  assert.equal(db.prepare('SELECT count(*) n FROM fixture').get().n,0)
  db.exec(sql('loss-dispatch'))
  assert.equal(read().receipt,null)
  assert.throws(()=>db.exec('UPDATE lease SET receipt=123'),/Missing scheduled/)
  await check()
  assert.equal(read().receipt,123)
  assert.equal(read().state,'watching')
  await check()
  assert.equal(db.prepare('SELECT count(*) n FROM recovered').get().n,1)
  for(const statement of [sql('loss-dispatch'),'DELETE FROM handoff','UPDATE handoff SET receipt=9',
      'INSERT OR REPLACE INTO handoff SELECT * FROM handoff'])
    assert.throws(()=>db.exec(statement))
})
test('unreceipted matching name cannot initiate recovery',async()=>{
  const {db,read,check} = disconnected()
  db.exec('INSERT INTO fixture SELECT 123,label FROM lease')
  await assert.rejects(check(),/missing_receipt/)
  assert.equal(read().receipt,null)
  assert.throws(()=>db.exec('UPDATE lease SET receipt=123'),/Missing (matching|scheduled)/)
  assert.equal(db.prepare('SELECT count(*) n FROM fixture').get().n,1)
})
test('wrong handoff identity, stale times and live configuration fail closed',async()=>{
  const {db,env,read,check} = disconnected()
  for (const [from,to] of [['SELECT slot,label', "SELECT slot,'other'"],['armed,deadline,123','armed+1,deadline,123'],
      ['deadline,123','deadline+1,123'],['123','0'],['unixepoch()','unixepoch()-61']])
    assert.throws(()=>db.exec(sql('loss-dispatch').replace(from,to)), /Mismatched|CHECK constraint/)
  db.exec(sql('loss-dispatch'))
  env.MODE='destroy'
  await assert.rejects(check(),/Fixture only/)
  assert.equal(read().receipt,null)
})

test('loss report requires recovery before deletion and two later empty inventories',async()=>{
  const {db,read,check,env}=disconnected()
  db.exec(sql('loss-dispatch'))
  const report=()=>db.prepare(sql('loss-report')).get().loss_passed
  assert.equal(report(),0)
  await check()
  const t=read().deadline
  await tick(env,t)
  await tick(env,t+60)
  assert.equal(report(),0)
  await tick(env,t+120)
  assert.equal(report(),1)
  for (const table of ['recovered','first_check','scheduled_claim']) {
    for(const stmt of ['DELETE FROM '+table,'UPDATE '+table+' SET slot=1',
        'INSERT OR REPLACE INTO '+table+' SELECT * FROM '+table])
      assert.throws(()=>db.exec(stmt))
  }
  assert.equal(report(),1)
})
test('partial HTTP inventory and external pagination cannot justify deletion',async()=>{
  for (const options of [{status:206},{headers:{Link:'<https://example.com/>; rel="next"'}}]) {
    const {run,t,item,send,actions}=setup()
    const body=await page([item]).text()
    const state=await run(t,(url,opts)=>opts.method==='GET'?new Response(body,options):send(url,opts))
    assert.deepEqual(actions,[])
    assert.equal(state,'inventory_error')
  }
})
test('a failed inventory resets the consecutive absence checks',async()=>{
  const {run,t}=setup()
  assert.equal(await run(t),'acknowledged')
  assert.equal(await run(t+60),'checking_absence')
  assert.equal(await run(t+120,()=>new Response('',{status:429})),'inventory_error')
  assert.equal(await run(t+180),'checking_absence')
  assert.equal(await run(t+240),'instance_absent')
})

test('process loss before dispatch, after dispatch and inside a rolled-back transaction',()=>{
  return Promise.all(['intent','committed','uncommitted'].map(async phase=>{
    const folder=mkdtempSync(join(tmpdir(),'loss-test-'))
    const path=join(folder,'controller.sqlite')
    let db
    try {
      const controller=spawnSync(process.execPath,['--input-type=module','-e',`
        import { DatabaseSync } from 'node:sqlite'
        import { readFileSync } from 'node:fs'
        const db = new DatabaseSync(process.argv[1])
        const run = name=>db.exec(readFileSync(name+'.sql','utf8'))
        for(const name of ['schema','loss-schema','loss-schedule']) run(name)
        db.exec('INSERT INTO pulse VALUES(unixepoch()-60,unixepoch()-60),(unixepoch(),unixepoch())')
        run('loss-intent')
        if(process.argv[2]==='uncommitted') db.exec('BEGIN IMMEDIATE')
        if(process.argv[2]!=='intent') run('loss-dispatch')
        process.kill(process.pid,'SIGKILL')
      `,path,phase],{cwd:new URL('.',import.meta.url),env:{},timeout:5000})
      assert.equal(controller.signal,'SIGKILL')
      db=new DatabaseSync(path)
      const {env,read,t,run}=connection(db,'fixture')
      assert.equal(read().receipt,null)
      await loss.scheduled({cron:'* * * * *',scheduledTime:Date.now()},env)
      if(phase==='committed') {
        assert.equal(read().state,'watching')
        for(const delay of [0,60,120]) await run(t+delay)
        assert.equal(db.prepare(sql('loss-report')).get().loss_passed,1)
      } else {
        assert.equal(await run(t),'unresolved')
        assert.equal(db.prepare('SELECT count(*) n FROM scheduled_claim').get().n,0)
        assert.equal(db.prepare(sql('loss-report')).get().loss_passed,0)
      }
    } finally {
      db?.close()
      rmSync(folder,{recursive:true,force:true})
    }
  }))
})
test('a tick between intent and dispatch leaves timing inconclusive but still cleans up',async()=>{
  const {db,check,t,run,read}=disconnected()
  await check()
  assert.equal(read().state,'ready')
  db.exec(sql('loss-dispatch'))
  await check()
  await run(t-60)
  assert.equal(read().state,'watching')
  for(const delta of [0,60,120]) await run(t+delta)
  const report=db.prepare(sql('loss-report')).get()
  assert.equal(report.first_state,'ready')
  assert.equal(report.loss_passed,0)
  assert.equal(report.remaining,0)
  assert.equal(report.state,'instance_absent')
})

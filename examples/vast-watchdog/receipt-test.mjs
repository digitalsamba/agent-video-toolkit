import {test} from 'node:test'
import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import {step} from './receipt.mjs'

const sql=name=>readFileSync(new URL(name+'.sql',import.meta.url),'utf8')
function d1(db) {
  return {prepare(query) {
    const stmt=db.prepare(query)
    let args=[]
    return {
      bind(...values) { args=values; return this },
      first:()=>stmt.get(...args),
      all:()=>({results:stmt.all(...args)}),
      run:()=>({meta:stmt.run(...args)}),
    }
  }}
}
function setup(t) {
  const db=new DatabaseSync(':memory:'), provider=new DatabaseSync(':memory:')
  t.after(()=>{db.close();provider.close()})
  db.exec(sql('schema')+sql('receipt-schema')+sql('receipt-evidence'))
  provider.exec(sql('receipt-provider'))
  db.exec('INSERT INTO pulse VALUES(unixepoch()-60,unixepoch()-60),(unixepoch(),unixepoch())')
  db.exec(sql('receipt-intent'))
  const lease=()=>db.prepare('SELECT * FROM lease').get()
  const {armed}=lease()
  let clock=armed+50
  db.function('unixepoch',()=>clock)
  provider.function('unixepoch',()=>clock)
  const run=(delta,lag=0,mode='fixture')=>{
    clock=armed+delta+lag
    return step({MODE:mode,DB:d1(db),PROVIDER:d1(provider)},armed+delta,armed+delta+lag)
  }
  return {db,provider,lease,run}
}
test('separate provider commits with no controller receipt, two reads then deadline cleanup',async t=>{
  const {db,provider,lease,run}=setup(t)
  await run(50)
  const {id}=provider.prepare('SELECT id FROM fixture').get()
  assert.equal(lease().receipt,null)
  assert.throws(()=>db.prepare('UPDATE lease SET receipt=?').run(id),/Two observations/)
  await run(110)
  await run(170)
  await run(170)
  assert.equal(lease().receipt,null)
  assert.equal(await run(230),'watching')
  assert.equal(lease().receipt,id)
  assert.equal(db.prepare(sql('receipt-report')).get().controller_passed,0)
  assert.equal(await run(350),'acknowledged')
  assert.equal(await run(410),'checking_absence')
  assert.equal(await run(470),'instance_absent')
  assert.equal(db.prepare(sql('receipt-report')).get().controller_passed,1)
  assert.equal(provider.prepare('SELECT count(*) n FROM request').get().n,1)
  assert.equal(provider.prepare('SELECT count(*) n FROM fixture').get().n,0)
})
test('concurrent schedulers cannot duplicate a request or count a tick twice',async t=>{
  const {provider,lease,run}=setup(t)
  for(const delta of [50,170]) {
    const results=await Promise.allSettled([run(delta),run(delta)])
    assert.equal(results.filter(r=>r.status==='fulfilled').length,1)
  }
  assert.equal(provider.prepare('SELECT count(*) n FROM request').get().n,1)
  assert.equal(lease().receipt,null)
})
test('commit followed by lost transport reply never resends',async t=>{
  const {provider,db,lease,run}=setup(t)
  const adapter=d1(provider)
  const send=adapter.prepare
  adapter.prepare=query=>{
    const stmt=send(query)
    const commit=stmt.run
    if(query.startsWith('INSERT INTO request')) stmt.run=()=>{commit(); throw Error('lost')}
    return stmt
  }
  const now=lease().armed+50
  await assert.rejects(step({MODE:'fixture',DB:d1(db),PROVIDER:adapter},now,now),/lost/)
  await run(51)
  await run(170)
  assert.equal(await run(230),'watching')
  assert.equal(provider.prepare('SELECT count(*) n FROM request').get().n,1)
})
test('failure before provider commit consumes the attempt and keeps the hold',async t=>{
  const {provider,db,lease,run}=setup(t)
  provider.exec("CREATE TRIGGER stop BEFORE INSERT ON request BEGIN SELECT RAISE(ABORT,'stopped'); END;")
  await assert.rejects(run(40),/stopped/)
  provider.exec('DROP TRIGGER stop')
  await run(42)
  await assert.rejects(run(170),/Unresolved/)
  await assert.rejects(run(350),/Unresolved/)
  assert.equal(lease().receipt,null)
  assert.equal(provider.prepare('SELECT count(*) n FROM request').get().n,0)
  assert.throws(()=>db.exec('DELETE FROM dispatch'))
})
test('conflicts between audit reads never attach a receipt or remove a fixture',async t=>{
  for (const change of ["user_agent='different'","account=8","launch_key=12","created=created+80",
        "seq=seq+1","contract=contract+1","created=created+1","DELETE FROM provider_event",
        "UPDATE fixture SET label='renamed'","INSERT INTO fixture VALUES(-1,'extra')",
        'INSERT INTO provider_event SELECT seq+1,account,launch_key,user_agent,created,contract+1 FROM provider_event']) {
    const {provider,lease,run}=setup(t)
    await run(50)
    await run(170)
    provider.exec(change.includes(' ')?change:'UPDATE provider_event SET '+change)
    await assert.rejects(run(230),/Unresolved/)
    await assert.rejects(run(350),/Unresolved/)
    assert.equal(lease().receipt,null)
    assert.ok(provider.prepare('SELECT id FROM fixture').get())
  }
})
test('occupied, late or non-fixture dispatch cannot start',async t=>{
  const {provider,run}=setup(t)
  await assert.rejects(run(50,0,'destroy'))
  await assert.rejects(run(75))
  await assert.rejects(run(30,16))
  provider.exec("INSERT INTO fixture VALUES(1,'other')")
  await assert.rejects(run(50))
  assert.equal(provider.prepare('SELECT count(*) n FROM request').get().n,0)
})
test('late audit must still match twice, a temporary conflict cannot be erased',async t=>{
  for (const conflict of [true,false]) {
    const {db,provider,lease,run}=setup(t)
    await run(50)
    provider.exec('CREATE TABLE saved AS SELECT * FROM provider_event')
    provider.exec(conflict ? "UPDATE provider_event SET user_agent='other'" : 'DELETE FROM provider_event')
    await assert.rejects(run(170),/Unresolved/)
    assert.equal(lease().state,'unresolved')
    provider.exec('DELETE FROM provider_event; INSERT INTO provider_event SELECT * FROM saved')
    if (conflict) {
      await assert.rejects(run(230),/Unresolved/)
      assert.equal(db.prepare('SELECT count(*) n FROM incident').get().n,1)
    } else {
      await run(230)
      assert.equal(lease().receipt,null)
      assert.equal(await run(290),'watching')
    }
  }
})
test('provider clock skew leaves the synthetic receipt unresolved', async t=>{
  const {provider,run,lease}=setup(t)
  provider.function('unixepoch',()=>lease().armed+49)
  await run(50)
  await assert.rejects(run(170),/Unresolved/)
  assert.equal(lease().receipt,null)
})
test('a different ID after a partial read is a permanent conflict',async t=>{
  for (const hidden of ['provider_event','fixture']) {
    const {db,provider,run,lease}=setup(t)
    await run(50)
    provider.exec('CREATE TABLE saved AS SELECT * FROM '+hidden+'; DELETE FROM '+hidden)
    await assert.rejects(run(170),/Unresolved/)
    provider.exec('INSERT INTO '+hidden+' SELECT * FROM saved')
    provider.exec('UPDATE fixture SET id=id+1; UPDATE provider_event SET contract=contract+1')
    await assert.rejects(run(230),/Unresolved/)
    assert.equal(db.prepare('SELECT count(*) n FROM incident').get().n,1)
    assert.equal(lease().receipt,null)
  }
})
test('an extra event after attachment blocks deletion and a passing report',async t=>{
  const {db,provider,run,lease}=setup(t)
  for(const delta of [50,170,230]) await run(delta)
  provider.exec('INSERT INTO provider_event SELECT seq+1,account,launch_key,user_agent,created,contract+1 FROM provider_event')
  await assert.rejects(run(350),/Unresolved/)
  assert.equal(lease().state,'unresolved')
  assert.equal(provider.prepare('SELECT count(*) n FROM fixture').get().n,1)
  assert.equal(db.prepare(sql('receipt-report')).get().controller_passed,0)
})

import {passed} from './receipt-verdict.mjs'
test('a later duplicate invalidates the combined proof even after controller closure',async t=>{
  const {provider,db,run}=setup(t)
  const report=(target,name)=>[{success:true,results:target.prepare(sql(name)).all()}]
  const controller=()=>report(db,'receipt-report')
  const inventory=()=>report(provider,'receipt-provider-report')
  for(const delta of [50,170,230,350,410]) await run(delta)
  assert.equal(passed(controller(),inventory()),false)
  await run(470)
  assert.equal(passed(controller(),inventory()),true)
  for(const bad of [null,[],[...controller(),...controller()],[{success:false,results:controller()[0].results}]])
    assert.equal(passed(bad,inventory()),false)
  provider.exec('INSERT INTO provider_event SELECT seq+1,account,launch_key,user_agent,created,contract+1 FROM provider_event')
  assert.equal(passed(controller(),inventory()),false)
})

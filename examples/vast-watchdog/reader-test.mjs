import {offlineReport} from './offline-report.mjs'
import test from 'node:test'
import assert from 'node:assert/strict'
import reader from './reader.mjs'
import source from './reader-source-fixture.mjs'
import {fixture,PIN} from './observer-fixture.mjs'
import offline from './offline.mjs'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'

const {creation,label} = fixture('',0).evidence
const scope = {pin:PIN,account:creation.account,launch_key:creation.key,label,
  start:creation.at,end:creation.at+60,user_agent:creation.user_agent}
const url = 'https://reader.invalid/v1/sample'
const challenge = 'f'.repeat(32)
const headers = {'X-Challenge':challenge}
function exercise(change=()=>{}, request=new Request(url,{headers}), config=scope) {
  const calls = []
  const SOURCE = {async fetch(target,init) {
    calls.push({target,...init})
    const view = structuredClone({pin:PIN,challenge:init.headers['X-Challenge'],
      creation,deletion:null,inventory:[{id:String(creation.contract),name:label}]})
    return change(view,calls.length) ?? Response.json(view)
  }}
  return {calls,result:reader.fetch(request,{SOURCE,SCOPE:JSON.stringify(config)})}
}
test('only two independent private GETs, no forwarded input or raw inventory',async()=>{
  const {calls,result} = exercise()
  const response = await result
  assert.equal(response.status,200)
  assert.equal(response.headers.get('Cache-Control'),'no-store')
  const x = await response.json()
  assert.equal(x.challenge,challenge)
  assert.deepEqual(x.evidence,{creation,deletion:null,label})
  assert.equal(calls.length,2)
  assert.equal(new Set([challenge,...calls.map(c=>c.headers['X-Challenge'])]).size,3)
  for(const call of calls) {
    assert.equal(call.target,'https://source.invalid/v1/view')
    assert.equal(call.method,'GET')
    assert.equal(call.redirect,'manual')
    assert.deepEqual(Object.keys(call.headers),['X-Challenge'])
  }
})
test('untrusted requests cannot choose operation or source',async()=>{
  for(const request of [new Request(url), new Request(url+'?receipt=42',{headers}),
    new Request(url,{method:'POST',headers}),new Request(url,{method:'DELETE',headers}),
    new Request('https://other.invalid/v1/sample',{headers})]) {
    const {calls,result}=exercise(undefined,request)
    assert.equal((await result).status,503)
    assert.equal(calls.length,0)
  }
})
test('fail closed on changed scope, mixed snapshots, replay or sensitive upstream errors',async()=>{
  for(const change of [
    x=>{x.pin='0'.repeat(64)},x=>{x.creation.account++},x=>{x.creation.key++},
    x=>{x.creation.user_agent+='x'},x=>{x.creation.at=scope.end},x=>{x.inventory[0].name='other'},
    x=>{x.inventory.push({})},x=>{x.challenge=challenge},x=>{x.creation.secret='private'},
    (x,n)=>{if(n===2)x.creation.seq++},()=>{throw Error('private')},
    ()=>Response.redirect('https://other.invalid'),
  ]) {
    const response = await exercise(change).result
    assert.equal(response.status,503)
    assert.equal(await response.text(),'')
  }
})
test('historical observations require matching later deletion and no inventory',async()=>{
  function closed(x) {
    x.deletion={...creation,created:false,seq:2,at:creation.at+20,user_agent:null}
    x.inventory=[]
  }
  assert.equal((await exercise(closed).result).status,200)
  for (const change of [x=>{x.deletion.contract++},x=>{x.deletion.user_agent='private'},
    x=>{x.deletion.seq=creation.seq},x=>{x.deletion.at=creation.at-1},
    x=>{x.inventory.push({id:String(creation.contract),name:label})}]) {
    assert.equal((await exercise(x=>{closed(x);change(x)}).result).status,503)
  }
})
test('provider hides delayed creation, retrieves only through SELECT and denies mutation',async()=>{
  const db = new DatabaseSync(':memory:')
  db.exec(readFileSync(new URL('./reader-source.sql',import.meta.url),'utf8'))
  db.prepare('INSERT INTO trial(slot,created,visible,pin) VALUES(1,1700000000,?,?)').run(Date.now(),PIN)
  const PROVIDER={prepare(sql) {
    assert.match(sql,/^SELECT /)
    return {first:()=>db.prepare(sql).get()}
  }}
  const request = new Request('https://source.invalid/v1/view',{headers})
  assert.equal((await source.fetch(request,{PROVIDER})).status,503)
  assert.equal((await source.fetch(new Request(request,{method:'DELETE'}),{PROVIDER})).status,403)
  const SOURCE={fetch:(target,init)=>source.fetch(new Request(target,init),{PROVIDER})}
  const late=await reader.fetch(new Request(url,{headers}),{SOURCE,SCOPE:JSON.stringify(scope)})
  assert.equal(late.status,503)
  db.exec('UPDATE trial SET visible=1700000001')
  const result=await reader.fetch(new Request(url,{headers}),{SOURCE,SCOPE:JSON.stringify(scope)})
  assert.equal(result.status,200)
  assert.equal((await result.json()).evidence.creation.contract,db.prepare('SELECT contract FROM trial').get().contract)
})
test('no observer reads before first scheduled time',async()=>{
  await offline.scheduled({scheduledTime:1},{MODE:'fixture',FIRST_TICK:'2'})
  await assert.rejects(offline.scheduled({scheduledTime:1},{MODE:'live',FIRST_TICK:'2'}))
})

test('offline evidence must predate reconnection and match separately collected receipt',()=>{
  const provider={slot:1,contract:42,pin:PIN,created:scope.start,visible:scope.start+70}
  const tick=(scope.end+60)*1000
  const rows=[tick,tick+60000].map((t,i)=>({pin:PIN,tick:t,recorded:t/1000,
    sample:JSON.stringify(fixture(String(i).repeat(32),t))}))
  const check=(left,right,receipt=provider)=>offlineReport(rows,scope,left,right,receipt,tick+61000)
  const left=scope.start*1000-1, right=tick+60999
  assert.equal(check(left,right),'observed offline')
  assert.equal(check(left+1,right),'review')
  assert.equal(check(left,tick+60000),'review')
  assert.equal(check(left,right,{...provider,contract:43}),'review')
})

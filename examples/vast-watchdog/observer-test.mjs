import test from 'node:test'
import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import observer, {report} from './observer.mjs'
import handler, {PIN,fixture} from './observer-fixture.mjs'

const start = 1800000000000
function row(index, delta=index*60000) {
  const tick=start+delta
  return {pin:PIN,tick,recorded:tick/1000,sample:JSON.stringify(fixture(String(index).repeat(32),tick))}
}
const pair = () => [row(0),row(1)]
function edit(row, change) {
  const x = JSON.parse(row.sample)
  change(x)
  row.sample=JSON.stringify(x)
}
const check = (rows,receipt) => report(rows,PIN,start+60000,receipt)

test('wait for separate observations before comparing a receipt',()=>{
  assert.equal(check([row(0)]),'waiting')
  assert.equal(check([row(0),row(1,59000)]),'waiting')
  assert.equal(check(pair()),'candidate')
  assert.equal(check(pair(),'42'),'candidate')
  assert.equal(check(pair(),'43'),'review')
  assert.equal(report(pair(),PIN,start+180001),'review')
  assert.equal(report(pair(),'f'.repeat(64),start+60000),'review')
})
test('completed trial can only supply historical evidence',()=>{
  const rows=pair()
  for (const r of rows) edit(r,({evidence:e})=>{
    e.deletion={...e.creation,seq:2,created:false,user_agent:null,at:e.creation.at+1}
    e.label=null
  })
  assert.equal(check(rows,'42'),'historical')
  edit(rows[1],x=>x.evidence.deletion.contract++)
  assert.equal(check(rows),'review')
})
test('reject replay, missing ticks, clock skew and interrupted reads',()=>{
  for (const rows of [[row(0),row(0,60000)], [row(0),row(1,120000)], pair().reverse(),
    [row(0),{...row(1),sample:null},row(2)], [{...row(0),recorded:1},row(1)]]) {
    assert.equal(report(rows,PIN,start+120000),'review')
  }
})
test('late conflicts invalidate the match',()=>{
  for(const change of [x=>x.evidence.creation.contract++, x=>x.evidence.creation.key++,
    x=>x.evidence.creation.account++, x=>x.evidence.creation.at++, x=>x.evidence.label=null,
    x=>x.pin='e'.repeat(64), x=>x.started-=60000, x=>x.extra='private']) {
    const rows=[...pair(),row(2)]
    edit(rows[2],change)
    assert.equal(report(rows,PIN,start+120000),'review')
  }
})
function setup() {
  const db=new DatabaseSync(':memory:')
  db.exec(readFileSync(new URL('./observer.sql',import.meta.url),'utf8'))
  return {rows:()=>db.prepare('SELECT * FROM samples').all(), DB:{
    prepare(sql) {
      const stmt=db.prepare(sql)
      return {bind:(...args)=>({first:()=>stmt.get(...args)}),all:()=>({results:stmt.all()})}
    },
  }}
}
const event=()=>({scheduledTime:Date.now(),noRetry(){}})
test('fixture has no network or HTTP entry',async()=>{
  const {DB, rows}=setup()
  assert.equal(observer.fetch,undefined)
  await handler.scheduled(event(),{DB,MODE:'fixture'})
  assert.equal(report(rows(),PIN,Date.now()),'waiting')
})
test('persist claim before GET, suppress provider errors and reject redirects or replay',async()=>{
  for(const fail of ['redirect','exception','replay','extra','stale']) {
    const {DB,rows}=setup()
    let called=false
    const READER={async fetch(url,init) {
      called=rows().length===1 && rows()[0].sample===null && init.method==='GET'
        && init.redirect==='manual' && url==='https://reader.invalid/v1/sample'
      if(fail==='exception')throw Error('private')
      if(fail==='redirect')return Response.redirect('https://example.invalid')
      const x=fixture(init.headers['X-Challenge'],Date.now())
      if(fail==='extra')x.extra='private'
      if(fail==='replay')x.challenge='d'.repeat(32)
      if(fail==='stale')x.started-=60000
      return Response.json(x)
    }}
    await assert.rejects(observer.scheduled(event(),{DB,PIN,READER}),/^Error: Observer requires private review$/)
    assert.ok(called)
    assert.equal(rows()[0].sample,null)
  }
})

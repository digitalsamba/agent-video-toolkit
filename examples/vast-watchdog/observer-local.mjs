// Local Miniflare 5 harness. Run from the repository root with a private trial directory.
import {Miniflare,convertV4MiniflareOptions} from 'miniflare'
import {execFileSync} from 'node:child_process'
import {mkdtempSync,readFileSync,writeFileSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'

const source = resolve('examples/vast-watchdog')
const {report} = await import(pathToFileURL(join(source,'observer.mjs')))
const reader = `
import json,sys
from pathlib import Path
sys.path.insert(0,'tools')
from vast_receipts import Intent, Event, _credentials, check
from vast_observer import scope, read_view
d=json.loads((Path(sys.argv[1])/'baseline').read_text())
d['baseline']=tuple(Event(**e) for e in d['baseline'])
intent=Intent(**d)
if len(sys.argv)==2:
    print(json.dumps(scope(intent)))
else:
    keys, missing=_credentials(('VAST_RECOVERY_API_KEY',))
    check(not missing)
    print(json.dumps(read_view(intent,sys.argv[2],keys[0])))
`
async function run(directory) {
  const output = mkdtempSync(join(directory,'observer-'))
  function read(...args) {
    return execFileSync('.venv/bin/python',['-c',reader,directory,...args],
      {stdio:['ignore','pipe','ignore'],timeout:34000}).toString().trim()
  }
  const SCOPE = read()
  const {pin:PIN} = JSON.parse(SCOPE)
  const mf = new Miniflare(convertV4MiniflareOptions({
    modules:[
      {type:'ESModule',path:join(source,'local.mjs'),contents:`
        import observer from './observer.mjs'
        import reader from './reader.mjs'
        export default {
          scheduled(event,{DB,PIN,SCOPE,SOURCE}) {
            const READER = {fetch:(url,init)=>reader.fetch(new Request(url,init),{SCOPE,SOURCE})}
            return observer.scheduled(event,{DB,PIN,READER})
          }
        }`},
      ...['reader.mjs','observer.mjs'].map(file=>({type:'ESModule',path:join(source,file)})),
    ],
    compatibilityDate:'2026-12-01',bindings:{PIN,SCOPE},d1Databases:['DB'],
    serviceBindings:{SOURCE:async req=>{
      if(req.method!=='GET'||req.url!=='https://source.invalid/v1/view') return new Response('',{status:403})
      try {
        return new Response(read(req.headers.get('x-challenge')))
      } catch {
        return new Response('',{status:503})
      }
    }},
    outboundService:()=>{throw new Error('Unexpected request')},
  }))
  try {
    const db = await mf.getD1Database('DB')
    const worker = await mf.getWorker()
    await db.prepare(readFileSync(join(source,'observer.sql'),'utf8')).run()
    for (let n=0;n<2;n++) {
      if(n) await new Promise(resolve=>setTimeout(resolve,61000))
      try {
        await worker.scheduled({cron:'* * * * *',scheduledTime:Date.now()})
      } finally {
        const {results} = await db.prepare('SELECT * FROM samples ORDER BY id').all()
        writeFileSync(join(output,String(n)),JSON.stringify(results[n] ?? null),{mode:0o600,flag:'wx'})
      }
    }
    const rows = ['0','1'].map(n=>JSON.parse(readFileSync(join(output,n))))
    const receipt = JSON.parse(readFileSync(join(directory,'receipt')))
    if(typeof receipt !== 'string') throw new Error()
    return report(rows,PIN,Date.now(),receipt)
  } finally {
    await mf.dispose()
  }
}

if(process.argv.length!==4 || process.argv[2]!=='--live-history') {
  throw new Error('Expected --live-history PRIVATE_TRIAL_DIRECTORY')
}
const result = await run(resolve(process.argv[3])).catch(()=>'review')
console.log(result)
if(!['candidate','historical'].includes(result)) process.exitCode=1

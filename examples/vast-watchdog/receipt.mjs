// Fixture only. The scheduled Worker owns dispatch. The laptop supplies no receipt.
import worker, {tick} from './worker.mjs'

const valid = n => Number.isSafeInteger(n) && n > 0
const requireMatch = ok => { if (!ok) throw Error('Unresolved fixture receipt') }

async function snapshot(provider) {
  const events = (await provider.prepare('SELECT * FROM provider_event LIMIT 2').all()).results
  const items = (await provider.prepare('SELECT * FROM fixture LIMIT 2').all()).results
  return {events,items}
}

async function unresolved(db, conflict) {
  if (conflict) await db.prepare('INSERT OR IGNORE INTO incident VALUES(1,unixepoch())').run()
  else await db.prepare("UPDATE lease SET state='unresolved',revision=revision+1 WHERE receipt IS NULL").run()
  throw Error('Unresolved fixture receipt')
}

async function observe(db,provider,lease,dispatch) {
  const {events,items}=await snapshot(provider)
  const e=events[0], item=items[0]
  if (events.length>1 || items.length>1 ||
      (e && !(valid(e.seq) && e.account===7 && e.launch_key===11 && e.user_agent===dispatch.tag &&
        valid(e.contract) && valid(e.created) && e.created>=dispatch.sent && e.created<lease.armed+75)) ||
      (item && !(valid(item.id) && item.label===lease.label)) ||
      (e && item && item.id!==e.contract)) return unresolved(db,true)
  if (e || item) {
    await db.prepare('INSERT INTO sighting(contract,event,created) VALUES(?,?,?)')
      .bind(e?.contract??item.id,e?.seq??null,e?.created??null).run()
    requireMatch(!await db.prepare('SELECT 1 FROM incident').first())
  }
  return {e,item}
}

export async function step(env, scheduled, now) {
  const {DB:db, PROVIDER:provider} = env
  requireMatch(env.MODE==='fixture' && provider && db && valid(scheduled) && valid(now) && now>=scheduled)
  const lease = await db.prepare('SELECT * FROM lease WHERE slot=1').first()
  if (!lease) return worker.scheduled({cron:'* * * * *',scheduledTime:scheduled*1000},{DB:db,MODE:'fixture'})
  const {mode,label,armed,deadline,receipt} = lease
  requireMatch(mode==='fixture' && /^v1-[0-9a-f]{32}$/.test(label) && valid(armed) && deadline===armed+300)
  if (lease.state==='instance_absent' || scheduled<armed) return
  requireMatch(!await db.prepare('SELECT 1 FROM incident').first())
  const dispatch = await db.prepare('SELECT * FROM dispatch WHERE slot=1').first()
  if (!dispatch) {
    if (receipt!==null || now>=armed+75 || now-scheduled>15) return unresolved(db,true)
    const {events,items}=await snapshot(provider)
    if (events.length || items.length) return unresolved(db,true)
    // Commit the attempt before crossing databases. No retry, even after a crash.
    const claimed=await db.prepare(
      "INSERT INTO dispatch VALUES(1,?,unixepoch(),'studio-v1/1 dispatch-'||lower(hex(randomblob(16)))) RETURNING tag"
    ).bind(scheduled).first()
    requireMatch(/^studio-v1\/1 dispatch-[0-9a-f]{32}$/.test(claimed?.tag))
    // The provider independently assigns the contract. Discard its reply completely.
    await provider.prepare('INSERT INTO request(label,user_agent) VALUES(?,?)')
      .bind(label,claimed.tag).run()
    return
  }
  if (receipt===null) {
    if (scheduled<armed+135) return
    const first=await db.prepare('SELECT * FROM observation WHERE ordinal=1').first()
    if (first && (scheduled<first.scheduled+60 || now<first.seen+45)) return
    const {e,item}=await observe(db,provider,lease,dispatch)
    if (!e || !item) return unresolved(db,!!first)
    await db.prepare('INSERT INTO observation VALUES(?,?,unixepoch(),?,?,?)')
      .bind(first?2:1,scheduled,e.seq,e.created,e.contract).run()
    if (!first) return
  } else {
    // An acknowledged removal can legitimately leave the audit as the only evidence.
    const {e}=await observe(db,provider,lease,dispatch)
    if (!e || e.contract!==receipt) return unresolved(db,true)
  }
  const state=await tick({DB:db,MODE:'fixture',PROVIDER:provider},now)
  requireMatch(!state || ['watching','acknowledged','checking_absence','instance_absent'].includes(state))
  return state
}

export default {
  async scheduled(event,env) {
    requireMatch(event.cron==='* * * * *')
    await step(env,Math.floor(event.scheduledTime/1000),Math.floor(Date.now()/1000))
  },
}

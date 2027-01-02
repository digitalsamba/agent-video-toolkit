// Scheduled fixture only. No provider credentials or caller-supplied receipt.
import worker from './worker.mjs'

export default {
  async scheduled(event, env) {
    if (env.MODE !== 'fixture' || event.cron !== '* * * * *') throw Error('Fixture only')
    const db = env.DB
    const scheduled = Math.floor(event.scheduledTime / 1000)
    if (!Number.isSafeInteger(scheduled) || scheduled <= 0) throw Error('Missing scheduled time')
    await db.prepare(
      'INSERT INTO scheduled_claim(slot,scheduled) SELECT h.slot,? FROM handoff h JOIN lease l USING(slot) ' +
      "WHERE h.slot=1 AND l.mode='fixture' AND l.receipt IS NULL AND h.committed<=?"
    ).bind(scheduled,scheduled).run()
    return worker.scheduled(event, {DB:db, MODE:'fixture'})
  },
}

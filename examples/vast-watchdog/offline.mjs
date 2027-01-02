// Drill only. Delay reads until the synthetic dispatch window has closed.
import observer from './observer.mjs'
export default {
  async scheduled(controller,env) {
    const now = Number(env.FIRST_TICK)
    if (env.MODE !== 'fixture' || !Number.isSafeInteger(now) || now <= 0) throw new Error('Invalid drill')
    if (controller.scheduledTime < now) return
    return observer.scheduled(controller,env)
  },
}

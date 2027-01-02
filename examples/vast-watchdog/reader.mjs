// Private service binding. No database, bearer token, public route or general fetch.
import {validate} from './observer.mjs'

const valid = value => { if (!value) throw new Error('Review required') }
const exact = (obj, keys) => valid(Object.keys(obj).sort().join(' ') === keys)
const positive = n => Number.isSafeInteger(n) && n > 0
const headers = {'Cache-Control':'no-store'}

async function read(source, scope) {
  const challenge = crypto.randomUUID().replaceAll('-', '')
  const response = await source.fetch('https://source.invalid/v1/view',{
    method:'GET', redirect:'manual', headers:{'X-Challenge':challenge},
    signal:AbortSignal.timeout(14000),
  })
  valid(response.status === 200 && !response.redirected)
  const view = await response.json()
  exact(view,'challenge creation deletion inventory pin')
  const {creation:c, deletion:d, inventory} = view
  valid(view.pin === scope.pin && view.challenge === challenge && c.account === scope.account
    && c.key === scope.launch_key && c.user_agent === scope.user_agent
    && c.at >= scope.start && c.at < scope.end && Array.isArray(inventory))
  if (d === null) {
    valid(inventory.length === 1)
    exact(inventory[0],'id name')
    valid(inventory[0].id === String(c.contract) && inventory[0].name === scope.label)
  } else valid(inventory.length === 0)
  return {creation:c, deletion:d, label:d === null ? scope.label : null}
}

export default {
  async fetch(request, {SOURCE, SCOPE}) {
    try {
      const challenge = request.headers.get('X-Challenge')
      valid(request.method === 'GET' && request.url === 'https://reader.invalid/v1/sample'
        && request.body === null && /^[a-f0-9]{32}$/.test(challenge))
      const scope = JSON.parse(SCOPE)
      exact(scope,'account end label launch_key pin start user_agent')
      const {pin,start,end} = scope
      const started = Date.now()
      valid(typeof pin === 'string' && /^[a-f0-9]{64}$/.test(pin)
        && positive(scope.account) && positive(scope.launch_key)
        && typeof scope.label === 'string' && /^v1-[0-9a-f]{32}$/.test(scope.label)
        && positive(start) && positive(end) && start < end && end <= start + 120
        && started >= (end + 60) * 1000)
      const evidence = await read(SOURCE,scope)
      valid(JSON.stringify(evidence) === JSON.stringify(await read(SOURCE,scope)))
      const sample = {pin,challenge,started,finished:Date.now(),evidence}
      validate(sample,pin,challenge,started,Date.now())
      return Response.json(sample,{headers})
    } catch {
      return new Response(null,{status:503,headers})
    }
  },
}

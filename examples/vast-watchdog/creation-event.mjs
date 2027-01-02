// Offline only. No listener, database access or deletion authority.
// The envelope is documented. The instance_id and label keys are hypothetical.
const utf8 = new TextEncoder()
const positive = n => Number.isSafeInteger(n) && n > 0

export async function inspectCreation(headers, raw, expected, now) {
  const {secret, account, armed, deadline, label} = expected
  const stamp = headers.get('X-Vast-Timestamp')
  const signature = headers.get('X-Vast-Signature-256')
  if (typeof secret !== 'string' || !secret || !positive(account) ||
      !positive(armed) || !positive(deadline) || deadline <= armed || deadline-armed > 900 ||
      typeof label !== 'string' || !/^v1-[a-f0-9]{32}$/.test(label) ||
      !positive(now) || !(raw instanceof Uint8Array) || raw.length > 65536 ||
      !/^[1-9][0-9]{9}$/.test(stamp) || Math.abs(now-Number(stamp)) > 300 ||
      !/^sha256=[0-9a-f]{64}$/.test(signature)) return 'reject'

  const key = await crypto.subtle.importKey('raw', utf8.encode(secret),
    {name:'HMAC', hash:'SHA-256'}, false, ['verify'])
  const prefix = utf8.encode(stamp + '.')
  const input = new Uint8Array(prefix.length + raw.length)
  input.set(prefix)
  input.set(raw, prefix.length)
  const mac = Uint8Array.from(signature.slice(7).match(/../g), pair => parseInt(pair,16))
  if (!await crypto.subtle.verify('HMAC',key,mac,input)) return 'reject'

  let event
  try {
    event = JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(input.subarray(prefix.length)))
  } catch {
    return 'reject'
  }
  if (!event || event.user_id !== account || event.notif_type !== 'instance_created' ||
      typeof event.event_id !== 'string' || !event.event_id.trim() ||
      event.event_id !== headers.get('X-Vast-Event-Id') ||
      !Number.isFinite(event.timestamp) || event.timestamp < armed ||
      event.timestamp > now+1 || event.timestamp >= deadline) return 'reject'
  if (event.data_truncated !== false || !positive(event.data?.instance_id) ||
      typeof event.data?.label !== 'string') return 'incomplete'
  if (event.data.label !== label) return 'reject'
  return 'candidate_only'
}

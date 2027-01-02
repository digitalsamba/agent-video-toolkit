import {report} from './observer.mjs'

// Only compare the provider's separately retrieved synthetic receipt after the controller returns.
// All times except the provider and intent timestamps are milliseconds.
export function offlineReport(rows, scope, disconnected, reconnected, provider, now=Date.now()) {
  try {
    if (![disconnected,reconnected,now].every(Number.isSafeInteger)
        || disconnected <= 0 || disconnected >= scope.start*1000
        || scope.start !== provider.created || provider.created >= scope.end
        || provider.visible !== provider.created+70 || provider.pin !== scope.pin
        || reconnected > now || provider.slot !== 1
        || report(rows,scope.pin,now,String(provider.contract)) !== 'candidate') return 'review'
    for (const row of rows) {
      const {started,finished,evidence:{creation:c,label}} = JSON.parse(row.sample)
      if (row.tick < Math.max(scope.end+60,provider.visible)*1000 || started <= disconnected
          || finished >= reconnected || row.recorded*1000 >= reconnected
          || c.at !== provider.created || c.key !== scope.launch_key || c.account !== scope.account
          || c.user_agent !== scope.user_agent || label !== scope.label) return 'review'
    }
    return 'observed offline'
  } catch {
    return 'review'
  }
}

// Read only aggregate reports produced by wrangler d1 execute --json.
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

function single(report) {
  if (!Array.isArray(report) || report.length!==1 || report[0]?.success!==true ||
      !Array.isArray(report[0].results) || report[0].results.length!==1) return null
  return report[0].results[0]
}

export function passed(controller,provider) {
  const c=single(controller), p=single(provider)
  return c?.controller_passed===1 && c.state==='instance_absent' &&
    p?.requests===1 && p.creations===1 && p.remaining===0
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  let ok=false
  try {
    if (process.argv.length===4)
      ok=passed(...process.argv.slice(2).map(file=>JSON.parse(readFileSync(file,'utf8'))))
  } catch { /* No private paths or report contents in diagnostics. */ }
  console.log(JSON.stringify({fixture_passed:ok,live_enabled:false}))
  process.exitCode=ok ? 0 : 1
}

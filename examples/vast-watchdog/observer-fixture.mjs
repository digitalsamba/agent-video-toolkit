// Synthetic scheduled entry. No service binding, credentials or provider calls.
import observer from './observer.mjs'
export const PIN = 'a'.repeat(64)
export function fixture(challenge, now) {
  return {pin:PIN, challenge, started:now, finished:now, evidence:{
    creation:{seq:1, account:7, key:11, at:1700000000, contract:42, created:true,
      user_agent:'studio-v1/1 dispatch-' + 'b'.repeat(32)},
    deletion:null, label:'v1-' + 'c'.repeat(32),
  }}
}
export default {
  scheduled(controller, {DB, MODE}) {
    if (MODE !== 'fixture') throw new Error('Fixture disabled')
    return observer.scheduled(controller, {DB, PIN, READER:{
      async fetch(url, init) {
        if (url !== 'https://reader.invalid/v1/sample' || init.method !== 'GET'
            || init.redirect !== 'manual') throw new Error('Unexpected request')
        return Response.json(fixture(init.headers['X-Challenge'], Date.now()))
      },
    }})
  },
}

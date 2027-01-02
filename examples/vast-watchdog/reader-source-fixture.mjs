// Private simulated provider. A single delayed synthetic creation with a database-chosen ID.
export default {
  async fetch(request,{PROVIDER}) {
    const challenge = request.headers.get('X-Challenge')
    if (request.method !== 'GET' || request.url !== 'https://source.invalid/v1/view'
        || request.body !== null || !/^[a-f0-9]{32}$/.test(challenge)) return new Response(null,{status:403})
    const row = await PROVIDER.prepare(
      'SELECT contract, created, pin FROM trial WHERE slot=1 AND unixepoch() >= visible'
    ).first()
    if (!row) return new Response(null,{status:503})
    return Response.json({
      challenge,pin:row.pin,creation:{seq:1,account:7,key:11,at:row.created,contract:row.contract,
        created:true,user_agent:'studio-v1/1 dispatch-'+'b'.repeat(32)},
      deletion:null,inventory:[{id:String(row.contract),name:'v1-'+'c'.repeat(32)}],
    },{headers:{'Cache-Control':'no-store'}})
  },
}

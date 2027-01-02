# Vast V1 cleanup watchdog

Experimental supplement to [V1](../../docs/projects/gpu-providers/ROADMAP.md). The scheduled Worker reads one private D1 slot every minute. No HTTP handler, rental capability, public URL or persistent volume operations. The checked-in configuration uses a synthetic instance and needs no secrets. General starts and the live trial remain disabled.

## Verify locally

From the repository root with Node 24, use a scratch installation for the optional Cloudflare runtime checks.

```sh
node --test examples/vast-watchdog/test.mjs
npm install --prefix scratch/vast-watch-tools wrangler@4.177.0 miniflare@5.20261217.1
cp examples/vast-watchdog/runtime.mjs scratch/vast-watch-tools/
cd examples/vast-watchdog
node ../../scratch/vast-watch-tools/runtime.mjs
../../scratch/vast-watch-tools/node_modules/.bin/wrangler deploy --dry-run --outdir ../../scratch/vast-watch-tools/out
```

The runtime test advances the fixture deadline into the past and intercepts all outbound traffic, including the simulated destroy path. The unit tests also cover the later absence checks.

## Hosted synthetic drill

If the browser is on a different device, use `wrangler login --device --browser=false --use-keyring --scopes account:read user:read workers_scripts:write d1:write`. Approve the short-lived code on Cloudflare's verification page. Check the account with `wrangler whoami`. Keep authorization details private.

Use a fresh D1 database and an unused Worker name on the intended account. Never overwrite another deployment. Use Wrangler from above as `wrangler`. Copy wrangler.toml to ignored wrangler.private.toml and replace the placeholder database ID with the result of the create command. Keep fixture mode and leave all secrets unset.

```sh
wrangler d1 create studio-vast-watchdog-v1
wrangler d1 execute DB -c wrangler.private.toml --remote --file schema.sql
wrangler deploy -c wrangler.private.toml
```

Confirm the deploy output lists the one-minute schedule. On a new account an upload can succeed while the schedule fails with Cloudflare error 10063. Open the account's Workers overview to initialize its workers.dev subdomain. Keep workers_dev and preview_urls disabled. Retry only `wrangler triggers deploy -c wrangler.private.toml` and confirm the schedule.

### Wait for scheduled checks

[Trigger propagation](https://developers.cloudflare.com/workers/configuration/cron-triggers/) can take 15 minutes. Query the fresh database until ready is 1. No row means the first check has yet to arrive.

```sh
wrangler d1 execute DB -c wrangler.private.toml --remote --command "SELECT ready, gap, unixepoch()-last_seen AS age FROM readiness"
```

D1 requires two consecutive one-minute scheduled events, each recorded within 15 seconds of schedule, with an observed gap of 45 to 75 seconds. Arm within 30 seconds of the latest check. A stale check aborts the insert. Read the slot before retrying an uncertain submission. Never issue a second insert into a consumed slot.

```sh
wrangler d1 execute DB -c wrangler.private.toml --remote --file drill.sql
wrangler d1 execute DB -c wrangler.private.toml --remote --command "$(cat report.sql)"
```

The insertion creates both the lease and synthetic instance atomically. Readiness is only required to arm the fixture. The Worker records the first lease observation once. Repeat the read-only report until the instance is absent. A pass requires the first watching check within 75 seconds and before the two-minute deadline, a deletion attempt from zero to 75 seconds after the deadline, an acknowledgement, two subsequent absence checks at least 60 seconds apart and an empty fixture. The 75 seconds allow one scheduled interval and 15 seconds of delay for this test. They do not bound real charges.

After the drill set `crons = []` in the private configuration and run `wrangler triggers deploy -c wrangler.private.toml`. Verify the schedule is empty. Keep the consumed slot for review. Never disable a monitor with outstanding real resources.

At one check per minute, 1,440 invocations per day and a few thousand row operations fit [Workers Free](https://developers.cloudflare.com/workers/platform/pricing/) and [D1 Free](https://developers.cloudflare.com/d1/platform/pricing/) if shared quotas remain available. Measure CPU on the hosted path. Free Workers have 10 ms CPU per invocation. Paid starts at USD 5 per account per month. A missed tick or provider outage can extend spending indefinitely.

## Before any real use

* Require a separate reviewed trial, a provider deadline, disposable disk only, bounded storage and traffic, an independent receipt source, tested alert delivery and a recovery operator. Validate the [Vast API](https://docs.vast.ai/api-reference/instances/destroy-instance) schema and a dedicated least-privilege credential in observe mode first. No credentials in SQL, logs or source.
* A future launcher must reserve a fresh slot with the exact v1 label and absolute deadline before dispatch, wait for a fresh ready tick and persist the positive integer receipt once. The D1 mode must match the deployment. Observe can only report would_destroy. Destroy requires the matching ID and label in a complete inventory. A lost create reply cannot be recovered safely by label alone.
* Missing receipts, conflicts, failed inventory or uncertain deletion require operator attention. Failed scheduled events alone do not page anyone. Check for stale heartbeats independently. Retry only an exact match. An unacknowledged disappearance stays open. After acknowledgement require two complete absence checks at least 60 seconds apart.
* instance_absent covers instance inventory only. Reconcile storage, traffic, final billing and the local journal independently before releasing a hold. Never substitute this timer for provider expiry or apply it to historical leases.

## If the rental reply is lost

The read-only [Vast notification catalogue](https://docs.vast.ai/api-reference/notifications/list-notification-types) listed `client:instance_created` as released on 1 January 2027. [Delivery documentation](https://docs.vast.ai/guides/reference/notification-webhooks) allows missing or truncated data. It does not establish that a creation event carries an immutable instance ID and the original label. The webhook test event has no structured data.

[The offline inspector](creation-event.mjs) verifies synthetic signatures over the timestamp and original bytes, checks account, event identity and timing, and treats the example fields as hypothetical. A match is a candidate only. No listener is deployed. No event can supply the Worker with a receipt. A future integration needs evidence for the actual event fields, a separate authenticated receiver, durable event deduplication, conflict handling and tests for missing delivery. Keep unresolved leases open and never retry creation based on silence.

## Independent email alarm

This is an opt-in fixture drill. [Healthchecks.io](https://healthchecks.io/docs/) monitors missing pings outside Cloudflare. A failure signal can report an error while the Worker still runs. Silence covers a stopped cron, a crash or network loss. An email cannot stop a rental. Do not rely on an untested first ping.

1. Use a new Healthchecks check with a simple one-minute period and one-minute grace. Enable a verified email integration and keep the check unpaused with no filters. Use the UUID ping URL for this check alone. Do not paste it in chat, logs, source control or command arguments.
2. Use a fresh Worker and database as above, initially with an empty cron array and `ALERTS = "healthchecks"` alongside fixture mode. In Cloudflare, select the Worker, Settings, Variables and Secrets, Add, then type Secret. Store the full ping URL as `HC_PING_URL` and deploy. See [Cloudflare secrets](https://developers.cloudflare.com/workers/configuration/secrets/).
3. Verify that Wrangler lists the binding as a secret. A plain text variable with the same name is visible to dashboard readers. Correct its type before testing. Keep the URL out of output. Deploy only the one-minute trigger with the dedicated private configuration. Do not seed a rental. Wait for two fresh pulses and two matching accepted deliveries. Confirm the check is Up in Healthchecks. Empty POSTs carry no instance or account details. The UUID is a secret in the request URL. Keep request tracing and URL logging off.
4. Verify there is no lease in this drill database. Disable its trigger. Observe the last accepted ping, wait for the missing-ping email and confirm the recipient received it. Allow for schedule propagation. Measure delay from the last accepted ping. Never silence the only monitor protecting a real resource.
5. For a recovery test restore the schedule and confirm the Up notification. At sign-off disable the test schedule and pause its Healthchecks check once pings cease. Keep the delivery evidence private. Pausing an alert on the test database does not qualify any production route.

Use these aggregate checks with the private alert configuration. The first two drills predate this table.

```sh
wrangler d1 execute DB -c alert.private.toml --remote --command "SELECT healthy,count(*) AS n,unixepoch()-max(accepted) AS age_s FROM alert_delivery GROUP BY healthy"
wrangler d1 execute DB -c alert.private.toml --remote --command "SELECT count(*) AS leases FROM lease"
```

[Healthchecks ping responses](https://healthchecks.io/docs/http_api/) can return 200 when a check is unknown or rate limited. Only an exact OK body after trimming whitespace counts. D1 records successful HTTP delivery, which cannot establish inbox delivery. A failed monitor request cannot veto the cleanup attempt.

## Exposure if the controller and watchdog both fail

From the repository root run `uv run tools/vast_exposure.py --live-catalog` to compare current 30 GB Blender offers. This read-only screen uses the existing marketplace shape filters. It reports the lowest hourly rate and the lowest estimated running cost to a listed end date among priced rows. The scenarios exclude bandwidth and post-stop disk. Separate examples price a GB in each direction and 24 hours of stopped disk at the quoted storage component. Actual usage and retention are unknown. Rates are rounded up to a millionth of a dollar for display.

The [rental FAQ](https://docs.vast.ai/guides/reference/faq/instances) describes possible extensions. [Vast pricing](https://docs.vast.ai/guides/instances/pricing) includes metered traffic and continued disk charges after stopping. Even a short offer cannot establish maximum liability. The tool always reports an unknown maximum and leaves starts disabled. Never deduct these scenarios from or release prior holds.

### Evidence needed to reconsider

* Obtain a redacted signed example or a provider specification for the renter creation event. Require the authoritative ID, original label, account, event time and an unambiguous binding to one reserved request. The [creation API](https://docs.vast.ai/api-reference/instances/create-instance) returns a contract ID on success. A lost response requires another source. [Historical charges](https://docs.vast.ai/api-reference/billing/show-charges) support later reconciliation only.
* Confirm a provider-enforced, non-extendable deadline covering stalled boot and disconnection. Require a hard limit on residual disk and network liability or an all-inclusive provider cap. A quote, account balance, notification or request timeout cannot stand in for one.
* Independently verify the missed-ping and recovery emails, then require separate trial authority. No monitoring setting grants permission to rent.

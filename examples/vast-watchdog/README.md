# Vast V1 cleanup watchdog

Experimental supplement to [V1](../../docs/projects/gpu-providers/ROADMAP.md). The scheduled Worker reads one private D1 slot every minute. No HTTP handler, rental capability, public URL or persistent volume operations. The checked-in configuration uses a synthetic instance and needs no secrets. General starts and the live trial remain disabled.

## Verify locally

From the repository root with Node 24, use a scratch installation for the optional Cloudflare runtime checks.

```sh
node --test examples/vast-watchdog/test.mjs examples/vast-watchdog/receipt-test.mjs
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

## Controller loss after a committed handoff

The [scheduled fixture](loss.mjs) tests whether Cloudflare can finish cleanup after the controller exits. The controller writes an intent with no receipt, checks it, then commits a separate handoff. A trigger creates one synthetic instance in the same transaction as the handoff. The controller can exit at that point. The scheduled Worker reads the handoff, records the schedule time and attaches the receipt in one transaction. It then uses the normal watchdog deadline, identity and absence checks. The Worker accepts only fixture mode and passes no credentials to the watchdog.

**Scope of the proof.** The dispatch transaction models an independent source that already has the provider reply. Vast and D1 cannot share that transaction. If a real creation succeeds and the reply never reaches a durable receiver, the matching label alone cannot authorise deletion. Keep that case open. The drill assumes trusted D1 writers. Database administrators can simulate a scheduled claim. The record distinguishes the normal scheduled path from a direct receipt update and provides timing evidence.

The Node tests kill a separate controller process before dispatch, mid-transaction and after commit. Only the committed case can attach the receipt and finish. The Miniflare test runs the scheduled claim and advances a test clock through deletion and both absence checks. Only the hosted run measures scheduled delivery.

### Run the hosted fixture once

1. Use a fresh Worker name and D1 database on the intended account. In an ignored private configuration set `main = "loss.mjs"`, `MODE = "fixture"`, no public or preview URLs, one D1 binding and no secrets. Start with an empty schedule. Install [schema.sql](schema.sql), [loss-schema.sql](loss-schema.sql) and [loss-schedule.sql](loss-schedule.sql) in order before enabling the one-minute schedule. The last file enforces a scheduled claim and protects the recorded observations. Keep existing databases and historical evidence separate.
2. Follow the [readiness check](#wait-for-scheduled-checks). Require a fresh pair of on-time observations and an empty slot. Run [loss-intent.sql](loss-intent.sql) once. Verify one pending fixture lease with a null receipt and no fixture or handoff. Immediately execute [loss-dispatch.sql](loss-dispatch.sql) once and exit the controller. An uncertain reply consumes the attempt. Never repeat dispatch.
3. From a separate observer run only [loss-report.sql](loss-report.sql). It omits identifiers. Require `loss_passed=1`, zero remaining fixtures and the final state `instance_absent`. The two-minute deadline starts at intent. Receipt recovery and the first watching check must occur within 75 seconds of arming. Allow 15 seconds from scheduled time to recovery. The first deletion attempt must be within 75 seconds after the deadline, followed by acknowledgement and two complete empty checks at least 60 seconds apart. A failed inventory resets the absence interval.
4. An early tick between intent and dispatch can record a pending state. Treat that timing run as inconclusive even if cleanup later succeeds. Missing evidence, identity conflicts and failed checks require review. Once the synthetic fixture is gone and the report is saved, remove the test trigger and verify zero schedules and both URL flags disabled. Keep the consumed slot for inspection.

This fixture has no Healthchecks binding. It tests neither notification delivery nor a real machine, disk, transfer charge or provider deadline.

## Lost reply before receipt persistence

The [independent dispatch exercise](receipt.mjs) moves the simulated request itself off the laptop. It uses two private D1 databases. The controller cannot commit a receipt in the same transaction as the synthetic provider. An operator writes only a new intent and exits. A scheduled invocation commits the one permitted attempt before contacting the simulated provider. The provider assigns its own random contract ID and timestamp. The controller discards the reply and cannot repeat the request, even if a crash happened before delivery.

A separate audit event links the contract to a per-request tag. Two observations must agree on account, launch key, tag, event, contract, time and the sole visible instance with its exact label. The first observation starts at least 60 seconds after the 75-second dispatch window. The second requires a scheduled time at least a minute later and a gap of at least 45 seconds after the first observation. Only a fixture can attach a receipt this way. A conflict prevents attachment. Missing evidence leaves the attempt consumed. The original five-minute shutdown deadline never moves.

### Repeat on Cloudflare

1. Use a fresh Worker and two unused databases. Bind `DB` to the controller database and `PROVIDER` to the synthetic provider database. Install [schema.sql](schema.sql) then [receipt-schema.sql](receipt-schema.sql) and [receipt-evidence.sql](receipt-evidence.sql) on `DB`. Install only [receipt-provider.sql](receipt-provider.sql) on `PROVIDER`. Set `main = "receipt.mjs"`, fixture mode and the one-minute schedule. Leave public and preview URLs off. Supply no credentials or other bindings.
2. Confirm two on-time pulses and an empty lease, request log, audit and inventory. Within 20 seconds of the latest pulse execute [receipt-intent.sql](receipt-intent.sql) once on `DB` and exit. Never retry an uncertain insertion. A reserved slot without a provider event needs review.
3. Use only [the controller report](receipt-report.sql) on `DB` and [the provider report](receipt-provider-report.sql) on `PROVIDER` to observe progress. Require `controller_passed=1`, exactly one request, one creation and zero remaining fixtures. This includes a watching check before the deadline, a deletion attempt within 75 seconds of expiry and two empty readings at least 60 seconds apart. Remove the schedule after confirming closure. Verify both URL flags are disabled. Keep the records for review.

Save both aggregate reports from the same run with `wrangler d1 execute --remote --json` in a private folder. Check the files together with `node receipt-verdict.mjs controller.json provider.json`. This offline command requires one successful result per report, a passing controller and provider counts of one request, one creation and zero remaining instances. It cannot authenticate files, check account identity or detect mixed runs. Keep the two bindings pinned to that run throughout the check.

The provider model stores an audit event and an instance together. Test doubles also exercise delayed audit visibility and a lost response after commit. The two databases share a Cloudflare account and trust its administrators. This test cannot establish Vast audit delivery, protection against forged client headers, a provider deadline, residual storage costs or notification delivery.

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

## Independent contract lookup

Run the following from the toolkit root with the existing primary and recovery credentials. The optional journal is the original private Blender worker database. Keep the audit response private. It can contain unrelated account, key and network information.

```sh
uv run tools/vast_receipts.py --live-history
uv run tools/vast_receipts.py --live-history --journal "$JOURNAL"
uv run tools/vast_exposure.py --live-catalog --loss-screen
```

[The official audit command](https://docs.vast.ai/cli/reference/show-audit-logs) lists account activity. The read-only helper follows the v1 audit endpoint used by Vast CLI 1.15.1. It compares creation and deletion events from two distinct keys for the same account. Only aggregate counts go to stdout. Changes to the route list, unclear pagination, different snapshots and an unfamiliar account fail review. For a journal comparison at least one receipt must match. A match in a worker lifetime is a historical cross-check. It cannot determine which unreceipted request created an instance. An audit delete event records a request. Always check resource inventory separately.

For a **future single public trial**, the tested Python helpers in [vast_receipts.py](../../tools/vast_receipts.py) define a stricter procedure. They are separate from the deployed Worker.

1. Before dispatch use the recovery client to record an empty inventory and the account's rental event baseline. Pin the expected numeric account and launch key IDs independently, the fresh random V1 label and a dispatch window of at most 120 seconds. Reserve that key for the single attempt. Persist the intent independently of the laptop before attempting creation. The helper returns an in-memory object only. It also generates a fresh 128-bit random value in `intent.user_agent`. Before any separately approved experiment, persist that exact value with the intent. The intended sender must use the value as the User-Agent of that single creation request only. No live sender is wired to this helper.
2. On loss of the reply never repeat the create. Once the dispatch window closes, allow at least 60 seconds for delayed records. This is a review delay with no provider latency guarantee. Use the recovery client to require exactly one new creation with matching account, launch key, exact User-Agent, time and previously unseen contract ID. Check both snapshots against an inventory containing only that ID and exact label.
3. Treat the result as a candidate for review. The creation audit lacked an immutable request label in the observed history. No candidate can write a receipt or initiate deletion. Keep missing, delayed, conflicting or overlapping records unresolved. Do not send the full account log or general API credentials to the Worker.

### Observed request metadata

On 2 January 2027 the two keys agreed on 14 historical creations. All 14 audit records carried the same default client User-Agent and none carried a unique dispatch value. The [create response](https://docs.vast.ai/api-reference/instances/create-instance) identifies the new contract on success. We found no documented create request field that guarantees replay of the original result. Never repeat a create to recover the ID.

Treat a custom User-Agent as a correlation hint. Clients can supply or copy it. Custom values could be changed, omitted or truncated in the audit history. The [read-only checker](../../tools/vast_receipts.py) recognises only the exact expected format, omits other agent strings and rejects missing or changed tags during candidate lookup. A [supervised no-op on 2 January 2027](../../docs/projects/gpu-providers/HANDOFF.md#live-request-tag-verification) preserved one custom tag. Two lookups without the saved receipt returned its contract ID. This is one observation with a successful create reply. It gives no guarantee for a failed or delayed reply. The synthetic Worker has no real provider client for dispatch.

For a completed single trial on an otherwise idle account, `review_closed_trial(primary, recovery, intent, receipt)` compares both account histories against the pre-dispatch baseline. Supply separate credentials, the original private intent and the saved receipt as a decimal string. Wait at least 60 seconds after the dispatch window closes. Require exactly one additional tagged creation and one later deletion of the same contract, plus two empty inventories. Both histories must remain unchanged across the inventory checks. On a transient error allow a cooldown before retrying the reads. The result contains only flags. The check cannot reconstruct the original inventory label after deletion, verify earlier observations or settle charges. Additional activity means manual review.

## Private read-only observer

[observer.mjs](observer.mjs) has only a scheduled entry. It can write its own evidence database. It cannot reach the controller journal or perform a Vast operation. Its only request is a GET to a private service binding called `READER`. Keep that binding separate from every provisioner and cleanup service. The observer has no provider credential. A failed scheduled event calls for review and does not send an email.

The [independent reader](#independent-reader-and-controller-disconnection) checks a private source against a fixed scope. Pin [fingerprint(intent)](../../tools/vast_observer.py) separately as `PIN` on the observer. The digest binds the baseline. It cannot authenticate a dishonest source. Keep both services private and review their implementations and clocks.

For each run use a new private D1 database with [observer.sql](observer.sql). Keep public and preview URLs off. Use one-minute ticks. The Worker records an empty row before requesting evidence. A failed or interrupted read leaves the row unresolved. The Worker limits each database to 20 attempts. Stop the trigger after the exercise. Treat a missing first tick, silence, stale evidence, a gap over 70 seconds, mismatches or any unfinished row as a reason to investigate. Monitor silence separately.

Read all rows in ID order privately and pass them to `report(rows, PIN, Date.now(), receipt)`. Supply the original decimal receipt string only after saving the separate observations. Without that argument the report checks agreement alone. Two identical observations must span at least 60 seconds from the first completion to the last start. The newest must be within two minutes. A candidate still requires review. Historical means a matching later deletion event and empty inventories. Neither result authorises adoption, shutdown, another launch or release of funds.

### Reproduce the checks

* Run `node --test examples/vast-watchdog/*test.mjs` with Node 24. For a hosted simulation copy only the observer module, [fixture entry](observer-fixture.mjs) and schema into a fresh private Worker project. Use `main = "observer-fixture.mjs"`, `MODE = "fixture"` and only the isolated `DB` binding. The fixture supplies a synthetic reader, pin and contract 42. Check the report before and after removing the trigger. Verify zero schedules and disabled public and preview URLs.
* For local read-only verification, use a private ignored trial directory containing `baseline` as a JSON serialisation of the original Intent and `receipt` as a JSON string. Use the existing local recovery key. Copy [observer-local.mjs](observer-local.mjs) beside a private Miniflare 5 installation. From the repository root run `node PATH/observer-local.mjs --live-history scratch/PRIVATE_TRIAL`. Allow at least 65 seconds. The harness writes sensitive evidence into a fresh private subdirectory before opening the receipt. Keep it out of Git. The local adapter restricts transport to account, audit and inventory GET requests with redirects disabled.
* The local harness depends on the laptop. The hosted fixture has no live source. Before any independent live deployment, provide a separately secured off-laptop reader with verified restricted access, provision the original intent independently and test missed-check alerts. Never put either existing general-purpose key into the Worker. [Vast permissions](https://docs.vast.ai/api-reference/permissions) list routes available even to restricted keys, including adding an SSH key. Enforce GET-only access outside the Worker and keep the credential behind that boundary.

### Independent reader and controller disconnection

The scheduled observer now has a [separate reader](reader.mjs). Only the observer has the evidence database. Give the reader an immutable JSON `SCOPE` from [scope(intent)](../../tools/vast_observer.py) and a private service binding called `SOURCE`. It accepts a GET for one sample, generates two independent challenges and obtains two views. The caller cannot select a destination, operation, label or account. The observer retains the original intent digest independently. Keep the scope private. The reader receives normalised account, key and contract identifiers. Restrict access to evidence and define retention before any live deployment.

The source contract is GET `https://source.invalid/v1/view` through the service binding, with a fresh `X-Challenge` header and no body. A trusted source must resolve its own pinned intent and call `read_view(intent, challenge, key)`. This checks the complete history against the baseline and rejects unrelated inventory before returning a projection. Errors return no provider detail. The reader checks the tag, key, window, inventory and agreement of both projections. The local harness runs this chain with a local Python subprocess. No live source is hosted. An off-laptop source still needs a private authenticated connection and a separately protected credential. Do not expose a public route or move either existing key into a Worker.

For an isolated disconnection exercise use three new private Workers with public and preview URLs disabled. Supply no Vast credentials, private intent or real account data.

1. Give [the simulated provider](reader-source-fixture.mjs) only a new database named `PROVIDER` with [this schema](reader-source.sql). Bind it as the reader's `SOURCE`. Use a fresh 64-character lowercase hex pin, account 7, launch key 11, label `v1-` plus 32 c characters and User-Agent `studio-v1/1 dispatch-` plus 32 b characters. Set a future start and an end 20 seconds later, both in Unix seconds.
2. Give [the scheduled entry](offline.mjs) only its own fresh observer database, the reader as `READER`, the same `PIN`, fixture mode and `FIRST_TICK` in milliseconds at least 60 seconds after the end. Warm the one-minute schedule before arming.
3. Insert one fixture row with slot 1, created equal to start, visible 70 seconds later and the shared pin. Let the database choose the ID. Record the controller exit time and exit before start. The simulation preloads a hidden row. It does not submit a delayed rental. Wait without polling for at least three eligible ticks.
4. Record reconnection time before reading anything. Save all observer rows in ID order, disable the trigger and verify private access settings on all three Workers. Read the separate provider row only after saving the evidence. Run [offlineReport](offline-report.mjs) on every observation from the disconnected interval using exit and reconnection times in milliseconds. Require a fresh passing result and also check the full set with `report` for late conflicts. Missing, stale or inconsistent evidence requires review.

This isolates the controller process. It leaves the laptop's network settings unchanged. The source and reader remain on the same cloud platform. This exercise cannot prove independence from a Cloudflare outage, a real provider response loss, automatic cleanup or delivery of an alert.

## Provider limits to confirm

The wider screen queries verified, rentable single GPUs with at least 23000 MB VRAM, a 30 GB allocation and at least 20 minutes remaining. It runs separate searches for 20 to 60 minute listings, free disk and free traffic. Results can overlap. Treat 100 results as potentially truncated. The checks use both remaining time and the absolute offer end date. A match still leaves the maximum unknown.

[Vast billing](https://docs.vast.ai/guides/reference/billing) allows a negative balance and continued storage billing after compute stops. A small prepaid credit balance or disabling automatic top-ups cannot establish an all-inclusive ceiling. Do not change payment settings to simulate a cap.

### Draft question for provider support

> We are evaluating one on-demand GPU with disposable local disk. Can the renter set a non-extendable deadline before boot and a hard total USD limit covering compute, disk after stop, upload, download and delayed charges if the controller disconnects? Which documented request and receipt fields enforce these limits, and when is disk billing guaranteed to end?
>
> If a create response is lost, can a separate read-only key retrieve a unique request identifier paired with the resulting contract ID? Which retention and delivery guarantees apply to creation audit entries, including a stalled boot? We need to distinguish a delayed event from a request that never created a contract.

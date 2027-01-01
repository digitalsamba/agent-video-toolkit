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

Confirm the deploy output lists the one-minute schedule before seeding. On a new account an upload can succeed while the schedule fails with Cloudflare error 10063. Open the account's Workers overview to initialize its workers.dev subdomain. Keep workers_dev and preview_urls disabled. Retry only `wrangler triggers deploy -c wrangler.private.toml` and confirm the schedule.

```sh
wrangler d1 execute DB -c wrangler.private.toml --remote --file drill.sql
wrangler d1 execute DB -c wrangler.private.toml --remote --command "SELECT state, checked, attempted-deadline AS delay_s, acknowledged, absent FROM lease"
```

[Trigger propagation](https://developers.cloudflare.com/workers/configuration/cron-triggers/) can take 15 minutes. A late first tick may skip the watching phase. Expect watching, deleting, acknowledged, checking_absence and instance_absent. Compare the attempt timestamp with the deadline. After the drill disable the cron by deploying with an empty crons array in the private configuration. Keep the consumed slot for review. Never disable a monitor with outstanding real resources.

At one check per minute, 1,440 invocations per day and a few thousand row operations fit [Workers Free](https://developers.cloudflare.com/workers/platform/pricing/) and [D1 Free](https://developers.cloudflare.com/d1/platform/pricing/) if shared quotas remain available. Measure CPU on the hosted path. Free Workers have 10 ms CPU per invocation. Paid starts at USD 5 per account per month. A missed tick or provider outage can extend spending indefinitely.

## Before any real use

* Require a separate reviewed trial, a provider deadline, disposable disk only, bounded storage and traffic, an independent receipt source, tested alert delivery and a recovery operator. Validate the [Vast API](https://docs.vast.ai/api-reference/instances/destroy-instance) schema and a dedicated least-privilege credential in observe mode first. No credentials in SQL, logs or source.
* A future launcher must reserve a fresh slot with the exact v1 label and absolute deadline before dispatch, wait for a fresh ready tick and persist the positive integer receipt once. The D1 mode must match the deployment. Observe can only report would_destroy. Destroy requires the matching ID and label in a complete inventory. A lost create reply cannot be recovered safely by label alone.
* Missing receipts, conflicts, failed inventory or uncertain deletion require operator attention. Failed scheduled events alone do not page anyone. Check for stale heartbeats independently. Retry only an exact match. An unacknowledged disappearance stays open. After acknowledgement require two complete absence checks at least 60 seconds apart.
* instance_absent covers instance inventory only. Reconcile storage, traffic, final billing and the local journal independently before releasing a hold. Never substitute this timer for provider expiry or apply it to historical leases.

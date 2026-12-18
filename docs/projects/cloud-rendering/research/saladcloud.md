# SaladCloud feasibility

Public [rates](https://salad.com/pricing) checked 2026-12-17 in USD per GPU-hour.

| Desktop GPU | VRAM GB | Lowest | Low | Medium | High |
|---|---:|---:|---:|---:|---:|
| 3090 | 24 | .090 | .127 | .163 | .200 |
| 4090 | 24 | .160 | .253 | .347 | .440 |
| 5070 Ti | 16 | .100 | .157 | .213 | .270 |
| 5080 | 16 | .150 | .207 | .263 | .320 |
| 5090 | 32 | .250 | .367 | .483 | .600 |

[Billing](https://docs.salad.com/container-engine/explanation/billing-pricing/billing) tracks running seconds, including idle running replicas, with vCPU and RAM included for GPU groups. Distinguish free allocation and image download from asset fetching after the process starts. [Availability](https://docs.salad.com/container-engine/explanation/infrastructure-platform/availability) is a changing online count by priority. Nodes can be unavailable for reassignment. Allow for Windows host VRAM. Query List GPU Classes, priority and quotas, select one class and log actual allocation. No live count verified.

## Proposed experiment

Use one replica with an HTTP wrapper around the pinned Blender loop, no SSH. Bind queue_connection on creation. [Job Queues](https://docs.salad.com/container-engine/explanation/job-processing/job-queues) dispatch to healthy servers and can retry immediately three times, even on the same host. Reserve up to four executions or reject the plan. Return success only after durable upload. Stop submissions first because old replicas can still accept work during shutdown. Verify jobs, group, replicas and charges after deletion. Test [autoscaling](https://docs.salad.com/container-engine/explanation/infrastructure-platform/autoscaling) to zero only after fixed replica tests.

Prove CUDA and OptiX visibility separately. Measure loading, cold allocation, repeated requests, interruption mid-upload and duplicate delivery. Never assume a persistent disk. Treat consumer hosts as untrusted even with encryption in transit. Public fixtures only. Reject if driver support, region, hard retry bounds, teardown or integrity cannot be established. Attractive listed rates justify a trial only. No deployment, compatibility result or savings claim.

## Authenticated preflight

On 2026-12-17 at 11:35:02 UTC the configured organisation quota and project container list both returned HTTP 200 after the key update. The replica quota was 50 with zero used. No resource created. Read access does not prove deployment permissions, funded balance or dispatch success.

Queried [GPU classes](https://docs.salad.com/reference/saladcloud-api/organizations/list-gpu-classes) and [GPU availability](https://docs.salad.com/reference/saladcloud-api/organizations/get-gpu-availability) with the exact RTX 4090 (24 GB) class, 2 vCPU, 8192 MiB memory, 30,000,000,000 bytes storage and no country filter. Availability is a read-only POST. Exclude the separate Laptop and 4090 D classes.

| Priority | USD/hour | Reported GPUs |
|---|---:|---:|
| Batch | 0.160 | 0 |
| Low | 0.253 | 387 |
| Medium | 0.347 | 501 |
| High | 0.440 | 513 |

Counts overlap across priorities and do not guarantee placement. Requote before testing. Low priority is a candidate at about $0.0422 for ten running minutes if capacity holds. Keep medium as the planned baseline. Compare valid deliveries including interruptions, transfer and cleanup.

## Blender result

The [marketplace pilot](../benchmarks/MARKETPLACE.md) returned three validated CUDA frames on a desktop 4090 at medium priority. OptiX selection did not succeed on that worker. The API rejected a 30,000,000,000-byte disk during creation after accepting it in availability. Use default storage for both calls. Multiple starts appeared on the failed group even with restart_policy set to never. Bound the group externally. Keep as a candidate for throughput trials. Test queue interruptions separately.

## Offline recovery trial

CR-SAL-002 simulated the four-delivery envelope. See [queue recovery](../OPERATIONS.md). Persisted declaration limits survived a controller restart. Duplicate completion, interrupted transfers and failed cleanup preserved committed frames. This tests the controller contract. No live queue or group was created. Verify actual delivery timing, authentication and termination separately before adoption.
## Controller trial

CR-ARCH-003 uses a desktop 4090 at medium priority, 2 vCPU and 16384 MiB. Live checks on 2026-12-17 included remaining replica quota and availability. HTTP doubles covered [create](https://docs.salad.com/reference/saladcloud-api/container-groups/create-container-group), readiness, stop and [delete](https://docs.salad.com/reference/saladcloud-api/container-groups/delete-container-group). One replica reads tasks over outbound HTTPS. This does not depend on the hosted queue. Keep CR-SAL-003 separate.

## Hosted queue probe on 18 December 2026

CR-SAL-004 checked the [queue identity](https://docs.salad.com/reference/saladcloud-api/queues/get-queue), [create job](https://docs.salad.com/reference/saladcloud-api/queues/create-job), [observe job](https://docs.salad.com/reference/saladcloud-api/queues/get-job) and [cancel job](https://docs.salad.com/reference/saladcloud-api/queues/delete-job) contracts. The controller sends the Salad API key only to the project API and rejects redirects. The input contains a random correlation UUID. No webhook, lease, asset URL or user payload. The internal transport has no CLI and has only run against HTTP doubles.

Use a dedicated, preverified queue, a private persistent journal, a trusted session with automatic retries disabled and one operator. Each queue name within its project and each immutable queue ID permit one submission attempt per journal. The journal must survive restart. A missing reply or mismatched input leaves an unresolved intent. Stop and reconcile privately before any further trial. Replacing the journal defeats this protection. A lookup and subsequent mutation are separate calls. Prevent concurrent replacement of the queue.

Check the returned status again after cancellation. A running job can outlive the request. A succeeded job cannot establish frame validity. [Queue limitations](https://docs.salad.com/container-engine/explanation/job-processing/job-queues) include immediate retries, delayed loss detection and workers continuing during shutdown. Deleting the queue can disconnect running groups and discard pending jobs. The probe never does that. Always account for the group independently.

CR-SAL-003 still needs a controlled HTTP worker with authenticated assignment, a bounded group lifecycle, independent teardown and separate spending approval. Keep the existing outbound controller for supervised rendering. A hosted queue trial must test late delivery and cancellation against a public fixture before considering adoption.

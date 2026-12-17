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

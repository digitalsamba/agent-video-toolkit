# Ten-worker offline rehearsal, 17 December 2026

The [live pair](PAIR.md) remains the largest cloud run. This rehearsal exercised the same reservation, receipt ordering, channel, lease and publication code with ten concurrent controller threads. Provider calls, signed storage, worker responses and watchdogs were simulated. No cloud accounts, rentals or uploads are required. No results qualify for performance prediction.

## Evidence

* Ten owners delivered 30 distinct synthetic PNGs. Each published digest matched the source for that frame. No retries.
* A barrier required ten simultaneous render calls before injecting one loss. The remaining workers completed the 30-frame timeline with one retry. The controller surfaced the failed call, preserved the completed job and closed all ten simulated rentals. FFmpeg assembled the silent sequence. FFprobe verified its frame count.
* Withdrawing the fourth offer closed all three earlier rentals, prevented later starts and dispatched no frames. An insufficient aggregate budget prevented all creates.
* The live entry point rejected ten offers. The internal rehearsal rejected a real adapter class before submitting anything.
* A separate local replay used the 30 previous [Fireside reference frames](FINALISTS.md) at 1920 by 1080 after resolving animated exposure with Blender. Ten simulated owners published all 30 without retry. Each SHA256 matched its local reference. [Digest manifest](results/fleet-replay.json) records the picture and scene identities. The sparse reference set was never encoded as a continuous film.

Run the portable synthetic tests from the repository root with FFmpeg and FFprobe installed for the assembly case.

```sh
uv run python -m unittest discover -s tests/python -p test_blender_market.py -k test_ten_channels -v
uv run python -m unittest discover -s tests/python -p test_blender_budget.py -k headroom -v
```

## Funding check

The [headroom command](../OPERATIONS.md#reservation-headroom) used the original separate USD 5 ceilings. The current model reserves 600 seconds at a combined hourly maximum of USD 0.90 plus USD 0.60 for extras per worker. The full ten holds total USD 7.50. Actual costs may differ substantially.

| Provider | Committed USD | Uncommitted USD | Ceiling needed for ten USD | Shortfall USD |
|---|---:|---:|---:|---:|
| SaladCloud | 4.498795 | 0.501205 | 11.998795 | 6.998795 |
| Vast.ai | 2.25 | 2.75 | 9.75 | 4.75 |

The Vast request still had no matching rental, receipt or label charge on a further read at approximately 15:03 UTC. Preserve the hold and operator review gate. A higher ceiling alone cannot clear it.

Before any larger live test, reconcile the earlier trials, review the ancillary allowance against attributable receipts and verify cleanup if the host becomes unreachable. Start with a supervised intermediate size. The rehearsal cannot measure provider capacity, rate limits, launch delays, throughput, cost savings or the effectiveness of remote termination.

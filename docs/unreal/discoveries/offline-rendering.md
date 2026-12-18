# What can move from the studio to offline rendering?

18 December 2026, main 39c46c7. Repository review and offline regression check. No editor or rental started in this review.

| Evidence | Implication for the [project](../../projects/unreal-rendering/SPEC.md) |
| --- | --- |
| [Linux stage](linux-stage.md) recorded 555.97 s to restore the private engine and 8.079 s in Movie Render Queue for 150 primitive frames at 960 by 540. [Image staging](epic-images.md) records failed direct pulls. | Measure staging separately and reuse a warm editor within a fixed lease. This one timing cannot predict a feature film. |
| [HD ranges](hd-ranges.md) groups repeated cameras. [Linear EXR](linear-exr.md) kept 150 of 186 local frames. | Count selected story frames once. Charge for all handles and gaps. Repeat the chart on Linux before splitting work. |
| tools/unreal_benchmark.py reports file changes. tools/unreal_snapshot.py supports private stage restore. | Verify a clean restore of the exact fixture. A delta report alone cannot restore a project. |
| tools/blender_state.py imports RenderJob from blender_job. tools/blender_queue.py depends on Blender leases and storage. [Supervised release](../../projects/cloud-rendering/FINAL.md) limits worker inputs to approved public Cycles scenes. | Borrow journal and publication tests. Keep engine access and work identity separate. No Unreal provider qualifies through Blender testing. |

Reproduce from the root with the repository Python environment.

```sh
.venv/bin/python -m unittest discover -s tests/python -p 'test_unreal*.py'
```

180 tests, 174 passed and six skipped. No new runtime evidence for exposure, temporal continuity, provider eligibility or concurrent use. The [studio specification](../../unreal-cloud-studio.md) retains the second host checks. See [Epic's private container guide](https://dev.epicgames.com/documentation/unreal-engine/quick-start-guide-for-using-container-images-in-unreal-engine) for the staging route.

## Controller without an editor

18 December 2026, 94800de. Repeating the command above with -v after local Unreal removal gave the same 174 passes. One test requires a running disposable editor, one requires GNU tar, two require OpenEXR and two require OpenColorIO. These skips leave live rendering and optional format checks unverified here. Run planning and simulated recovery locally before staging a private Linux reference.

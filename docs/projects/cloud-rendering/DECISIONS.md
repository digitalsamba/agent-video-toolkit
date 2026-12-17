# Decision log

Proposed 2026-12-17 for the first implementation. Record superseding decisions here.

| ID | Context and options | Choice and rationale | Cost and consequence | Revisit when |
|---|---|---|---|---|
| D01 | New executable, video_job or Blender CLI | Extend blender_render with an opt-in batch group. It owns shot validation and encoding. | More subcommands. Legacy invocations stay unchanged. | Another renderer needs the same commands. |
| D02 | Reuse a checked blend or prepare final settings | Save from render mode without starting animation. This captures sample overrides and flicker inputs. | One compilation and a new seam in compile.py. | Tests prove a checked file plus overrides is equivalent. |
| D03 | JSON receipts, SQLite or distributed queue | Local SQLite transactions under one controller protect frame ownership and reservations. Keep provider receipts. | One scheduler host. Worker leases expire during downtime. | Controllers must fail over between machines. |
| D04 | Uniform VM lifecycle or capability-specific adapters | Common quotes and attempts, optional rental and function operations. Start with one Secure Pod and fakes. | Extra adapter tests. No invented shutdown method for functions. | A real provider cannot map to either contract. |
| D05 | SSH cache or shared S3 | Reuse SSH first, add private content-addressed R2 when needed for calls or groups. | Laptop bandwidth can limit fan-out. No storage service needed initially. | Measured cache misses dominate or inbound SSH is unavailable. |
| D06 | One process per frame or persistent batches | Keep one Blender loop per worker only after shuffled and fresh-process parity. Lease batches, commit each frame. | More receipts and checks. Unsafe scenes require baking or rejection. | Loading cost or mismatch data supports another mode. |
| D07 | Hourly rank or all-attempt cost | Rank by measured delivery economics with provisional flags and conservative reservations. | Unpriced offers excluded from paid dispatch. | Matched prediction errors exceed 20 percent. |
| D08 | Ship hosted adapters immediately or trial first | Require maintainer discussion and approved isolated trials. Keep mixed fleets deferred. | Slower adoption, smaller support surface. | Evidence establishes value and an owner accepts operation. |
| D09 | 2026-12-17. Hash the entire job or the resolved picture | Hash v1, inputs and picture as sorted compact JSON with SHA256. Use the resulting hash, shot ID and absolute frame as the output key. | A different provider, deadline or requested subset can reuse matching frames. Changing the compiled file or image invalidates the entire picture even if pixels might match. | A second runtime needs cross-language canonicalisation or image equivalence has evidence. |

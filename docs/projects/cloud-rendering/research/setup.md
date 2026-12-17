# Private controller setup

Use the Git-ignored root file `.env.cloud.local` with owner-only permissions. Fill it in a local editor. The existing config module loads the ordinary .env. This optional file is separate to limit exposure to unrelated tools. No runtime adapter loads it yet. Read only the required fields explicitly in the future controller. Never source the file as shell code or pass its contents to workers.

| Local field | Source |
|---|---|
| VAST_API_KEY | [Vast API keys](https://docs.vast.ai/guides/reference/api-keys). Create a scoped read-only key for discovery. Leave billing and key management disabled. Use separate instance permissions only for an approved trial. |
| SALAD_API_KEY | Portal API Access, Container Engine user key. [Salad guidance](https://docs.salad.com/general/tutorials/build-with-ai-agents) says it covers every accessible organisation. Prefer a dedicated member limited to the approved organisation. AI Gateway tokens serve another product. |
| SALAD_ORGANIZATION and SALAD_PROJECT | Local names for the organisation and project URL slugs. Verify the intended project before any write. |

From the root this prints only field presence. It neither validates credentials nor contacts a provider.

```sh
uv run --offline --no-sync --cache-dir scratch/uv-cache python - <<'PY'
from dotenv import dotenv_values
values = dotenv_values(".env.cloud.local", interpolate=False)
for key in ("VAST_API_KEY", "SALAD_API_KEY", "SALAD_ORGANIZATION", "SALAD_PROJECT"):
    print(key, "present" if (values.get(key) or "").strip() else "missing")
PY
```

Next verify read-only scope, capacity, quotas and current quotes. Redact provider errors and identifiers. Never use a create call as a credential test. Keep approval and budget records separate from secrets.

In the [portal](https://portal.salad.com/) open your profile at top right and select API Access. Copy the user key alone. See the [Container Engine quickstart](https://docs.salad.com/container-engine/tutorials/quickstart-api). Use the organisation and project URL names. If the project is labelled Default, check the exact name in the portal before using default. An HTTP 401 on organisation quotas occurs before project lookup. Check the user key first.

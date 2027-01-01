# SaladCloud for Blender renders

**Start with [the one-page guide](cloud-render.md).** `render --cloud salad --public` draws a Cycles film on up to 10 Salad
machines, with no second key and no second computer. This page is about the older `batch submit` command and the tests behind it.

Experimental and optional. SaladCloud rents out other people's gaming PCs by the second. This page says when to use it. The commands and safeguards are in
[submit one supervised public worker](projects/cloud-rendering/OPERATIONS.md#submit-one-supervised-public-worker).

## Is it right for this render?

| Question | Answer |
|---|---|
| Is the scene set to Cycles? | It has to be. EEVEE draws through the graphics driver, and [three Salad machines](unreal/discoveries/salad-vulkan.md) offered no usable graphics device, only CUDA. The [film trial](cloud-render.md) observed CPU rendering on EEVEE. Render it on your own machine. |
| Would you mind a stranger seeing the files? | The owner of the PC can read them. Send only scenes that are public or approved to become public. No private scenes, photos of real people or voice recordings. |
| Can each frame be rendered alone? | It has to be. Bake cloth and other simulation first. |
| Is it a long render? | For a few frames, startup costs more time than the render. The film command completed 540 frames twice using five machines. The older `batch submit` gives one machine and 10 minutes for the whole job. |
| Are you still changing the scene? | Use your own machine or a [RunPod session](blender-cloud-studio.md#runpod-rehearsal-and-limits). The Salad tools here send a finished scene and collect frames. |

The last row describes the tools here and not a limit of the service. SaladCloud documents
[SSH and a web terminal](https://docs.salad.com/container-engine/explanation/container-groups/ssh-and-terminal) for a running
container. Nobody has tested an open working session with this toolkit. Three things to plan for in a trial:

* Salad's docs say the disk is empty again if the container moves to another machine, so copy results out as you go.
* Its SSH page says a one-off command always reports exit code 1. A script cannot tell success from failure that way.
* Its docs say web requests through the gateway fail after 100 seconds without a reply.

## What it costs

Checked on 30 December 2026. Prices include the processors and memory. Run the live check below for today's.

| RTX 4090, 24 GB | USD an hour |
|---|---:|
| Low priority | 0.253 |
| Medium priority, what `batch submit` uses | 0.347 |
| High priority | 0.440 |
| RunPod Secure, for comparison, paid the same day | 0.89 |

At medium priority the live check listed 423 of these cards with 2 processors and 16 GB of memory, which is what `batch submit`
always asks for. The count changes and does not guarantee a machine. Larger machines exist at the same hourly price: a separate query
found 291 with 12 processors and 30 GB. No command here rents one.

A 348-frame film at 1920x1080 and 64 samples cost [about USD 0.61](projects/cloud-rendering/FINAL.md#performance-and-costs), or
USD 0.0017 a frame. That is our estimate for compute alone, before storage, transfer and tax, and not a settled bill. It took 15 and a
half minutes on ten machines and then four, with a restart, run by the test harness.
See the [matched 540 frame comparison](cloud-render.md) for whole film estimates.

`batch submit` gives each job 10 minutes in total, counted from the moment it reserves a machine, so startup uses some of it. Resuming
a job uses only the time it has left. Split a longer film into several jobs, each with its own approval.

## Check prices

1. Put `SALAD_API_KEY`, `SALAD_ORGANIZATION` and `SALAD_PROJECT` in `.env.cloud.local` in the toolkit root, then run
   `chmod 600 .env.cloud.local`. This is a separate file from `.env`, so look there before deciding that a key is missing. The
   [setup page](projects/cloud-rendering/research/setup.md#saladcloud) says where to find each value.
2. Check it. Neither command rents anything.

```bash
uv run tools/blender_render.py batch preflight salad          # are the settings there?
uv run tools/blender_render.py batch preflight salad --live   # does the key work, and what is free at what price?
```

This is enough to see prices and not enough to render.

## Send a scene

Rendering needs three more things:

* A [second Salad member's key](projects/cloud-rendering/research/setup.md#optional-salad-recovery-access) in `SALAD_RECOVERY_API_KEY`.
  The setup page calls it optional, but `batch submit` refuses to start without it.
* An [R2 bucket](projects/cloud-rendering/OPERATIONS.md#recover-transfers-without-renting-a-worker) to pass files through.
* A [receiver](projects/cloud-rendering/OPERATIONS.md#restrict-receiver-access) on another computer you reach over SSH. It keeps a
  record of the rental in case yours fails.

Then:

1. Compile for Cycles and look at stills before you pay. The colours differ from EEVEE.
2. [Package the scene](projects/cloud-rendering/OPERATIONS.md#authored-cycles-scenes) as a job marked `public`.
3. Follow the [submission steps](projects/cloud-rendering/OPERATIONS.md#submit-one-supervised-public-worker). The preview is offline. It
   shows the most the job plans to reserve, worked out from your own limits. It is not a live quote or a guaranteed cap.
   **Approving it uploads your files and starts the spending.**
4. Stay with it. The command stops and deletes the machine itself. Confirm that in the Salad portal too, because a container has
   started again after its work ended, even when told never to restart.

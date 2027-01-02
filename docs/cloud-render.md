# Render a Blender film on a rented graphics card

Optional and experimental. For when a render is slow on your computer, or it has no graphics card. 

Before you have a scene, run `uv run tools/cloud_render.py --providers` for live Salad and Vast availability. Once you have a scene, [compare offers](projects/gpu-providers/USAGE.md#compare-live-catalogues) with the agreed budget. For example, these previews use USD 1.

```sh
uv run tools/cloud_render.py scene.blend --provider auto --budget-usd 1
uv run tools/blender_render.py render spec.json --cloud auto --budget-usd 1
```

For approved public, independent Cycles frames add `--public --independent` to include Salad. Read [the route](projects/gpu-providers/USAGE.md#choose-a-blender-route) first. Use `--local-frame-seconds N` with auto for a measured comparison. When a rental is recommended, copy all of `recommendation.replace_provider_options` into the next preview. Keep the quoted price ceiling, worker count and priority. For a requested Vast trial use the [supervised preview](projects/gpu-providers/USAGE.md#supervised-vast-cycles-trial). For a public [EEVEE trial](projects/gpu-providers/USAGE.md#supervised-vast-eevee) use the separate batch command. For private files or finished EEVEE films use local rendering or approved Secure compute.

If stock disappears between checks, [wait for Salad availability](projects/gpu-providers/USAGE.md#wait-for-salad-stock) before upload with an approved time limit. For a silent product clip, [check the entire movie](projects/gpu-providers/USAGE.md#check-a-silent-film) against local frames.

## RunPod setup

**You need, once:**

1. This toolkit, set up with `uv sync` ([getting started](getting-started.md)).
2. [Blender and ffmpeg](blender.md#setup) on this computer. Blender builds the scene here, and that part needs no fast graphics card.
   Windows and Linux are written for but have not been tried with a rented card yet: please say how it goes.
3. A [RunPod](https://www.runpod.io) account with credit in it. When we looked, USD 10 was the least you could add.
4. A RunPod API key: Settings, API Keys, on their site. It must be allowed to create Pods, so a read-only key is not enough.
   Open the file `.env` in the toolkit's main folder in a text editor (make it if it is not there) and add `RUNPOD_API_KEY=` followed by the key.

```bash
# A shot spec: the film comes back with its sound, in the spec's out/ folder
uv run tools/blender_render.py render spec.json --cloud runpod --budget-usd 1

# Any .blend: the film is written beside it
uv run tools/cloud_render.py scene.blend --budget-usd 1
```

**That rents nothing.** It builds and checks the scene here, asks today's price with your key (so a wrong key shows now), and says
what it would do. It does not look at your credit. Add `--rent` to
do it. `--clips` and `--alpha` work with a spec as they do on your own machine.

See [compare saved GPU offers](projects/gpu-providers/USAGE.md) for automatic selection, offline previews and Salad recovery.

## What are you doing?

| | Use |
|---|---|
| Trying a pose, a face or the light | Your own machine, small: `check`, or `render --res 640x360`. No graphics card? [Ask for one picture](#one-picture-to-look-at) |
| Making the finished film | This page |

Judge the movement in a small draft first. A rented card draws a mistake just as fast.
With fur, leaves or water in Cycles, [run two small tests](blender/discoveries/cycles-shimmer.md) first to see whether it will shimmer.

### One picture to look at

```bash
uv run tools/cloud_render.py scene.blend --frames 300-300 --budget-usd 0.12 --rent
```

From nothing rented to the first picture on this computer took 50 to 92 seconds in five tries, for about USD 0.01 to 0.02. It is a PNG, in the folder on the `Frames`
line. For many tries in a row, keep one machine open with a [live session](blender-cloud-studio.md) (Cycles only).

## Which service

| | RunPod (`--cloud runpod`) | Salad (`--cloud salad --public --independent --priority high`) |
|---|---|---|
| Eevee, the toolkit's default | **Yes** | **No.** It draws on the processor, at 18 to 25 s a frame, so the tool refuses |
| Cycles | Yes | Yes |
| Who can read your files | RunPod, in a data centre | The owner of each PC, a stranger |
| Machines at once | One | Up to 10 |
| Also needs | Nothing | A [Salad key](projects/cloud-rendering/research/setup.md#saladcloud) and an R2 bucket (`R2_*` in `.env`) |
| Price of an RTX 4090 on 30 December 2026 | USD 0.89 an hour | USD 0.347 an hour |

Compare Salad for a long public Cycles film with independent frames. Check the actual quote before choosing.

## What we measured

One public scene, `examples/blender-disk-panic`: 540 frames at 1920x1080, on 30 December 2026.

| The whole film | This took | Cost, by the clock | Seconds a frame |
|---|---|---|---|
| Eevee, one RunPod machine | 6 minutes | USD 0.07 | 0.43 |
| Eevee, an M4 MacBook, if it did nothing else | about 15 minutes | | 1.6 to 1.9 |
| Cycles, 64 samples, one RunPod machine | 13 minutes | USD 0.19 | 1.29 |
| Cycles, 64 samples, five Salad machines | 7 minutes, twice | USD 0.13, twice | 1.42 |
| Cycles, 64 samples, the same MacBook | about 1 hour 45 minutes | | 11.3 to 11.8 |

The MacBook rows are worked out from a few timed frames. The others are whole films, from the command to the MP4. The costs are
running time at the hourly price. The bills had not been posted yet.

**So for Cycles, Salad was cheaper and faster here.** It was cheaper because its hourly price is lower, and faster because five
machines worked at once. For Eevee, RunPod is the only choice of the two, and the cheapest film on this page.

One scene and one evening, so read it as a guide. A heavier scene takes longer everywhere, and pays back the wait for a machine sooner.

* **Eevee looks the same.** Frames from the rented card and from a Mac differed by at most a few levels of 255 in the frames
  compared, so part of a film can be drawn in each place.
* **Remove grain on the card.** The same Cycles frame took 1.5 s with the denoiser on the graphics card and 4.5 s with it on
  the processor. With two processor cores it took 23 s. The tool turns this on in the copy it sends.
* **Cards sell out.** RunPod had no RTX 4090 several times that evening, for minutes at a time. `--rent` waits 15 minutes for
  one at no cost (`--wait 60` for longer).
* **A Salad machine took between 40 seconds and 7 minutes to start.** Large ones (12 cores) were the slowest, so the tool asks for 4.
* **Your internet connection matters.** A 1080p frame is about 2 MB. At half a second a frame, the pictures come home about as
  fast as they are drawn.

## Money

* `--budget-usd` covers starting up as well as drawing. It becomes a time limit for each machine, and the service is given that
  stop time when the machine is created, so it holds even if your computer is off. It limits what the tool asks for. The bill
  comes from the service.
* A start that fails costs the minutes the machine ran, at most 7 on RunPod (about USD 0.10) plus the time spent sending
  the scene.
* After eight frames the tool knows how long yours take. If the rest will not fit, it stops, keeps the frames and says what
  budget would.
* Ctrl-C deletes the machines. Wait for the line that says so. If it says `CHECK THIS NOW` instead, do.
* Unsure? `uv run tools/cloud_render.py --running` lists what this toolkit has rented and not yet deleted.

## If it stops

For EEVEE, check the renderer on the first frame actually drawn after a resume. See the [skipped frame test](blender/discoveries/marketplace-qualification.md#eevee-resume).

Run the same command again. Finished frames are kept and only the missing ones are drawn. Changing the scene starts afresh.

| It says | Do |
|---|---|
| `... is not baked` | Bake that cloth, particle or physics simulation in Blender, save, and run it again |
| `the picture ... is missing` | Fix the path in Blender (File, External Data, Find Missing Files) |
| `... samples is a lot` | Blender's default is 4096. Add `--samples 64` and look at one frame first |
| `Your Blender is ...` | The rented Blender is 5.3. Save the file from 5.3 or older |
| `CHECK THIS NOW` | Open the service's website and delete the machine it names. For RunPod it may also print a command to run once you have made sure no machine is there. Until the record is clear nothing new is rented: [how to clear it](blender-cloud-studio.md) |
| `finished frames are still in your storage` | Your connection dropped. Run it again: it fetches them first |

The links a Salad machine gets work for up to 15 minutes after its time limit, and allow writing into that film's folder in
your bucket. A separate bucket with a rule that empties it after a day keeps that away from your other files.

A `.blend` you made yourself comes back silent: add the sound with `--audio mix.wav`.

## How it works, and what else is here

Blender on the rented machine draws one frame after another and never waits. Finished pictures travel home beside it. On Salad
each machine has its own part of the film, and helps the others when it is done.

[Live sessions and leases](blender-cloud-studio.md), [Salad in more detail](salad.md) and the
[resumable batch system](projects/cloud-rendering/QUICKSTART.md) are for special cases and for people working on the toolkit.

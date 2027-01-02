"""Normal studio entry points. No provider access, upload or launch in these tests."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import cloud_render as film
import unreal_cloud
import test_cloud_render


def catalogue(provider, **options):
    if provider == "vast":
        return dict(ok=True, sample=50, blender_screen={"eligible_shape": 3})
    return dict(ok=True, tiers={t: dict(usd_h=.44, available=5) for t in ("medium", "high")},
                replicas_used=0, replica_quota=10)


class Routing(unittest.TestCase):
    def setUp(self):
        self.recovery = self.enterContext(patch("blender_preflight.check_recovery", return_value={"ok": True}))
        self.staging = self.enterContext(patch.object(film, "staging_configured", return_value=True))
        self.check = self.enterContext(patch("blender_preflight.check", side_effect=catalogue))
        self.enterContext(patch("blender_market.connect", side_effect=AssertionError("unexpected transfer")))

    def preview(self, **kw):
        result, text, pod, salad = test_cloud_render.Limits().draw(**dict(dict(provider="auto", budget=1, public=True, independent=True), **kw))
        self.assertIsNone(result)
        pod.assert_not_called()
        salad.assert_not_called()
        return json.JSONDecoder().raw_decode(text.strip())[0]

    def test_phone_orbit_timing_and_remaining_frames(self):
        opts = dict(info=dict(size=[1280, 720], last=72), machines=1)
        plan = self.preview(**opts)
        self.assertEqual(plan["route"], "measure_local")
        self.assertIsNone(plan["recommendation"])
        measured = self.preview(**opts, local_frame_seconds=2.96)
        self.assertEqual(measured["route"], "local")
        self.assertAlmostEqual(measured["local"]["render_seconds"], 213.12)
        self.assertIsNone(measured["recommendation"])
        with patch.object(film, "missing", return_value=[1, 36, 72]):
            resumed = self.preview(**opts, local_frame_seconds=10)
        self.assertEqual(resumed["local"]["render_seconds"], 30)
        self.assertEqual(resumed["route"], "local")

    def test_parallel_film_and_cheaper_but_slower_rental(self):
        info = dict(size=[1920, 1080], last=540)
        for seconds, route in [(1, "local"), (4, "salad")]:
            result = self.preview(info=info, local_frame_seconds=seconds)
            self.assertEqual(result["route"], route)
            if route == "salad":
                self.assertEqual(result["recommendation"]["machines"], 5)
        # One Salad worker takes 870 seconds in the slow case, Secure 570 and local 700.
        faster = self.preview(machines=1, local_frame_seconds=7)
        self.assertEqual(faster["route"], "runpod")
        self.assertEqual(faster["recommendation"]["provider"], "runpod")
        self.assertEqual(self.preview(info=info, public=False, local_frame_seconds=1)["route"], "local")
        self.assertEqual(self.preview(machines=6)["route"], "local")

    def test_supervised_goal_has_no_film_fallback(self):
        for engine in ("cycles", "eevee"):
            for count in (3, 24):
                result = self.preview(info=dict(last=count, engine=engine), supervised_trial=True)
                self.assertEqual(result["route"], "vast_preview")
                self.assertEqual(result["vast"]["requested_frames"], list(range(1, count + 1)))
                self.assertIsNone(result["recommendation"])
                self.assertNotIn("salad", result)
        for change in (dict(public=False), dict(independent=False), dict(machines=2), dict(info=dict(last=49))):
            opts = dict(info=dict(last=3), supervised_trial=True) | change
            self.assertEqual(self.preview(**opts)["route"], "blocked")
        self.recovery.return_value = {"ok": False}
        self.assertEqual(self.preview(info=dict(last=3), supervised_trial=True)["route"], "blocked")
        self.check.side_effect = lambda *a, **k: dict(ok=True, blender_screen={"eligible_shape": 0})
        empty = self.preview(info=dict(last=3), provider="vast")
        self.assertEqual(empty["route"], "blocked")
        self.assertNotIn("trial", empty["vast"])

    def test_hints_cannot_change_starts_or_plans(self):
        for args in (dict(provider="salad"), dict(provider="runpod"), dict(provider="vast"),
                     dict(gpu_plan="saved"), dict(approve_plan="digest"), dict(rent=True), dict(supervised_trial=True)):
            with self.assertRaises(film.Stop):
                film.draw(None, None, **(dict(provider="auto", local_frame_seconds=2, budget=1) | args))
        for seconds in (0, -1, True, float("inf"), float("nan")):
            with self.assertRaises(film.Stop):
                film.draw(None, None, provider="auto", local_frame_seconds=seconds, budget=1)
        self.check.assert_not_called()

    def test_unmeasured_long_film_and_ties(self):
        opts = dict(info=dict(size=[1920, 1080], last=540))
        long = self.preview(**opts)
        self.assertEqual(long["route"], "salad")
        self.assertIn("Local time is unknown", long["next_step"])
        for restriction in (dict(public=False), dict(independent=False)):
            self.assertEqual(self.preview(**opts, **restriction, budget=2, local_frame_seconds=15)["route"], "runpod")
        tied = self.preview(local_frame_seconds=5.7, machines=1)
        self.assertEqual(tied["runpod"]["projected_seconds_saved"], 0)
        self.assertEqual(tied["route"], "local")
        for count, expected in ((48, "measure_local"), (49, "salad")):
            plan = self.preview(info=dict(size=[1920, 1080], last=count, samples=128))
            self.assertEqual(plan["route"], expected)

    def test_uneven_split_uses_whole_frames(self):
        plan = self.preview(info=dict(size=[1920, 1080], last=5), machines=2, local_frame_seconds=125)
        self.assertEqual(plan["route"], "local")
        self.assertAlmostEqual(plan["salad"]["estimate"]["projected_seconds_saved"], -2)

    def test_missing_vast_prerequisites_never_offer_a_trial(self):
        self.staging.return_value = False
        self.assertEqual(self.preview(info=dict(last=2), supervised_trial=True)["route"], "blocked")
        self.staging.return_value = True
        self.recovery.side_effect = RuntimeError("private detail")
        for trial in (False, True):
            plan = self.preview(info=dict(last=2), supervised_trial=trial)
            self.assertNotIn("trial", plan["vast"])
            self.assertNotIn("private detail", json.dumps(plan))

    def test_spec_routing_hints(self):
        import blender_render
        from types import SimpleNamespace
        import tempfile
        args = SimpleNamespace(cloud="auto", local_frame_seconds=3, supervised_trial=False,
                               rent=False, res=None, engine="cycles", alpha=False, clips=False,
                               machines=None, public=True, priority=None, wait=15, budget_usd=1)
        with tempfile.TemporaryDirectory() as tmp, patch.object(film, "draw", return_value=None) as draw:
            out = Path(tmp)
            for name in ("checks.json", "events.json", "scene.blend", "still_points.json"):
                (out / name).write_text('{"shots": []}')
            with patch.object(blender_render, "spec_key", return_value="key"), \
                    patch.object(blender_render, "run_compiler", return_value=dict(shots=[])):
                for value in (3, None):
                    args.local_frame_seconds, args.supervised_trial = value, value is None
                    blender_render._from_cloud(args, out / "spec.json", out, [], None)
                    self.assertEqual(draw.call_args.kwargs["local_frame_seconds"], value)
                    self.assertEqual(draw.call_args.kwargs["supervised_trial"], value is None)
            args.cloud = "salad"
            with patch("builtins.print"):
                self.assertEqual(blender_render.render(args), 2)

    def test_scene_free_cli(self):
        import contextlib
        import io
        with (patch.object(sys, "argv", ["cloud_render.py", "--providers"]),
              patch("blender_preflight.check_recovery", return_value={"ok": False}) as recovery,
              patch.object(film, "draw") as draw, contextlib.redirect_stdout(io.StringIO()) as out):
            self.assertEqual(film.main(), 0)
            report = json.loads(out.getvalue())
            self.assertTrue(report["preview_only"])
            routes = report["workflows"]["blender"]["routing"]
            page, anchor = routes["guide"].split("#")
            self.assertIn("## " + anchor.replace("-", " "), (Path(__file__).resolve().parents[2] / page).read_text().lower())
            self.assertIn("--supervised-trial", routes["trial"])
            self.assertFalse(report["vast_recovery_configured"])
            self.assertEqual(report["salad"]["high_priority_workers"], 5)
            self.assertEqual(report["workflows"]["unreal"]["supported"], ["local", "runpod-secure"])
            recovery.assert_called_once_with("vast")
            draw.assert_not_called()
        self.check.reset_mock()
        for flag in ("--rent", "--running", "scene.blend", "--public"):
            with (patch.object(sys, "argv", ["cloud_render.py", "--providers", flag]),
                  contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit)):
                film.main()
        self.check.assert_not_called()

    def test_missing_storage_does_not_recommend_salad(self):
        self.staging.return_value = False
        doc = self.preview(local_frame_seconds=12)
        self.assertIn("R2", doc["salad"]["reason"])
        self.assertEqual(doc["recommendation"]["provider"], "runpod")

    def test_public_and_private(self):
        doc = self.preview(info=dict(size=[1920,1080],last=540))
        self.assertEqual(doc["recommendation"]["provider"], "salad")
        self.assertIn("time out", doc["salad"]["allocation_warning"])
        page, anchor = doc["salad"]["allocation_evidence"].split("#")
        self.assertIn("## " + anchor.replace("-", " "), (Path(__file__).resolve().parents[2] / page).read_text().lower())
        self.assertIn("high", doc["recommendation"]["replace_provider_options"])
        self.assertEqual(doc["recommendation"]["replace_provider_options"][-2:], ["--salad-max-hourly-usd", "0.44"])
        self.assertFalse(doc["vast"]["eligible"])
        self.check.assert_called_with("salad", live=True, cpu=4)
        for args in [dict(public=False),dict(independent=False),dict(info=dict(engine="eevee")),dict(priority="medium")]:
            self.assertEqual(self.preview(local_frame_seconds=12, **args)["recommendation"]["provider"], "runpod")
        self.assertIsNone(self.preview(machines=6)["recommendation"])
        self.assertIsNone(self.preview(budget=.001)["recommendation"])

    def test_spec_and_saved_plan_boundaries(self):
        doc = self.preview(info=dict(size=[1920,1080],last=540), key="spec")
        self.assertEqual(doc["recommendation"]["replace_provider_options"][0], "--cloud")
        with patch.object(film, "pack") as pack:
            for name in ("vast", "auto"):
                with self.assertRaises(film.Stop):
                    film.draw(None, None, provider=name, rent=name=="auto", budget=1, gpu_plan="unused")
            pack.assert_not_called()

    def test_vast_trial_is_a_separate_preview(self):
        def preview(**kwargs):
            return self.preview(provider="vast", info=dict(last=kwargs.pop("frames", 3),
                                                            engine=kwargs.pop("engine", "cycles")), **kwargs)
        doc = preview()
        self.assertIsNone(doc["recommendation"])
        self.assertFalse(doc["vast"]["eligible"])
        self.assertIn("batch vast", doc["vast"]["trial"]["preview"])
        self.assertNotIn("--approve-start", doc["vast"]["trial"]["preview"])
        for args in (dict(public=False), dict(independent=False), dict(engine="eevee", independent=False),
                     dict(frames=4), dict(machines=2)):
            self.assertNotIn("trial", preview(**args)["vast"])
        sequence = preview(frames=12)["vast"]["sequence"]
        self.assertIn("--frame-seconds", sequence["preview"])
        root = Path(__file__).resolve().parents[2]
        page, anchor = sequence["evidence"].split("#")
        self.assertIn("## " + anchor.replace("-", " "), (root / page).read_text().lower())
        examples = [json.loads((root / path).read_text()) for path in sequence["examples"]]
        self.assertEqual([doc["frames"] for doc in examples], [list(range(49, 61)), list(range(63, 83))])
        workflow = film.gpu_workflows()["blender"]["vast"]
        self.assertEqual(sequence["repeat_guide"], workflow["repeat_guide"])
        self.assertEqual(sequence["paired_test"], workflow["paired_test"])
        self.assertTrue(workflow["kitchen_test"]["range_attempted"])
        self.assertEqual(sequence["kitchen_test"]["range_outcome"], "passed")
        self.assertEqual(workflow["kitchen_test"]["outcome"], "sample_passed")
        self.assertEqual(workflow["kitchen_test"]["slowest_lease_rounded_up_s"], 14)
        self.assertEqual(workflow["kitchen_test"]["range_preview_s_per_frame"], 15)
        interactive = workflow["interactive"]
        self.assertIn("--cloud vast --public --vast-job", interactive["preview"])
        self.assertNotIn("--authorize-spend", interactive["preview"])
        page, anchor = interactive["guide"].split("#")
        self.assertIn("## " + anchor.replace("-", " "), (root / page).read_text().lower())
        self.assertEqual(interactive["verified_draws"], 5)
        self.assertTrue(interactive["gpu_activity_observed"] and interactive["client_reconnected"])
        self.assertFalse(interactive["production_verified"])
        page, anchor = interactive["evidence"].split("#")
        self.assertIn("## " + anchor.replace("-", " "), (root / page).read_text().lower())
        warm = workflow["warm_test"]
        self.assertTrue(warm["client_reconnected"] and warm["baseline_restored"])
        self.assertFalse(warm["acceleration_verified"] or warm["production_verified"])
        self.assertFalse(workflow["eevee_test"]["production_verified"])
        eevee = preview(frames=26, engine="eevee")["vast"]
        self.assertFalse(eevee["eligible"])
        self.assertIn("--engine eevee", eevee["sequence"]["prepare"])
        self.assertIn("--frame-seconds", eevee["sequence"]["preview"])
        self.assertNotIn("paired_test", eevee["sequence"])
        self.assertNotIn("trial", preview(engine="eevee", public=False)["vast"])
        self.assertIn("trial", preview(engine="eevee")["vast"])
        evidence = workflow["eevee_test"]
        self.assertEqual(eevee["evidence"], evidence["evidence"])
        self.assertTrue(evidence["cross_host_verified"])
        self.assertEqual((evidence["hosts"], evidence["frames_per_host"]), (2, 26))
        self.assertEqual(evidence["verified_draws"], 52)
        self.assertEqual(eevee["sequence"]["supervised_batch"]["hosts"], 1)
        self.assertFalse(eevee["sequence"]["exceeds_tested_length"])
        self.assertTrue(preview(engine="eevee", frames=27)["vast"]["sequence"]["exceeds_tested_length"])
        batch = evidence["supervised_batch"]
        self.assertTrue(batch["live_resume_verified"] and batch["planned_cancel_only"])
        self.assertFalse(batch["unexpected_failure_verified"])
        drill = batch["replacement"]
        self.assertEqual(drill["distinct_hosts"], 2)
        self.assertEqual(drill["cancel_after"] + drill["missing_frames"], batch["frames"])
        for field in ("guide", "evidence"):
            page, anchor = drill[field].split("#")
            self.assertIn("## " + anchor.replace("-", " "), (root / page).read_text().lower())
        self.assertEqual(eevee["sequence"]["guide"], workflow["eevee_guide"])
        self.assertEqual(sequence["repeat_config"], workflow["repeat_config"])
        self.assertEqual(sequence["paired_test"]["distinct_hosts"], 2)
        for length in (24, 25, 26, 27, 48):
            plan = preview(frames=length)
            self.assertEqual(plan["vast"]["sequence"]["exceeds_tested_length"], length > 26)
            self.assertEqual(plan["vast"]["sequence"]["exceeds_paired_length"], length > 24)
            self.assertFalse(plan["vast"]["eligible"])
            self.assertIsNone(plan["recommendation"])
        repeat = json.loads((root / workflow["repeat_config"]).read_text())
        self.assertEqual(repeat["frames"], list(range(61, 85)))
        for doc in [*examples, repeat]:
            opts = doc["execution"]
            self.assertEqual(opts["providers"], ["vast"])
            self.assertEqual(opts["sensitivity"], "public")
            self.assertLessEqual(len(doc["frames"]) * 15 + opts["provision_seconds"] + 60, opts["max_seconds"])
        for args in (dict(frames=49), dict(frames=12, public=False), dict(frames=12, independent=False)):
            self.assertNotIn("sequence", preview(**args)["vast"])
        with patch.object(film, "missing", return_value=[1, 2, 4, 5]):
            self.assertNotIn("sequence", preview(frames=5)["vast"])
        for detail in (dict(size=[3840, 2160]), dict(alpha=True)):
            doc = self.preview(provider="vast", info=dict(last=12, **detail))
            self.assertNotIn("sequence", doc["vast"])
            self.assertIn("opaque", doc["next_step"])
        self.assertIn("public sharing", preview(public=False)["next_step"])
        self.assertIn("one worker", preview(machines=2)["next_step"])
        self.check.side_effect = lambda *a, **kw: dict(ok=False)
        self.assertNotIn("trial", preview()["vast"])

    def test_no_fallback_or_start(self):
        self.assertIsNone(self.preview(provider="vast")["recommendation"])
        self.check.assert_called_once_with("vast", live=True)
        for name in ("auto","vast"):
            with patch.object(film, "pack") as pack:
                with self.assertRaises(film.Stop):
                    film.draw(None, None, provider=name, rent=True, budget=1)
                pack.assert_not_called()

    def test_missing_credentials_do_not_hide_other_providers(self):
        self.check.side_effect = lambda name, **kw: dict(ok=False, missing=["key"])
        self.assertEqual(self.preview(local_frame_seconds=12)["recommendation"]["provider"], "runpod")
        unavailable = self.preview(machines=2)
        self.assertIn("unavailable", unavailable["salad"]["reason"])
        self.assertIn("No recommended rental", unavailable["next_step"])
        self.check.side_effect = catalogue
        with patch.object(film, "runpod_rate", side_effect=ValueError("private")):
            result = film.compare_film(dict(engine="cycles",size=[1920,1080],samples=64),
                                       540,1,True,None,"high","auto",True)
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(result["recommendation"]["provider"], "salad")

    def test_unreal_stock_cannot_pass_graphics(self):
        with patch.object(sys, "argv", ["unreal_cloud.py","providers"]), patch.object(unreal_cloud.provider,"api") as api:
            result = unreal_cloud.main()
        api.assert_not_called()
        self.assertIn("graphics-report", result["graphics_check"]["offline"])
        salad = result["salad"]["latest_probe"]
        self.assertEqual(salad["outcome"], "allocation_timeout")
        self.assertFalse(salad["running_observed"])
        self.assertFalse(salad["graphics_verified"])
        probe = result["vast"]["public_probe"]
        self.assertEqual((probe["tested_hosts"], probe["verified_hosts"], probe["native_draws"]), (3, 2, 4))
        self.assertEqual(probe["verified_drivers"], ["570.158.01", "595.99.02"])
        self.assertFalse(probe["editor_verified"])
        checks = result["vast"]["editor_window_checks"]
        self.assertEqual(checks[0], "uv run examples/unreal-studio/vast_window.py --live-catalog")
        self.assertEqual(checks[1:], [checks[0] + " --any-24gb"])
        self.assertEqual(result["supported"], ["local", "runpod-secure"])
        self.assertIn("unreal_cloud.py quote", result["secure"]["quote"])
        for name in ("salad","vast"):
            self.assertFalse(result[name]["eligible"])
            self.assertTrue(result[name]["catalogue"]["ok"])
            self.assertIn("Vulkan", result[name]["reason"])


class Sharing(unittest.TestCase):
    def test_failed_worker_recovery_without_identical_helper_prefixes(self):
        frames = list(range(1,541))
        orders = film.split(frames,5)
        for failed in range(5):
            lost = set(orders[failed][:108])
            first = []
            for n, order in enumerate(orders):
                if n != failed:
                    first.extend([k for k in order if k in lost][:27])
            self.assertEqual(sorted(first), sorted(lost))

    def test_sparse_and_uneven(self):
        for size in range(1,32):
            frames = list(range(1,3*size,3))
            for n in range(1,11):
                orders = film.split(frames,n)
                primary = []
                for i, order in enumerate(orders):
                    self.assertEqual(sorted(order), frames)
                    primary.extend(order[:(i+1)*size//n-i*size//n])
                self.assertEqual(primary, frames)

    def test_controller_completion_updates_reduce_duplicate_work(self):
        # Four active helpers, one missing worker. Simulate delayed done.json
        # updates every eight frame times, including the initial primary ranges.
        frames = list(range(540))
        def simulate(orders):
            done, published = set(), set()
            count = 0
            workers = [iter(o) for o in orders[1:]]
            for tick in range(540):
                if tick % 8 == 0:
                    published = done.copy()
                for worker in workers:
                    frame = next((f for f in worker if f not in published), None)
                    if frame is not None:
                        count += 1
                        done.add(frame)
                if len(done) == len(frames):
                    return tick + 1, count - len(done)
            self.fail("Incomplete recovery")

        shares = [frames[i:i+108] for i in range(0,540,108)]
        old = [own + [f for k in range(1,5) for f in reversed(shares[(i+k)%5])]
               for i, own in enumerate(shares)]
        elapsed, repeats = simulate(film.split(frames,5))
        before, duplicates = simulate(old)
        self.assertLess(elapsed, before)
        self.assertLess(repeats, duplicates)

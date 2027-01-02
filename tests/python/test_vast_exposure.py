from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from vast_exposure import loss_screen, screen


class Exposure(unittest.TestCase):
    def setUp(self):
        self.now = 1800000000
        self.row = dict(
            id=123, gpu_name="RTX 4090", num_gpus=1, gpu_frac=1, verification="verified",
            reliability=0.999, gpu_max_power=450, cuda_max_good=13, gpu_ram=24564,
            cpu_cores_effective=4, cpu_ram=32000, disk_space=40, disk_bw=900,
            storage_cost=0.3, storage_total_cost=0.0125, inet_down=800, inet_up=200,
            inet_down_cost=0.01, inet_up_cost=0.01, duration=7200,
            end_date=self.now+7200, dph_total=0.4,
        )

    def test_running_price_includes_storage(self):
        cost = screen([self.row], self.now)["cheapest_hourly"]
        self.assertEqual(cost["running_15min_usd"], "0.100000")
        self.assertEqual(cost["running_to_listed_end_usd"], "0.800000")
        self.assertEqual(cost["extra_24h_stopped_disk_usd"], "0.300000")
        self.assertEqual(cost["extra_1gb_each_direction_usd"], "0.020000")

    def test_hourly_price_and_failure_cost_can_rank_oppositely(self):
        short = dict(self.row, id=321, dph_total=0.5, end_date=self.now+1800, duration=1800)
        data = screen([self.row, short], self.now)
        self.assertEqual(data["within_20_to_60_minutes"], 1)
        mismatched = dict(short, duration=7200)
        self.assertEqual(screen([mismatched], self.now)["within_20_to_60_minutes"], 0)
        self.assertEqual(data["cheapest_hourly"]["running_usd_h"], "0.400000")
        self.assertEqual(data["lowest_cost_to_listed_end"]["running_usd_h"], "0.500000")
        self.assertIsNone(data["maximum_liability_usd"])
        self.assertFalse(data["provisioning_enabled"])

    def test_bad_rows_cannot_appear_free(self):
        for bad in (dict(storage_total_cost=None), dict(storage_total_cost=-1), dict(end_date=self.now),
                    dict(end_date=float("nan")), dict(storage_total_cost=True), dict(verification="unverified")):
            data = screen([{**self.row, **bad}], self.now)
            self.assertEqual(data["priced"], 0)
            self.assertIsNone(data["cheapest_hourly"])
            self.assertFalse(data["provisioning_enabled"])

    def test_duplicate_identity_rejected(self):
        with self.assertRaises(ValueError):
            screen([self.row, self.row], self.now)

    def test_free_ancillaries_never_imply_a_hard_limit(self):
        free = dict(self.row, rentable=True, rented=False, is_bid=False, storage_cost=0, storage_total_cost=0, inet_up_cost=0, inet_down_cost=0,
                    duration=1800, end_date=self.now+1800)
        data = loss_screen([free], self.now)
        self.assertEqual(data["short_and_zero_extras"], 1)
        self.assertFalse(data["provisioning_enabled"])
        self.assertIsNone(data["maximum_liability_usd"])
        for bad in (dict(storage_cost=1), dict(storage_total_cost=None), dict(inet_down_cost=0.01),
                    dict(inet_up_cost=False), dict(duration=1199), dict(duration=9999), dict(end_date=self.now-10)):
            data = loss_screen([{**free, **bad}], self.now)
            self.assertEqual(data["short_and_zero_extras"], 0)

    def test_loss_filters_recheck_availability_and_flag_full_pages(self):
        for bad in (dict(rentable=False), dict(rented=True), dict(is_bid=True), dict(rented=0)):
            row = {**self.row, 'rentable': True, 'rented': False, 'is_bid': False, **bad}
            self.assertEqual(loss_screen([row], self.now)["priced"], 0)
        self.assertTrue(loss_screen([self.row]*100, self.now)["possibly_truncated"])

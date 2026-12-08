
import sys
import os
import time
import unittest
from typing import List

# Ensure the src package is importable from both the repository root and the tests folder
repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from src import health


class TestClassifyProbe(unittest.TestCase):
    def test_up_successful(self):
        result = health.classify_probe(200, "hello", 100, 5000)
        self.assertEqual(result["status"], "up")
        self.assertIn("OK", result["reason"])

    def test_up_body_whitespace(self):
        result = health.classify_probe(200, "   \n\t", 50, 5000)
        self.assertEqual(result["status"], "down")

    def test_degraded_429(self):
        result = health.classify_probe(429, "", 30, 5000)
        self.assertEqual(result["status"], "degraded")
        self.assertIn("429", result["reason"])
        self.assertIn("cooling down", result["reason"])

    def test_down_timeout(self):
        result = health.classify_probe(200, "ok", 6000, 5000)
        self.assertEqual(result["status"], "down")
        self.assertIn("timeout", result["reason"])

    def test_down_no_status(self):
        result = health.classify_probe(None, "", 10, 5000)
        self.assertEqual(result["status"], "down")

    def test_down_4xx(self):
        result = health.classify_probe(404, "not found", 20, 5000)
        self.assertEqual(result["status"], "down")
        self.assertIn("404", result["reason"])

    def test_down_5xx(self):
        result = health.classify_probe(502, "bad gateway", 20, 5000)
        self.assertEqual(result["status"], "down")
        self.assertIn("502", result["reason"])


class TestNextRetryDelay(unittest.TestCase):
    def test_first_failure(self):
        self.assertEqual(health.next_retry_delay(1), 20)

    def test_second_failure(self):
        self.assertEqual(health.next_retry_delay(2), 40)

    def test_third_failure(self):
        self.assertEqual(health.next_retry_delay(3), 80)

    def test_cap_at_max(self):
        self.assertEqual(health.next_retry_delay(10), 600)  # 20*2**9 = 10240 > 600

    def test_zero_failures(self):
        self.assertEqual(health.next_retry_delay(0), 0)

    def test_negative_failures(self):
        self.assertEqual(health.next_retry_delay(-3), 0)


class TestEarliestRetryEpoch(unittest.TestCase):
    def test_none_last(self):
        self.assertEqual(health.earliest_retry_epoch(None, failures=2), 0)

    def test_normal_calculation(self):
        epoch = 1_600_000_000
        expected = epoch + health.next_retry_delay(2)  # 40 seconds
        self.assertEqual(
            health.earliest_retry_epoch(epoch, failures=2), expected
        )

    def test_with_now_unused(self):
        # now_epoch is ignored in calculation; just ensure function accepts it
        epoch = 1_600_000_000
        self.assertEqual(
            health.earliest_retry_epoch(epoch, failures=1, now_epoch=epoch + 5),
            epoch + 20,
        )


class TestIsCoolingDown(unittest.TestCase):
    def test_no_last_epoch(self):
        self.assertFalse(health.is_cooling_down(None, failures=3, now_epoch=1000))

    def test_still_cooling(self):
        last = 1_600_000_000
        now = last + 10
        self.assertTrue(health.is_cooling_down(last, failures=1, now_epoch=now))

    def test_cooldown_finished(self):
        last = 1_600_000_000
        now = last + 30  # after first delay of 20 seconds
        self.assertFalse(health.is_cooling_down(last, failures=1, now_epoch=now))


class TestSummarizeLanes(unittest.TestCase):
    def make_lane(self, name, status, latency=None, last_429=None):
        return {
            "name": name,
            "status": status,
            "latency_ms": latency,
            "last_429_epoch": last_429,
        }

    def test_all_up(self):
        lanes = [
            self.make_lane("a", "up", 100),
            self.make_lane("b", "up", 200),
        ]
        summary = health.summarize_lanes(lanes)
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["up"], 2)
        self.assertTrue(summary["all_up"])
        self.assertEqual(summary["worst_latency_ms"], 200)

    def test_mixed(self):
        lanes = [
            self.make_lane("a", "up", 100),
            self.make_lane("b", "degraded", None),
            self.make_lane("c", "down", None),
        ]
        summary = health.summarize_lanes(lanes)
        self.assertEqual(summary["up"], 1)
        self.assertEqual(summary["degraded"], 1)
        self.assertEqual(summary["down"], 1)
        self.assertFalse(summary["all_up"])
        self.assertEqual(summary["worst_latency_ms"], 100)

    def test_empty(self):
        summary = health.summarize_lanes([])
        self.assertEqual(summary["total"], 0)
        self.assertIsNone(summary["worst_latency_ms"])
        self.assertTrue(summary["all_up"])


class TestLaneStatusLine(unittest.TestCase):
    def test_normal(self):
        lane = {"name": "lane-1", "status": "up", "latency_ms": 55}
        line = health.lane_status_line(lane)
        self.assertEqual(line, "lane-1: up (55ms)")

    def test_no_latency(self):
        lane = {"name": "lane-2", "status": "down", "latency_ms": None}
        line = health.lane_status_line(lane)
        self.assertEqual(line, "lane-2: down (n/a)")


class TestParseBalance(unittest.TestCase):
    def test_remaining_key(self):
        payload = {"remaining": "42.5", "unit": "tokens"}
        parsed = health.parse_balance(payload)
        self.assertEqual(parsed["remaining"], 42.5)
        self.assertEqual(parsed["unit"], "tokens")

    def test_balance_key(self):
        payload = {"balance": 10}
        parsed = health.parse_balance(payload)
        self.assertEqual(parsed["remaining"], 10.0)
        self.assertEqual(parsed["unit"], "tokens")

    def test_quota_remaining_key(self):
        payload = {"quota_remaining": 7}
        parsed = health.parse_balance(payload)
        self.assertEqual(parsed["remaining"], 7.0)

    def test_missing_keys(self):
        payload = {"unit": "credits"}
        parsed = health.parse_balance(payload)
        self.assertIsNone(parsed["remaining"])
        self.assertEqual(parsed["unit"], "credits")

    def test_non_numeric(self):
        payload = {"remaining": "N/A"}
        parsed = health.parse_balance(payload)
        self.assertIsNone(parsed["remaining"])
        self.assertEqual(parsed["unit"], "tokens")


if __name__ == "__main__":
    unittest.main()

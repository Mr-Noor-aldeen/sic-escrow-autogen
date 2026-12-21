"""Tests for the role split and the environment each agent's server runs with.

Pure standard library: no AutoGen, no MCP server, no chain. Run with
`python3 -m unittest discover -s tests -v` from the repository root.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sic_policy as policy


class RoleSplitTests(unittest.TestCase):
    def test_poster_cannot_claim_or_submit(self):
        self.assertIn("sic_post_task", policy.POSTER_TOOLS)
        self.assertIn("sic_accept", policy.POSTER_TOOLS)
        self.assertNotIn("sic_claim", policy.POSTER_TOOLS)
        self.assertNotIn("sic_submit", policy.POSTER_TOOLS)

    def test_worker_cannot_post_or_accept(self):
        self.assertIn("sic_claim", policy.WORKER_TOOLS)
        self.assertIn("sic_submit", policy.WORKER_TOOLS)
        self.assertNotIn("sic_post_task", policy.WORKER_TOOLS)
        self.assertNotIn("sic_accept", policy.WORKER_TOOLS)

    def test_both_sides_can_read(self):
        for tool in policy.READ_TOOLS:
            self.assertIn(tool, policy.POSTER_TOOLS)
            self.assertIn(tool, policy.WORKER_TOOLS)

    def test_write_sets_do_not_overlap(self):
        self.assertTrue(policy.roles_are_disjoint())
        self.assertEqual(policy.POSTER_WRITE_TOOLS & policy.WORKER_WRITE_TOOLS, set())

    def test_filter_keeps_order_and_drops_the_rest(self):
        offered = ["sic_config", "sic_claim", "sic_accept", "sic_read_task"]
        self.assertEqual(policy.filter_tools(offered, policy.POSTER_TOOLS), ["sic_config", "sic_accept", "sic_read_task"])
        self.assertEqual(policy.filter_tools(offered, policy.WORKER_TOOLS), ["sic_config", "sic_claim", "sic_read_task"])

    def test_filter_is_empty_when_nothing_matches(self):
        self.assertEqual(policy.filter_tools(["sic_dispute", "sic_refund"], policy.WORKER_TOOLS), [])


class EnvironmentTests(unittest.TestCase):
    def test_writes_and_mainnet_are_off_by_default(self):
        env = policy.build_env("0xkey", base_env={})
        self.assertEqual(env["SIC_MCP_ALLOW_WRITES"], "false")
        self.assertEqual(env["SIC_MAINNET"], "false")
        self.assertEqual(env["SIC_MCP_MAX_TASK_USDC"], "5")
        self.assertEqual(env["SIC_RPC_URL"], policy.DEFAULT_RPC_URL)

    def test_writes_and_mainnet_require_exactly_true(self):
        for value, expected in (("true", "true"), ("1", "false"), ("TRUE", "false"), ("yes", "false")):
            env = policy.build_env("0xkey", base_env={"SIC_ALLOW_WRITES": value, "SIC_MAINNET": value})
            self.assertEqual(env["SIC_MCP_ALLOW_WRITES"], expected)
            self.assertEqual(env["SIC_MAINNET"], expected)

    def test_key_goes_to_the_child_only(self):
        env = policy.build_env("0xsecretkey", base_env={})
        self.assertEqual(env["SIC_PRIVATE_KEY"], "0xsecretkey")

    def test_unrelated_environment_is_not_forwarded(self):
        env = policy.build_env("0xkey", base_env={"AWS_SECRET_ACCESS_KEY": "leak", "GITHUB_TOKEN": "leak"})
        self.assertNotIn("AWS_SECRET_ACCESS_KEY", env)
        self.assertNotIn("GITHUB_TOKEN", env)

    def test_cap_can_be_raised_explicitly(self):
        env = policy.build_env("0xkey", base_env={"SIC_MCP_MAX_TASK_USDC": "25"})
        self.assertEqual(env["SIC_MCP_MAX_TASK_USDC"], "25")


class CapTests(unittest.TestCase):
    def test_parses_decimal_usdc_without_floats(self):
        self.assertEqual(policy.usdc_to_base_units("5"), 5_000_000)
        self.assertEqual(policy.usdc_to_base_units("4.975"), 4_975_000)
        self.assertEqual(policy.usdc_to_base_units("0.000001"), 1)
        self.assertEqual(policy.usdc_to_base_units("5.0000001"), 5_000_000)

    def test_cap_boundary(self):
        self.assertTrue(policy.within_cap("5"))
        self.assertTrue(policy.within_cap("4.999999"))
        self.assertFalse(policy.within_cap("5.000001"))
        self.assertFalse(policy.within_cap("25"))

    def test_cap_can_be_raised(self):
        self.assertTrue(policy.within_cap("25", max_usdc="25"))
        self.assertFalse(policy.within_cap("25.01", max_usdc="25"))

    def test_rejects_junk(self):
        for bad in ("", "five", "5.5.5", "-1"):
            with self.assertRaises(ValueError):
                policy.usdc_to_base_units(bad)


class SettlementTests(unittest.TestCase):
    def test_five_usdc_at_fifty_bps(self):
        fee, net = policy.settlement(5_000_000, 50)
        self.assertEqual((fee, net), (25_000, 4_975_000))

    def test_fee_plus_net_equals_amount(self):
        for amount in (1, 7, 999_999, 5_000_000, 100_000_000):
            for bps in (0, 1, 50, 99, 10_000):
                fee, net = policy.settlement(amount, bps)
                self.assertEqual(fee + net, amount)

    def test_rounding_goes_to_the_worker(self):
        self.assertEqual(policy.settlement(1, 50), (0, 1))

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            policy.settlement(-1, 50)
        with self.assertRaises(ValueError):
            policy.settlement(1_000_000, 10_001)


if __name__ == "__main__":
    unittest.main()

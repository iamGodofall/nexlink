# SPDX-License-Identifier: Apache-2.0
"""Command-line integration tests for NEXLINK research models."""
import contextlib
import io
import json
import sys
import unittest
from unittest.mock import patch

from nexlink_sim.cli import main


class CLITests(unittest.TestCase):
    def test_adaptive_dependency_analysis_is_available_from_cli(self):
        output = io.StringIO()
        argv = [
            "nexlink", "--model", "vc-router", "--topology", "ring",
            "--nodes", "4", "--traffic", "permutation", "--flits", "1",
            "--analyze-adaptive-dependencies",
        ]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            main()
        result = json.loads(output.getvalue())
        analysis = result["minimal_adaptive_channel_dependency_analysis"]
        self.assertFalse(analysis["channel_dependency_acyclic"])
        self.assertTrue(analysis["potential_deadlock_cycles"])
        self.assertEqual(analysis["destination_scope"], ["n0", "n1", "n2", "n3"])

    def test_vc_router_model_dispatches_to_integrated_router(self):
        output = io.StringIO()
        argv = [
            "nexlink", "--model", "vc-router", "--topology", "ring",
            "--nodes", "3", "--traffic", "permutation", "--flits", "2",
            "--buffer-depth", "2", "--virtual-channels", "2",
            "--link-latency", "0", "--router-latency", "0",
        ]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            main()
        result = json.loads(output.getvalue())
        self.assertEqual(result["model"], "integrated_vc_wormhole_router")
        self.assertEqual(result["experiment"]["model"], "vc-router")
        self.assertEqual(result["delivered_flits"], 6)
        self.assertEqual(result["credit_conservation"], "passed")
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_arbitration_policy_is_available_from_cli(self):
        output = io.StringIO()
        argv = [
            "nexlink", "--model", "vc-router", "--topology", "ring",
            "--nodes", "3", "--traffic", "permutation", "--flits", "1",
            "--arbitration-policy", "oldest_ready",
        ]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            main()
        result = json.loads(output.getvalue())
        self.assertEqual(result["config"]["arbitration"], "oldest_ready")
        self.assertEqual(result["credit_conservation"], "passed")

    def test_longest_wait_arbitration_policy_is_available_from_cli(self):
        output = io.StringIO()
        argv = [
            "nexlink", "--model", "vc-router", "--topology", "ring",
            "--nodes", "3", "--traffic", "permutation", "--flits", "1",
            "--arbitration-policy", "longest_wait",
        ]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            main()
        result = json.loads(output.getvalue())
        self.assertEqual(result["config"]["arbitration"], "longest_wait")
        self.assertEqual(result["credit_conservation"], "passed")

    def test_router_wide_buffer_mode_is_available_from_cli(self):
        output = io.StringIO()
        argv = [
            "nexlink", "--model", "vc-router", "--topology", "ring",
            "--nodes", "3", "--traffic", "permutation", "--flits", "2",
            "--buffer-depth", "2", "--virtual-channels", "2",
            "--link-latency", "0", "--router-latency", "0",
            "--buffer-allocation-mode", "router_wide",
        ]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            main()
        result = json.loads(output.getvalue())
        self.assertEqual(result["buffer_allocation_mode"], "router_wide")
        self.assertEqual(result["buffer_capacity_scope"], "per_router_incoming_port_pool")
        self.assertGreater(result["router_wide_total_capacity_slots"], 0)
        self.assertEqual(result["credit_conservation"], "passed")


if __name__ == "__main__":
    unittest.main()

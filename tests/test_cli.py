"""Command-line integration tests for NEXLINK research models."""
import contextlib
import io
import json
import sys
import unittest
from unittest.mock import patch

from nexlink_sim.cli import main


class CLITests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()

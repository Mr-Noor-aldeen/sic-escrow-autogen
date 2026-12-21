"""Checks the committed demo transcript against the settlement arithmetic.

The transcript is the evidence that money moved. These tests read it the way a
reviewer would: the four transactions are there, the status moves in order, and
the closing balances are exactly what a 5 USDC task at 50 bps must produce.
"""

import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import sic_policy as policy

TRANSCRIPT = os.path.join(ROOT, "demo-transcript.txt")

TASK_AMOUNT = 5_000_000          # 5 USDC, 6 decimals
POSTER_START = 10_000_000_000    # the Anvil poster key is funded with 10,000 USDC
FEE_BPS = 50

TX = {
    "post": "0x58326109f66c47d6c2168901b52e125c5ea3de8b3e48af557de6213204fe930b",
    "claim": "0x9bfe861238b41e46ea2cce7e771ef1c6a0d2dc1c999b24a5eb148ed637af6d7e",
    "submit": "0x56498a688df22d60af1ab44049dbf274a917279171ff6886bf6813859d382751",
    "accept": "0x142ab6fa43987f308c68625c21d71aa74b5365d54564aea2abde19bebd1b7dcc",
}


def load():
    with open(TRANSCRIPT, encoding="utf-8") as fh:
        return fh.read()


def unescaped(text):
    """The transcript embeds each MCP reply as a JSON string inside a JSON list.

    Undo that one layer so the reply can be read and parsed like the JSON it is.
    """
    return text.replace('\\n', '\n').replace('\\"', '"')


class TranscriptTests(unittest.TestCase):
    def setUp(self):
        self.raw = load()
        self.text = unescaped(self.raw)

    def test_all_four_transactions_are_present(self):
        for name, tx in TX.items():
            self.assertIn(tx, self.text, f"{name} transaction hash missing from the transcript")

    def test_status_moves_open_assigned_submitted_accepted(self):
        positions = []
        for status in ("Open", "Assigned", "Submitted", "Accepted"):
            m = re.search(r'"status(?:Name)?": "%s"' % status, self.text)
            idx = m.start() if m else -1
            self.assertNotEqual(idx, -1, f"status {status} not in the transcript")
            positions.append(idx)
        self.assertEqual(positions, sorted(positions), "statuses are out of order")

    def test_task_settles_to_zero_amount_after_acceptance(self):
        tail = self.text[self.text.find("=== phase 3"):]
        self.assertIn('"statusName": "Accepted"', tail)
        self.assertIn('"amountUsdc": "0.000000"', tail)

    def test_closing_balances_match_the_quote(self):
        block = self.text[self.text.find("=== balances after acceptance"):]
        rows = {}
        for line in block.splitlines():
            m = re.match(r"^(0x[0-9a-fA-F]{40}) (\d+)\b", line)
            if m:
                rows[m.group(1).lower()] = int(m.group(2))
        poster = "0x90f79bf6eb2c4f870365e785982e1f101e93b906"
        worker = "0x15d34aaf54267db7d7c367839aaf71a00a2c6a65"
        fee_to = "0x70997970c51812dc3a010c7d01b50e0d17dc79c8"
        escrow = "0xe7f1725e7734ce288f8367e1bb143e90bb3f0512"
        for addr in (poster, worker, fee_to, escrow):
            self.assertIn(addr, rows, f"balance row for {addr} missing")

        fee, net = policy.settlement(TASK_AMOUNT, FEE_BPS)
        self.assertEqual(rows[poster], POSTER_START - TASK_AMOUNT)
        self.assertEqual(rows[worker], net)
        self.assertEqual(rows[fee_to], fee)
        self.assertEqual(rows[escrow], 0)

    def test_quote_in_the_transcript_matches_the_policy(self):
        m = re.search(r'"fee": "(\d+)",\s*\n\s*"feeUsdc": "[^"]+",\s*\n\s*"workerNet": "(\d+)"', self.text)
        self.assertIsNotNone(m, "post_task quote not found in the transcript")
        fee, net = int(m.group(1)), int(m.group(2))
        self.assertEqual((fee, net), policy.settlement(TASK_AMOUNT, FEE_BPS))


if __name__ == "__main__":
    unittest.main()

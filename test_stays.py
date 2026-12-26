import json
import subprocess
import sys
import unittest
from pathlib import Path
from stay_compare_mcp import compare_stays, decode

root = Path(__file__).parent
sample = decode((root / "examples/stay.json").read_bytes())


class Cases(unittest.TestCase):
    def test_leap_day_and_incomplete_last(self):
        r = compare_stays(sample)
        self.assertEqual(r["nights"], 2)
        self.assertEqual([x["name"] for x in r["offers"]], ["B", "A", "C"])
        self.assertEqual(r["offers"][0]["total"], "680.90")
        self.assertEqual(r["offers"][0]["night_mean"], "340.45")
        self.assertFalse(r["offers"][-1]["complete"])

    def test_rounding(self):
        q = dict(sample["offers"][0], amount=1.01)
        self.assertEqual(compare_stays(dict(sample, offers=[q]))["offers"][0]["night_mean"], "0.51")

    def test_reject(self):
        for patch in [dict(currency="EUR"), dict(amount="2.00"), dict(amount=-1),
                      dict(amount=0.001), dict(amount=True), dict(amount=float("inf")),
                      dict(basis="weekly"), dict(all_fees_known=1), dict(extra_for_stay=-1)]:
            with self.assertRaises(ValueError):
                compare_stays(dict(sample, offers=[{**sample["offers"][0], **patch}]))
        for patch in [dict(arrival=sample["departure"]), dict(currency="JPY"), dict(offers=[]),
                      dict(arrival="2028-02-31"), dict(offers=sample["offers"] * 2)]:
            with self.assertRaises(ValueError):
                compare_stays(dict(sample, **patch))
        with self.assertRaises(ValueError):
            decode('{"a":1,"a":2}')

    def test_conflict(self):
        with self.assertRaises(ValueError):
            compare_stays(decode((root / "examples/stay-conflict.json").read_bytes()))

    def test_stdio(self):
        def req(i, method, params):
            return json.dumps(dict(jsonrpc="2.0", id=i, method=method, params=params))
        call = {"name":"compare_stays", "arguments":json.loads((root / "examples/stay.json").read_text())}
        lines = [req(0,"initialize",{"protocolVersion":"2025-06-18"}),
                 '{"jsonrpc":"2.0","method":"notifications/initialized"}',
                 req(1,"tools/list",{}),req(2,"tools/call",call),
                 req(3,"tools/call",dict(call,arguments={})), "{", req(4,"ping",{})]
        out = subprocess.check_output([sys.executable,"src/stay_compare_mcp/__init__.py","--stdio"],
                                      input="\n".join(lines),text=True,cwd=root)
        replies = [json.loads(s) for s in out.splitlines()]
        self.assertEqual(len(replies),6)
        self.assertEqual(replies[0]["result"]["protocolVersion"],"2025-06-18")
        self.assertEqual(replies[1]["result"]["tools"][0]["name"],"compare_stays")
        self.assertFalse(replies[2]["result"]["isError"])
        self.assertTrue(replies[3]["result"]["isError"])
        self.assertIn("error",replies[4])
        self.assertEqual(replies[5]["result"],{})

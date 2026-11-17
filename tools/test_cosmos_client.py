"""Engine-independent test of the Cosmos client's protobuf encoding/decoding (no Cosmos needed)."""
import base64
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cosmos_client as c  # noqa: E402

# Bytes the Cosmos browser sent for "armchair" (also asserted by Cosmos.selftest in extension/architect_ai/cosmos.rb).
BROWSER_ARMCHAIR = "AAAAADAKJAofCAEaEAgBEgwIARoIYXJtY2hhaXIaCQgBEgUIAhDsCBoBARIECAIQAhoCEBY="


class CosmosClientTest(unittest.TestCase):
    def test_request_matches_browser_bytes(self):
        old = dict(c.EXCLUDE_TAG)
        c.EXCLUDE_TAG["model"] = 1132  # the filter the browser sent in that capture
        try:
            self.assertEqual(base64.b64encode(c.frame(c.find_request("armchair", 22))).decode(), BROWSER_ARMCHAIR)
        finally:
            c.EXCLUDE_TAG.update(old)

    def test_varint_roundtrip(self):
        for n in (0, 1, 127, 128, 300, 1132, 1793028242):
            self.assertEqual(c.read_varint(c.vi(n), 0), (n, len(c.vi(n))))

    def test_describe_package(self):
        tag = lambda n: c.fld(7, c.fld(3, c.fld(1, n)))  # noqa: E731
        info = (c.fld(1, "Nightstand 001") + c.fld(4, "wood") + c.fld(6, c.fld(1, "/x/1/a.png")) + tag("3D Models")
                + c.fld(8, c.fv(1, 1756122631)) + c.fv(10, 2249374))
        pk = c.fv(1, 1) + c.fv(2, 2) + c.fld(3, c.fld(1, "1b24c9db-9924-4807-a329-69accef611c1")) + c.fld(4, info)
        d = c.describe(pk)
        self.assertEqual((d["id"], d["name"], d["revision"], d["availability"], d["size_bytes"]),
                         ("1b24c9db-9924-4807-a329-69accef611c1", "Nightstand 001", 1756122631, "READY_TO_DOWNLOAD", 2249374))
        self.assertEqual(d["tags"], ["3D Models"])
        self.assertEqual(d["thumbnail_url"], "/x/1/a.png")
        self.assertTrue(c.is_free(d))

    def test_paid_and_purchase_are_skipped(self):
        self.assertFalse(c.is_free({"availability": "READY_TO_PURCHASE", "paid": False}))
        self.assertFalse(c.is_free({"availability": "READY_TO_DOWNLOAD", "paid": True}))

    def test_unframe_status(self):
        ok = c.frame(b"\x0a\x01a") + b"\x80" + len(b"grpc-status: 0\r\n").to_bytes(4, "big") + b"grpc-status: 0\r\n"
        self.assertEqual(c.unframe(ok), [b"\x0a\x01a"])
        bad = b"\x80" + len(b"grpc-status: 7\r\n").to_bytes(4, "big") + b"grpc-status: 7\r\n"
        with self.assertRaises(RuntimeError):
            c.unframe(bad)


if __name__ == "__main__":
    unittest.main()

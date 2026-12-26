import copy
import json
import unittest
from catalog import ROOT, catalog, digest, inspect_package, read_json, verify


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.config = read_json(ROOT / "hub/config.json")
        self.metadata = read_json(ROOT / "plugins/top.ilay.re0.json")
        self.receipt = read_json(ROOT / "hub/catalog-signature.json")

    def test_native_manifest_exact_metadata(self):
        entry = inspect_package(self.metadata)
        self.assertEqual(entry["id"], "top.ilay.re0")
        self.assertEqual(entry["runtime"], "http-sidecar")
        self.assertEqual(entry["security"]["sandboxLevel"], "host_process")
        self.assertFalse(entry["security"]["openSource"])
        self.assertEqual(entry["storageProtocol"], "none")
        self.assertEqual(entry["compatibility"]["platforms"],
                         ["x86_64-unknown-linux-gnu", "aarch64-unknown-linux-gnu"])

    def test_bad_platform_rejected(self):
        changed = copy.deepcopy(self.metadata)
        changed["compatibility"]["platforms"] = ["any"]
        with self.assertRaisesRegex(ValueError, "platform list"):
            inspect_package(changed)

    def test_mutable_download_url_rejected(self):
        changed = copy.deepcopy(self.metadata)
        changed["downloadUrl"] = changed["downloadUrl"].replace(
            changed["downloadUrl"].split("/")[5], "main", 1)
        with self.assertRaisesRegex(ValueError, "immutable"):
            inspect_package(changed)

    def test_catalog_signature_and_tamper_rejection(self):
        body = catalog(self.config, True)
        rec = self.receipt
        self.assertEqual(digest(body), rec["catalogSha256"])
        msg = f"fbz-hub-catalog-v2\n{digest(body)}".encode()
        verify(rec["publicKeyHex"], rec["signature"], msg, rec["keyId"])
        with self.assertRaisesRegex(ValueError, "verification failed"):
            verify(rec["publicKeyHex"], rec["signature"], msg + b"!", rec["keyId"])
        self.assertIsNone(json.loads(catalog(self.config, False))["hub"]["publicKeyHex"])


if __name__ == "__main__":
    unittest.main()

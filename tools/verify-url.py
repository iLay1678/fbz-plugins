#!/usr/bin/env python3
"""Check HTTP delivery, published snapshot headers and exact ZIP SHA-256."""
import argparse
import json
from urllib.request import Request, urlopen
from pathlib import Path
from catalog import ROOT, digest, require, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--allow-unsigned", action="store_true",
                        help="explicitly permit the GitHub Raw compatibility catalog (no snapshot auth)")
    args = parser.parse_args()
    config = json.loads((ROOT / "hub/config.json").read_bytes())
    with urlopen(Request(args.url, headers={"Accept-Encoding":"identity"}), timeout=30) as res:
        data = res.read(2 * 1024 * 1024 + 1)
        require(len(data) <= 2 * 1024 * 1024, "catalog too large")
        hdr = res.headers
    catalog = json.loads(data)
    require(catalog["schemaVersion"] == "2.0" and catalog["hub"]["id"] == config["id"],
            "unexpected catalog version or hub ID")
    if not catalog["hub"].get("publicKeyHex"):
        require(args.allow_unsigned and not hdr.get("X-FBZ-Hub-Signature"),
                "unsigned catalog: use a signed endpoint or explicitly allow compatibility mode")
        print("Unsigned catalog transport (package signatures are still verified locally)")
    else:
        require(catalog["hub"]["publicKeyHex"] == config["publicKeyHex"], "hub key changed")
        sha = digest(data)
        require(hdr.get("X-FBZ-Hub-Catalog-Sha256") == sha, "catalog hash header missing or invalid")
        verify(config["publicKeyHex"], hdr.get("X-FBZ-Hub-Signature",""),
               f"fbz-hub-catalog-v2\n{sha}".encode(), config["keyId"])
        require(bool(hdr.get("ETag")), "ETag required for conditional sync")
        print("Signed catalog snapshot headers valid")
    for plugin in catalog["plugins"]:
        url = plugin["downloadUrl"]
        # Compare against audited local catalog, not arbitrary untrusted URLs.
        local = json.loads((ROOT / "v2/catalog.json").read_bytes())
        p = next((p for p in local["plugins"] if p["id"]==plugin["id"]), None)
        require(p == plugin, "remote plugin metadata differs from verified repository catalog")
        with urlopen(Request(url, headers={"Accept-Encoding":"identity"}), timeout=60) as f:
            package = f.read(plugin["release"]["sizeBytes"] + 1)
        require(len(package) == plugin["release"]["sizeBytes"] and
                digest(package) == plugin["checksumSha256"], "downloaded ZIP hash mismatch")
        print("Verified public download:", plugin["id"], plugin["version"])
    require(catalog["plugins"] == json.loads((ROOT / "v2/catalog.json").read_bytes())["plugins"],
            "remote plugin set differs from verified local catalog")


if __name__ == "__main__":
    main()

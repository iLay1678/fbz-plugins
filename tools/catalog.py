#!/usr/bin/env python3
"""Build and verify FBZ Hub v2 catalogs from exact, signed distribution ZIPs.

No private signing key is needed here. Python standard library + OpenSSL 3.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

ROOT = Path(os.environ.get("FBZ_MARKET_ROOT", Path(__file__).resolve().parent.parent)).resolve()
HEX = re.compile(r"[0-9a-f]{64}\Z")
SIGN = re.compile(r"ed25519:([A-Za-z0-9._-]{1,64}):([0-9a-f]{128})\Z")
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}\Z")
VERSION = re.compile(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def read_json(path):
    return json.loads(path.read_bytes())


def verify(pub, envelope, message, expected_key):
    require(isinstance(pub, str) and HEX.fullmatch(pub), "invalid Ed25519 public key")
    match = SIGN.fullmatch(envelope)
    require(match and match[1] == expected_key, "invalid signature envelope or unexpected key ID")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "pub.der").write_bytes(bytes.fromhex("302a300506032b6570032100" + pub))
        (d / "sig").write_bytes(bytes.fromhex(match[2]))
        (d / "msg").write_bytes(message)
        result = subprocess.run(
            ["openssl", "pkeyutl", "-verify", "-pubin", "-keyform", "DER",
             "-inkey", str(d / "pub.der"), "-rawin", "-in", str(d / "msg"),
             "-sigfile", str(d / "sig")], capture_output=True, check=False)
        require(result.returncode == 0, "Ed25519 signature verification failed")


def inspect_package(metadata):
    rel = PurePosixPath(metadata["package"])
    require(not rel.is_absolute() and ".." not in rel.parts and
            len(rel.parts) == 4 and rel.parts[0] == "packages", "invalid package path")
    plugin_id, version, name = rel.parts[1:]
    require(ID.fullmatch(plugin_id) and VERSION.fullmatch(version), "invalid package identity")
    require(name == f"{plugin_id}-{version}.zip", "ZIP filename mismatch")
    package = ROOT / rel
    data = package.read_bytes()
    sha = digest(data)
    sig_path = package.with_suffix(".sig.json")
    sig = read_json(sig_path)
    with zipfile.ZipFile(package) as z:
        info = z.infolist()
        names = [x.filename for x in info]
        require(len(info) <= 4096 and sum(x.file_size for x in info) <= 256 * 1024 * 1024,
                "package extraction bounds exceeded")
        require(len(names) == len(set(names)) and names.count("manifest.json") == 1,
                "duplicate entries or missing root manifest")
        for n in names:
            p = PurePosixPath(n)
            require(not p.is_absolute() and ".." not in p.parts and "\\" not in n,
                    "unsafe ZIP entry")
        raw = z.read("manifest.json")
        manifest = json.loads(raw)
        require(manifest["id"] == plugin_id and manifest["version"] == version,
                "manifest ID/version mismatch")
        require(sig["format"] == "fbz-local-ed25519-signature-v1" and
                sig["pluginId"] == plugin_id and sig["packageVersion"] == version and
                sig["zipSha256Hex"] == sha and sig["manifestHashHex"] == digest(raw),
                "signature does not bind ZIP and manifest")
        pub = sig["publicKeyHex"]
        require(sig["keyId"] == "pub-" + digest(pub.lower().encode())[:12],
                "publisher key ID not derived from official Hub fingerprint")
        envelope = sig["envelope"]
        verify(pub, envelope,
               "\n".join(["fbz-plugin-package-v1", plugin_id, version, sha, digest(raw)]).encode(),
               sig["keyId"])
        exec_cfg = manifest.get("exec", {})
        if exec_cfg.get("kind") == "native":
            require(manifest["runtime"] == "http", "native manifest must use http")
            binary, hashes = exec_cfg["binaries"], exec_cfg["sha256"]
            require(set(binary) == set(hashes) and bool(binary), "missing native binary hashes")
            require(set(binary) == set(metadata["compatibility"]["platforms"]),
                    "platform list must match actual native binaries")
            for platform, path in binary.items():
                require(path in names and digest(z.read(path)) == hashes[platform],
                        f"native binary checksum mismatch: {platform}")
            runtime, sandbox = "http-sidecar", "host_process"
        elif manifest["runtime"] == "wasi":
            runtime, sandbox = "wasi", "wasi_sandbox"
        else:
            # For future HTTP non-native plugins, explicit metadata describes the hosting model.
            runtime = metadata.get("runtime", "http-sidecar")
            require(runtime in ("http-sidecar", "http-remote"), "invalid HTTP runtime")
            sandbox = "remote_api" if runtime == "http-remote" else "host_process"
    txt_path = package.with_suffix(".sig.txt")
    require(txt_path.read_bytes() == (envelope + "\n").encode(), "signature TXT mismatches JSON")
    sums = "".join(f"{digest(p.read_bytes())}  {p.name}\n" for p in (package, sig_path, txt_path))
    require((package.parent / "SHA256SUMS.txt").read_text() == sums, "SHA256SUMS mismatch")
    url = urlsplit(metadata["downloadUrl"])
    require(url.scheme == "https" and url.username is None and url.password is None
            and not url.query and not url.fragment, "download URL must be immutable HTTPS")
    raw_prefix = "/iLay1678/fbz-plugins/"
    if url.hostname == "raw.githubusercontent.com":
        require(url.path.startswith(raw_prefix) and
                re.fullmatch(r"[0-9a-f]{40}/" + re.escape(str(rel)), url.path[len(raw_prefix):]),
                "raw URL must use immutable own commit and matching package path")
    elif url.hostname == "github.com":
        require(url.path.startswith(raw_prefix + "releases/download/") and url.path.endswith("/" + name),
                "release URL must point to the distribution repository")
    else:
        raise ValueError("download URL must use this repository")
    security = { "sandboxLevel": sandbox, **metadata["security"] }
    compat = {"apiVersion": manifest["apiVersion"], **metadata["compatibility"]}
    return {
        "id": plugin_id, "name": manifest["name"], "version": version,
        "description": manifest["description"], "author": metadata["author"],
        "permissions": manifest["permissions"], "iconUrl": metadata.get("iconUrl"),
        "downloadUrl": metadata["downloadUrl"], "checksumSha256": sha,
        "signature": envelope, "category": metadata["category"], "tags": metadata["tags"],
        "runtime": runtime, "storageProtocol": metadata.get("storageProtocol", "none"),
        "publisher": {"handle": metadata["author"], "keyId": sig["keyId"],
                      "publicKeyHex": pub, "anonymous": False},
        "compatibility": compat, "security": security, "pricing": metadata["pricing"],
        "rating": {"average": 0, "count": 0, "verifiedAverage": 0, "verifiedCount": 0,
                   "currentVersionAverage": 0, "currentVersionCount": 0},
        "release": {"publishedAt": metadata["release"]["publishedAt"], "sizeBytes": len(data),
                    "changelog": metadata["release"].get("changelog")}
    }


def catalog(config, signed):
    # Keep all shipped values derived from matching signed artifacts, not hand-edited copies.
    hub = {k: config[k] for k in ("id", "name", "description", "websiteUrl", "apiBaseUrl", "takedownUrl")}
    hub["publicKeyHex"] = config["publicKeyHex"] if signed else None
    datetime.fromisoformat(config["generatedAt"].replace("Z", "+00:00"))
    plugins = [inspect_package(read_json(p)) for p in sorted((ROOT / "plugins").glob("*.json"))]
    require(len({p["id"] for p in plugins}) == len(plugins), "duplicate plugin ID")
    revocations = read_json(ROOT / "hub/revocations.json")
    require(isinstance(revocations, list), "revocations must be array")
    return json_bytes({"schemaVersion": "2.0", "generatedAt": config["generatedAt"],
                       "hub": hub, "revocations": revocations, "plugins": plugins})


def headers_for(config, signed):
    receipt = read_json(ROOT / "hub/catalog-signature.json")
    sha = digest(signed)
    require(receipt["catalogSha256"] == sha and receipt["publicKeyHex"] == config["publicKeyHex"]
            and receipt["keyId"] == config["keyId"], "stale or mismatched catalog signature")
    verify(config["publicKeyHex"], receipt["signature"],
           f"fbz-hub-catalog-v2\n{sha}".encode(), config["keyId"])
    return (" /v2/catalog.json\n".lstrip() +
            "  Content-Type: application/json; charset=utf-8\n"
            "  Access-Control-Allow-Origin: *\n"
            "  Access-Control-Expose-Headers: ETag, X-FBZ-Hub-Signature, X-FBZ-Hub-Catalog-Sha256\n"
            "  Cache-Control: public, max-age=60, s-maxage=60\n"
            f"  X-FBZ-Hub-Catalog-Sha256: {sha}\n"
            f"  X-FBZ-Hub-Signature: {receipt['signature']}\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "build", "check"))
    args = parser.parse_args()
    config = read_json(ROOT / "hub/config.json")
    unsigned, signed = catalog(config, False), catalog(config, True)
    files = {"v2/catalog.json": unsigned, "site/v2/catalog.json": signed}
    if args.action != "prepare":
        files["site/_headers"] = headers_for(config, signed)
    if args.action == "check":
        for name, expected in files.items():
            require((ROOT / name).read_bytes() == expected, f"generated output stale: {name}")
    else:
        for name, content in files.items():
            path = ROOT / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    print(f"OK: signed catalog SHA-256 {digest(signed)}; {args.action}")


if __name__ == "__main__":
    main()

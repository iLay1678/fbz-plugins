#!/usr/bin/env python3
"""Trusted release-only marketplace publisher. No plugin binaries are executed."""
from __future__ import annotations
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from catalog import ID, VERSION, digest, json_bytes, read_json

MARKET = "iLay1678/fbz-plugins"
BRANCH = "main"
TOOLS = Path(__file__).resolve().parent
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
SAFE_METADATA = {"author", "category", "tags", "iconUrl", "compatibility", "security",
                 "pricing", "runtime", "storageProtocol"}


class SyncError(Exception):
    pass


def need(condition, message):
    if not condition:
        raise SyncError(message)


def subprocess_env(extra=None):
    # Keep credentials out of unrelated subprocesses and ignore ambient Git config/trace.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("FBZ_", "GIT_CONFIG_", "GIT_TRACE", "GIT_CURL_VERBOSE"))
           and k not in ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN",
                         "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_ASKPASS", "SSH_ASKPASS")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
                "GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"})
    if extra:
        env.update(extra)
    return env


def invoke(args, cwd=None, extra=None, label="command", check=True):
    try:
        result = subprocess.run(args, cwd=cwd, env=subprocess_env(extra), capture_output=True,
                                text=True, timeout=300, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise SyncError(f"{label} could not complete") from None
    if check and result.returncode:
        # Never echo tool output which might contain an authorization header or a secret.
        raise SyncError(f"{label} failed (exit {result.returncode})")
    return result


def git(args, cwd=None, token=None, check=True):
    extra = {}
    if token:
        auth = base64.b64encode(("x-access-token:" + token).encode()).decode()
        # Scoped to https://github.com and only to this git subprocess, not saved to .git/config.
        extra = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
                 "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " + auth}
    return invoke(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.autocrlf=false",
                   "-c", "protocol.file.allow=always", *args], cwd, extra, "git " + args[0], check)


def parse_version(tag):
    need(isinstance(tag, str) and tag.startswith("v") and VERSION.fullmatch(tag[1:]),
         "release-tag must be stable vX.Y.Z")
    return tag[1:]


def version_tuple(version):
    need(isinstance(version, str) and VERSION.fullmatch(version), "invalid version")
    return tuple(map(int, version.split(".")))


def asset_names(plugin_id, version):
    base = f"{plugin_id}-{version}"
    return [base + ".zip", base + ".sig.json", base + ".sig.txt", "SHA256SUMS.txt"]


def verified_assets(release, plugin_id, tag, directory):
    version = parse_version(tag)
    need(isinstance(release, dict) and release.get("tag_name") == tag and
         release.get("draft") is False and release.get("prerelease") is False and
         isinstance(release.get("published_at"), str), "expected published stable Release")
    try:
        datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
    except ValueError:
        raise SyncError("invalid release timestamp") from None
    names = asset_names(plugin_id, version)
    need(set(p.name for p in directory.iterdir()) == set(names), "release directory must contain only exact four assets")
    assets = release.get("assets", [])
    for name in names:
        matches = [a for a in assets if a.get("name") == name and a.get("state") == "uploaded"]
        need(len(matches) == 1, "release missing one required signed asset")
        meta = matches[0]
        path = directory / name
        need(path.is_file() and not path.is_symlink(), "invalid release asset file")
        need(0 < path.stat().st_size <= 64 * 1024 * 1024 and path.stat().st_size == meta.get("size"),
             "release asset size mismatch")
        expected = meta.get("digest", "")
        need(isinstance(expected, str) and expected.startswith("sha256:") and SHA.fullmatch(expected[7:]),
             "Release asset must declare SHA-256 digest")
        need(digest(path.read_bytes()) == expected[7:], "downloaded asset digest mismatch")
    package = directory / names[0]
    with zipfile.ZipFile(package) as z:
        entries = z.infolist()
        need(len(entries) <= 4096 and sum(e.file_size for e in entries) <= 256 * 1024 * 1024,
             "ZIP limits exceeded")
        need([e.filename for e in entries].count("manifest.json") == 1, "missing or duplicate root manifest")
        manifest = json.loads(z.read("manifest.json"))
    need(manifest.get("id") == plugin_id and manifest.get("version") == version,
         "manifest ID/version does not match requested release")
    return version, manifest


def download_release(source, source_token, plugin_id, tag, directory):
    need(REPOSITORY.fullmatch(source) and source_token, "invalid source repository or token")
    version = parse_version(tag)
    extra = {"GH_TOKEN": source_token, "GH_HOST": "github.com"}
    result = invoke(["gh", "api", f"repos/{source}/releases/tags/{tag}"],
                    extra=extra, label="read source Release")
    release = json.loads(result.stdout)
    need(release.get("tag_name") == tag and release.get("draft") is False
         and release.get("prerelease") is False, "source must be a published stable Release")
    for name in asset_names(plugin_id, version):
        candidates = [a for a in release.get("assets", []) if a.get("name") == name and a.get("state") == "uploaded"]
        need(len(candidates) == 1, "source Release missing required named asset")
        candidate = candidates[0]; expected = candidate.get("digest")
        need(isinstance(candidate.get("size"), int) and 0 < candidate["size"] <= 64 * 1024 * 1024
             and isinstance(expected,str) and expected.startswith("sha256:") and SHA.fullmatch(expected[7:]),
             "source asset size or digest missing/invalid")
    args = ["gh", "release", "download", tag, "--repo", source, "--dir", str(directory)]
    for name in asset_names(plugin_id, version):
        args += ["--pattern", name]
    invoke(args, extra=extra, label="download four exact public-distribution assets")
    return release


def safe_path(root, relative):
    path = root / relative
    need(not any(p.is_symlink() for p in [path, *path.parents] if p != root and root in p.parents),
         "symlinks forbidden in distribution paths")
    need(path.resolve().is_relative_to(root.resolve()), "path escapes marketplace checkout")
    return path


def checked_metadata(value):
    need(isinstance(value, dict) and set(value) <= SAFE_METADATA, "metadata contains unexpected fields")
    required = {"author", "category", "tags", "iconUrl", "compatibility", "security", "pricing"}
    need(required <= set(value), "new plugin requires complete public metadata")
    need(isinstance(value["author"], str) and 0 < len(value["author"]) <= 80, "invalid author")
    need(value["category"] in {"storage","metadata","subtitle","danmaku","music","lyrics",
                              "notification","automation","utility"}, "invalid marketplace category")
    need(isinstance(value["tags"], list) and len(value["tags"]) <= 20
         and all(isinstance(t, str) and len(t) <= 80 for t in value["tags"]), "invalid tags")
    comp = value["compatibility"]
    need(isinstance(comp, dict) and set(comp) == {"minFbzVersion", "maxFbzVersion", "platforms"},
         "invalid compatibility metadata")
    need(all(v is None or isinstance(v,str) for v in (comp["minFbzVersion"],comp["maxFbzVersion"]))
         and isinstance(comp["platforms"],list) and all(isinstance(p,str) for p in comp["platforms"]),
         "invalid compatibility values")
    sec = value["security"]
    need(isinstance(sec,dict) and set(sec) == {"allowedHosts","openSource","repoUrl","auditStatus"},
         "invalid security metadata")
    need(isinstance(sec["allowedHosts"],list) and all(isinstance(h,str) and
         re.fullmatch(r"(?:\*\.)?[a-zA-Z0-9.-]+",h) for h in sec["allowedHosts"]), "invalid declared host")
    need(isinstance(sec["openSource"],bool) and
         (sec["openSource"] or sec["repoUrl"] is None), "private source must not publish repo URL")
    need(sec["auditStatus"] in ("unverified","community_reviewed","ci_reproducible"),
         "invalid audit status")
    price = value["pricing"]
    need(isinstance(price,dict) and set(price) == {"model","priceLabel","purchaseUrl","activationType","trialAvailable"},
         "invalid pricing metadata")
    need(price["model"] in ("free","donation","freemium","paid_external") and
         price["activationType"] in ("none","remote_account","config_license_key") and
         isinstance(price["trialAvailable"],bool), "invalid pricing")
    for url in (value["iconUrl"],sec["repoUrl"],price["purchaseUrl"]):
        if url is not None:
            from urllib.parse import urlsplit
            p=urlsplit(url)
            need(isinstance(url,str) and p.scheme=="https" and p.hostname and
                 p.username is None and p.password is None and not p.query and not p.fragment,
                 "metadata URL must be public HTTPS without credentials or parameters")
    return json.loads(json.dumps(value))


def verify_catalog(root, action="check"):
    invoke([sys.executable, str(TOOLS / "catalog.py"), action], root,
           {"FBZ_MARKET_ROOT": str(root)}, f"catalog {action}")


def sign_catalog(root, key):
    need(bool(key), "missing hub signing key")
    invoke(["node", str(TOOLS / "sign-catalog.mjs")], root,
           {"FBZ_MARKET_ROOT": str(root), "FBZ_HUB_SIGNING_KEY_JSON": key}, "sign pinned hub catalog")


def compare_files(a, b, names):
    return all((a/n).is_file() and not (a/n).is_symlink() and
               digest((a/n).read_bytes()) == digest((b/n).read_bytes()) for n in names)


def version_from_metadata(meta):
    path = Path(meta["package"])
    need(len(path.parts) == 4 and path.parts[0] == "packages", "invalid existing package metadata")
    version_tuple(path.parts[2])
    return path.parts[2]


def commit(root, message):
    git(["-c","user.name=github-actions[bot]",
         "-c","user.email=41898282+github-actions[bot]@users.noreply.github.com",
         "commit","-m",message], root)
    return git(["rev-parse","HEAD"],root).stdout.strip()


def stage_update(root, release, assets, plugin_id, tag, metadata, changelog, key):
    modes = git(["ls-files","--stage"],root).stdout.splitlines()
    need(all(not line.startswith(("120000 ","160000 ")) for line in modes),
         "symlinks and submodules are not allowed in marketplace checkout")
    version, manifest = verified_assets(release, plugin_id, tag, assets)
    verify_catalog(root)  # Refuse to update a broken or stale market snapshot.
    names = asset_names(plugin_id, version)
    path = safe_path(root, f"plugins/{plugin_id}.json")
    dest = safe_path(root, f"packages/{plugin_id}/{version}")
    old = read_json(path) if path.is_file() else None
    sig = read_json(assets/names[1])
    if old:
        oldversion = version_from_metadata(old)
        need(version_tuple(version) >= version_tuple(oldversion), "refusing to roll marketplace back")
        oldsig = read_json(safe_path(root, str(Path(old["package"]).with_suffix(".sig.json"))))
        need(sig.get("publicKeyHex") == oldsig.get("publicKeyHex") and sig.get("keyId") == oldsig.get("keyId"),
             "publisher key changed; manual trust review required")
        if version == oldversion:
            need(compare_files(dest, assets, names), "same version differs; immutable asset replacement refused")
            return "unchanged", git(["rev-parse","HEAD"],root).stdout.strip()
    need(metadata is not None or old is not None, "new plugin requires an explicit public metadata file")
    item = checked_metadata(metadata if metadata is not None else
                            {k: v for k,v in old.items() if k in SAFE_METADATA})
    if manifest.get("exec",{}).get("kind") == "native":
        # Exact Rust target triples come from signed manifest, never a guessed platform.
        item["compatibility"]["platforms"] = list(manifest["exec"]["binaries"])
    # Existing arbitrary revocation records are never removed. Require manual review when
    # any record mentions this plugin or publisher; conservatively block re-publication.
    revocations = read_json(safe_path(root,"hub/revocations.json"))
    for row in revocations:
        scalars = json.dumps(row, ensure_ascii=False)
        need(plugin_id not in scalars and sig.get("keyId","__missing__") not in scalars,
             "matching revocation requires manual review")
    if dest.exists():
        need(compare_files(dest, assets, names), "existing versioned package has different bytes")
        package_commit = git(["rev-parse","HEAD"],root).stdout.strip()
    else:
        dest.mkdir(parents=True)
        for name in names:
            shutil.copyfile(assets/name,dest/name)
        git(["add","--",str(dest.relative_to(root))],root)
        package_commit = commit(root,f"release({plugin_id}): import signed v{version} assets")
    package_rel = str((dest/names[0]).relative_to(root))
    item.update({"package":package_rel,
                 "downloadUrl":f"https://raw.githubusercontent.com/{MARKET}/{package_commit}/{package_rel}",
                 "release":{"publishedAt":release["published_at"],
                            "changelog":changelog or f"{plugin_id} v{version} 已签名发布。"}})
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(json_bytes(item))
    configpath = safe_path(root,"hub/config.json")
    config = read_json(configpath)
    config["generatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    configpath.write_bytes(json_bytes(config))
    # Preparation validates all signed ZIPs and detached signatures; Hub key never reaches git.
    verify_catalog(root,"prepare")
    sign_catalog(root,key)
    verify_catalog(root,"build")
    verify_catalog(root)
    paths = [str(path.relative_to(root)), "hub/config.json","hub/catalog-signature.json",
             "v2/catalog.json","site/v2/catalog.json","site/_headers"]
    git(["add","--",*paths],root)
    final = commit(root,f"catalog({plugin_id}): publish v{version}")
    return "published",final


def sync(remote, market_token, release, assets, plugin_id, tag, metadata, changelog, key, attempts=4):
    # Two verified local commits are pushed together. A remote never sees a catalog referring to
    # missing assets. No force, no merge of stale generated catalogs, retries on changed remote.
    for attempt in range(attempts):
        with tempfile.TemporaryDirectory(prefix="fbz-market-sync-") as tmp:
            root = Path(tmp)/"checkout"
            git(["clone","--no-tags","--depth","1","--single-branch","--branch",BRANCH,
                 "--",remote,str(root)],token=market_token)
            old = git(["rev-parse","HEAD"],root).stdout.strip()
            result, final = stage_update(root,release,assets,plugin_id,tag,metadata,changelog,key)
            if result == "unchanged":
                remote_head = git(["ls-remote","origin",f"refs/heads/{BRANCH}"],root,market_token,check=False)
                if remote_head.returncode == 0 and remote_head.stdout.split()[:1] == [final]:
                    return result,final
                if attempt+1 < attempts:
                    time.sleep(1+attempt)
                continue
            push = git(["push","origin",f"HEAD:refs/heads/{BRANCH}"],root,market_token,check=False)
            # Observe actual main after push; never assume success based only on exit code.
            remote_head = git(["ls-remote","origin",f"refs/heads/{BRANCH}"],root,market_token,check=False)
            observed = remote_head.stdout.split()[0] if remote_head.returncode == 0 and remote_head.stdout.strip() else ""
            if observed == final:
                return result,final
            if push.returncode == 0 and observed:
                # Another publisher may have advanced main after ours. Retry from latest state,
                # preserving its commits and checking idempotence, never force pushing.
                pass
            elif observed == old:
                raise SyncError("market push rejected; check token permissions and branch protection")
            if attempt+1 < attempts:
                time.sleep(1+attempt)
    raise SyncError("market changed concurrently; retry the sync job")


def main():
    plugin_id = os.environ.get("FBZ_PLUGIN_ID","")
    tag = os.environ.get("FBZ_RELEASE_TAG","")
    source = os.environ.get("FBZ_SOURCE_REPOSITORY","")
    source_token = os.environ.get("FBZ_SOURCE_TOKEN","")
    market_token = os.environ.get("FBZ_MARKET_TOKEN","")
    key = os.environ.get("FBZ_HUB_SIGNING_KEY_JSON","")
    need(ID.fullmatch(plugin_id) and ".." not in plugin_id, "invalid plugin-id")
    version = parse_version(tag)
    need(bool(market_token) and bool(key), "configure market token and hub signing key")
    changelog = os.environ.get("FBZ_CHANGELOG","").strip()
    need(len(changelog) <= 4000, "public changelog too long")
    meta_file = os.environ.get("FBZ_METADATA_FILE","")
    metadata = None
    if meta_file:
        workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve()
        p = safe_path(workspace,meta_file)
        need(p.is_file() and p.stat().st_size <= 65536, "invalid public metadata file")
        metadata = checked_metadata(read_json(p))
    with tempfile.TemporaryDirectory(prefix="fbz-release-assets-") as tmp:
        directory = Path(tmp)
        release = download_release(source,source_token,plugin_id,tag,directory)
        verified_assets(release,plugin_id,tag,directory)
        result, sha = sync(f"https://github.com/{MARKET}.git",market_token,release,directory,
                           plugin_id,tag,metadata,changelog,key)
    print(f"Marketplace {result}: {plugin_id} v{version}; commit {sha}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a",encoding="utf-8") as out:
            out.write(f"result={result}\ncommit={sha}\nversion={version}\n")


if __name__ == "__main__":
    try:
        main()
    except SyncError as e:
        print(f"FBZ marketplace sync failed: {e}",file=sys.stderr)
        sys.exit(1)
    except Exception:
        # Untrusted external JSON/ZIP exceptions may include sensitive input. Never print them.
        print("FBZ marketplace sync failed: invalid release, signature, or metadata",file=sys.stderr)
        sys.exit(1)

"""End-to-end sync with disposable keys and a bare Git repository, no production tokens."""
import copy
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from catalog import ROOT, digest, json_bytes
import sync_release as s


def node(code, data=None):
    result = subprocess.run(["node","--input-type=module","-e",code],input=json.dumps(data),
                            capture_output=True,text=True,check=True)
    return json.loads(result.stdout)


def keypair():
    return node("""
      import {generateKeyPairSync} from 'node:crypto';
      const {privateKey,publicKey}=generateKeyPairSync('ed25519');
      console.log(JSON.stringify({privateKeyHex:Buffer.from(privateKey.export({format:'jwk'}).d,'base64url').toString('hex'),
        publicKeyHex:Buffer.from(publicKey.export({format:'jwk'}).x,'base64url').toString('hex')}));
    """)


def sign(key, msg):
    return node("""
      import {readFileSync} from 'node:fs';
      import {createPrivateKey,sign} from 'node:crypto';
      const x=JSON.parse(readFileSync(0,'utf8'));
      const k=createPrivateKey({key:Buffer.concat([Buffer.from('302e020100300506032b657004220420','hex'),
        Buffer.from(x.key.privateKeyHex,'hex')]),format:'der',type:'pkcs8'});
      console.log(JSON.stringify(sign(null,Buffer.from(x.msg),k).toString('hex')));
    """,{"key":key,"msg":msg})


def fixture(directory, plugin_id, version, publisher, variant=b""):
    directory.mkdir()
    name = f"{plugin_id}-{version}"
    binary = b"fixture only; never execute" + variant
    manifest = {"id":plugin_id,"version":version,"name":"Test native","description":"Fixture",
                "runtime":"http","apiVersion":"1","permissions":[{"key":"admin.menu","reason":"fixture"}],
                "exec":{"kind":"native","binaries":{"x86_64-unknown-linux-gnu":"bin/test"},
                        "sha256":{"x86_64-unknown-linux-gnu":digest(binary)}}}
    raw = json_bytes(manifest)
    package = directory/(name+".zip")
    with zipfile.ZipFile(package,"w") as z:
        z.writestr("manifest.json",raw)
        z.writestr("bin/test",binary)
    sha = digest(package.read_bytes())
    pub = publisher["publicKeyHex"]
    kid = "pub-"+digest(pub.encode())[:12]
    msg = "\n".join(["fbz-plugin-package-v1",plugin_id,version,sha,digest(raw)])
    envelope = "ed25519:"+kid+":"+sign(publisher,msg)
    receipt={"format":"fbz-local-ed25519-signature-v1","pluginId":plugin_id,
             "packageVersion":version,"zipSha256Hex":sha,"manifestHashHex":digest(raw),
             "manifestHashSource":"fbz-plugin-hub:raw-manifest","keyId":kid,
             "publicKeyHex":pub,"envelope":envelope,"localVerification":True}
    (directory/(name+".sig.json")).write_bytes(json_bytes(receipt))
    (directory/(name+".sig.txt")).write_text(envelope+"\n")
    files=[package,directory/(name+".sig.json"),directory/(name+".sig.txt")]
    sums="".join(f"{digest(f.read_bytes())}  {f.name}\n" for f in files)
    (directory/"SHA256SUMS.txt").write_text(sums)
    files.append(directory/"SHA256SUMS.txt")
    return {"tag_name":"v"+version,"draft":False,"prerelease":False,
            "published_at":"2026-12-26T00:00:00Z",
            "assets":[{"name":f.name,"state":"uploaded","size":f.stat().st_size,
                       "digest":"sha256:"+digest(f.read_bytes())} for f in files]}


META={"author":"iLay1678","category":"utility","tags":["fixture"],"iconUrl":None,
      "compatibility":{"minFbzVersion":None,"maxFbzVersion":None,"platforms":["any"]},
      "security":{"allowedHosts":["example.invalid"],"openSource":False,"repoUrl":None,
                  "auditStatus":"unverified"},
      "pricing":{"model":"free","priceLabel":None,"purchaseUrl":None,
                 "activationType":"none","trialAvailable":False}}


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        self.hub=keypair()
        self.publisher=keypair()
        self.remote=self.base/"remote.git"
        s.git(["init","--bare","--initial-branch=main",str(self.remote)])
        self.work=self.base/"seed"
        self.work.mkdir()
        s.git(["init","--initial-branch=main"],self.work)
        (self.work/"plugins").mkdir()
        (self.work/"hub").mkdir()
        (self.work/"hub/config.json").write_bytes(json_bytes({"id":"top.ilay.test-hub","name":"Fixture",
          "description":"fixture","websiteUrl":"https://example.invalid","apiBaseUrl":None,"takedownUrl":None,
          "publicKeyHex":self.hub["publicKeyHex"],"keyId":"hub-test","generatedAt":"2026-12-26T00:00:00Z"}))
        (self.work/"hub/revocations.json").write_text("[]\n")
        s.verify_catalog(self.work,"prepare")
        s.sign_catalog(self.work,json.dumps(self.hub))
        s.verify_catalog(self.work,"build")
        s.git(["add","."],self.work)
        s.commit(self.work,"fixture initial catalog")
        s.git(["push",str(self.remote),"main"],self.work)

    def sync(self, pid, version, path, release, metadata=None, key=None, **kwargs):
        return s.sync(str(self.remote),None,release,path,pid,"v"+version,metadata,"public fixture changelog",
                      json.dumps(self.hub if key is None else key),**kwargs)

    def inspect(self):
        checkout=Path(tempfile.mkdtemp(dir=self.base))
        s.git(["clone","--branch","main",str(self.remote),str(checkout)])
        s.verify_catalog(checkout)
        return checkout

    def test_full_sync_retry_and_immutable_history(self):
        pid="top.ilay.test"
        p1=self.base/"one"; r1=fixture(p1,pid,"1.0.0",self.publisher)
        result,sha1=self.sync(pid,"1.0.0",p1,r1,META)
        self.assertEqual(result,"published")
        checkout=self.inspect()
        entry=json.loads((checkout/"v2/catalog.json").read_bytes())["plugins"][0]
        self.assertEqual(entry["version"],"1.0.0")
        self.assertEqual(entry["compatibility"]["platforms"],["x86_64-unknown-linux-gnu"])
        immutable_commit=entry["downloadUrl"].split("/")[5]
        package_path=entry["downloadUrl"].split(immutable_commit+"/")[1]
        self.assertEqual(s.git(["cat-file","-e",f"{immutable_commit}:{package_path}"],checkout,check=False).returncode,0)
        pinned = subprocess.run(["git","show",f"{immutable_commit}:{package_path}"],cwd=checkout,capture_output=True,check=True).stdout
        self.assertEqual(digest(pinned),entry["checksumSha256"])
        self.assertEqual(self.sync(pid,"1.0.0",p1,r1),( "unchanged", sha1))
        alt=self.base/"alt"; ralt=fixture(alt,pid,"1.0.0",self.publisher,b"changed")
        with self.assertRaisesRegex(s.SyncError,"immutable asset replacement"):
            self.sync(pid,"1.0.0",alt,ralt)
        p2=self.base/"two"; r2=fixture(p2,pid,"1.1.0",self.publisher)
        result,sha2=self.sync(pid,"1.1.0",p2,r2)
        self.assertEqual(result,"published"); self.assertNotEqual(sha1,sha2)
        checkout=self.inspect()
        self.assertTrue((checkout/"packages"/pid/"1.0.0"/f"{pid}-1.0.0.zip").is_file())
        self.assertEqual(json.loads((checkout/"v2/catalog.json").read_bytes())["plugins"][0]["version"],"1.1.0")
        with self.assertRaisesRegex(s.SyncError,"roll marketplace back"):
            self.sync(pid,"1.0.0",p1,r1)
        # Key rotation is a manual process, not automatically accepted.
        p3=self.base/"three"; r3=fixture(p3,pid,"1.2.0",keypair())
        with self.assertRaisesRegex(s.SyncError,"publisher key changed"):
            self.sync(pid,"1.2.0",p3,r3)
        self.assertEqual(s.git(["ls-remote",str(self.remote),"refs/heads/main"]).stdout.split()[0],sha2)

    def test_tamper_missing_metadata_bad_hub_key_and_draft(self):
        pid="top.ilay.bad"; p=self.base/"bad"; release=fixture(p,pid,"1.0.0",self.publisher)
        old=s.git(["ls-remote",str(self.remote),"refs/heads/main"]).stdout.split()[0]
        with self.assertRaisesRegex(s.SyncError,"new plugin requires"):
            self.sync(pid,"1.0.0",p,release)
        with self.assertRaisesRegex(s.SyncError,"sign pinned hub catalog"):
            self.sync(pid,"1.0.0",p,release,META,key=keypair())
        draft=copy.deepcopy(release);draft["draft"]=True
        with self.assertRaisesRegex(s.SyncError,"published stable"):
            self.sync(pid,"1.0.0",p,draft,META)
        (p/f"{pid}-1.0.0.zip").write_bytes(b"corrupted")
        with self.assertRaisesRegex(s.SyncError,"size mismatch"):
            self.sync(pid,"1.0.0",p,release,META)
        self.assertEqual(s.git(["ls-remote",str(self.remote),"refs/heads/main"]).stdout.split()[0],old)

    def test_download_exact_release_assets(self):
        pid="top.ilay.test"; src=self.base/"source"; release=fixture(src,pid,"1.2.3",self.publisher)
        dest=self.base/"download";dest.mkdir()
        def fake_invoke(args, cwd=None, extra=None, label="command", check=True):
            self.assertEqual(extra,{"GH_TOKEN":"fixture-source-token","GH_HOST":"github.com"})
            if args[:2]==["gh","api"]:
                self.assertEqual(args[2],"repos/iLay1678/fixture/releases/tags/v1.2.3")
                return subprocess.CompletedProcess(args,0,json.dumps(release),"")
            self.assertEqual(args[:6],["gh","release","download","v1.2.3","--repo","iLay1678/fixture"])
            self.assertEqual(args[6:8],["--dir",str(dest)])
            self.assertEqual(args[8::2],["--pattern"]*4)
            self.assertEqual(args[9::2],s.asset_names(pid,"1.2.3"))
            for name in args[9::2]:
                (dest/name).write_bytes((src/name).read_bytes())
            return subprocess.CompletedProcess(args,0,"","")
        with patch.object(s,"invoke",side_effect=fake_invoke):
            got=s.download_release("iLay1678/fixture","fixture-source-token",pid,"v1.2.3",dest)
        self.assertEqual(s.verified_assets(got,pid,"v1.2.3",dest)[0],"1.2.3")
        bad=copy.deepcopy(got);bad["assets"][0]["digest"]="sha256:"+"0"*64
        with self.assertRaisesRegex(s.SyncError,"digest mismatch"):
            s.verified_assets(bad,pid,"v1.2.3",dest)

    def test_concurrent_publish_does_not_overwrite_other_plugin(self):
        a="top.ilay.alpha"; b="top.ilay.beta"
        pa=self.base/"alpha"; ra=fixture(pa,a,"1.0.0",self.publisher)
        pb=self.base/"beta"; rb=fixture(pb,b,"1.0.0",self.publisher)
        original=s.git
        triggered=False
        def racing(args,cwd=None,token=None,check=True):
            nonlocal triggered
            if args[0]=="push" and not triggered:
                triggered=True
                self.sync(b,"1.0.0",pb,rb,META)
            return original(args,cwd,token,check)
        with patch.object(s,"git",side_effect=racing),patch.object(s.time,"sleep"):
            result,_=self.sync(a,"1.0.0",pa,ra,META)
        self.assertEqual(result,"published")
        checkout=self.inspect()
        self.assertEqual({p["id"] for p in json.loads((checkout/"v2/catalog.json").read_bytes())["plugins"]},{a,b})


if __name__ == "__main__":
    unittest.main()

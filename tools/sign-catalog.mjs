// Sign the generated catalog snapshot (not the ZIPs) using the pinned hub public key.
// No secret is written to disk or logs. Run only in a trusted local session or explicit release CI.
import { createHash, createPrivateKey, createPublicKey, sign, verify } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
const root = process.env.FBZ_MARKET_ROOT ? resolve(process.env.FBZ_MARKET_ROOT) : resolve(import.meta.dirname, '..')
try {
  const config = JSON.parse(readFileSync(resolve(root, 'hub/config.json')))
  const body = readFileSync(resolve(root, 'site/v2/catalog.json'))
  const parsed = JSON.parse(body)
  if (parsed.schemaVersion !== '2.0' || parsed.hub.id !== config.id ||
      parsed.hub.publicKeyHex !== config.publicKeyHex) throw new Error('catalog mismatch')
  const key = JSON.parse(process.env.FBZ_HUB_SIGNING_KEY_JSON || process.env.FBZ_SIGNING_KEY_JSON || '')
  delete process.env.FBZ_HUB_SIGNING_KEY_JSON
  delete process.env.FBZ_SIGNING_KEY_JSON
  if (!/^[a-f0-9]{64}$/i.test(key.privateKeyHex || '')) throw new Error('invalid private key')
  const priv = createPrivateKey({ key: Buffer.concat([
    Buffer.from('302e020100300506032b657004220420', 'hex'), Buffer.from(key.privateKeyHex,'hex')
  ]), type: 'pkcs8', format: 'der' })
  const pub = createPublicKey(priv)
  const publicKeyHex = Buffer.from(pub.export({ format: 'jwk' }).x, 'base64url').toString('hex')
  if (publicKeyHex !== config.publicKeyHex ||
      (key.publicKeyHex && key.publicKeyHex.toLowerCase() !== publicKeyHex))
    throw new Error('key mismatch')
  const catalogSha256 = createHash('sha256').update(body).digest('hex')
  const msg = Buffer.from('fbz-hub-catalog-v2\n' + catalogSha256)
  const bytes = sign(null,msg,priv)
  if (!verify(null,msg,pub,bytes)) throw new Error('verification failed')
  const keyId = config.keyId
  const receipt = {catalogSha256,keyId,publicKeyHex,signature:'ed25519:'+keyId+':'+bytes.toString('hex')}
  writeFileSync(resolve(root, 'hub/catalog-signature.json'), JSON.stringify(receipt,null,2)+'\n')
  console.log('Catalog signature created; SHA-256:',catalogSha256)
} catch {
  console.error('Catalog signing failed. Check catalog bytes and matching configured hub key.')
  process.exitCode=1
}

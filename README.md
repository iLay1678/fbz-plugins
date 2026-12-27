# iLay FBZ Plugins

[iLay1678](https://github.com/iLay1678) · [ilay.top](https://ilay.top)

独立的 FBZ 社区插件分发仓库，使用 FBZ 外部插件市场 v2 目录协议。这里公开的是经签名的发行包、市场元数据及校验工具；私有插件源码和签名私钥仍单独保管。不是 FBZ 官方市场或审核认证。

## 插件市场源

| 方式 | 目录地址 |
| --- | --- |
| GitHub Raw（静态兼容源） | [v2/catalog.json](https://raw.githubusercontent.com/iLay1678/fbz-plugins/main/v2/catalog.json) |
| Cloudflare Workers / Pages（完整目录签名） | 部署本仓库的 `site/` 后使用 `https://<你的站点域名>/v2/catalog.json` |

在 FBZ **扩展中心 → 插件市场 → 市场源** 添加 HTTPS 目录地址，刷新目录，选择插件安装并按宿主流程审查、批准及启用。不同 FBZ 版本的按钮名称可能有差异。

GitHub Raw 不提供 `X-FBZ-Hub-Signature` 或 `X-FBZ-Hub-Catalog-Sha256` 响应头，因此 Raw 目录不声明 Hub 公钥（`null`），不是签名目录快照；原插件包的数字签名仍完整保留。对目录签名有要求的 FBZ 实例使用下方完整签名部署方案。仓库并未自动获得官方市场上架资格或部署新的 Pages 项目。实际 FBZ 市场导入、权限审批及第三方进程启动仍需在目标版本验证。

## 插件

| 插件 | 当前版本 | 类型与平台 | 发行文件 |
| --- | --- | --- | --- |
| iLay RE0 资源助手（原生） | [实时目录 JSON](v2/catalog.json) | 自动化 / 原生 Rust HTTP；Linux AMD64、ARM64 | [全部签名版本](packages/top.ilay.re0/) |

站点直接从签名目录读取当前版本、更新说明、权限、发布者及下载地址，发行流程自动维护，无需手动改写 README 的版本号。

### RE0 资源助手

- 普通签到（默认）与可选赌狗签到（可能扣积分）；使用 FBZ 插件配置，具体授权、通知与操作能力以安装版本的签名清单和页面提示为准。
- 支持 115 分享资源查询及积分二次确认解锁；不执行转存、挂载或下载。搜索入口及兼容能力按当前发行版本说明使用。
- 默认 RE0 地址为 `https://re0.ilay.workers.dev`，管理员可配置自己信任的兼容服务 HTTPS origin。目录 `allowedHosts` 列出默认和可选 API 域名，不代表原生进程具有操作系统域名沙箱；自定义 origin 会改变实际出站目标。
- 市场运行时分类为 `http-sidecar` / `host_process`，实际清单为 `runtime:http` + `exec.kind:native`，包含两个静态 Rust 二进制。需确认 FBZ 支持第三方原生托管，不额外部署 Node.js 或独立容器。请不要关闭 FBZ 的安全验签和审批限制。
- 本仓库不宣称源代码公开、官方背书或独立安全审计。未虚构评分或未验证的具体 FBZ 兼容版本。

**手动安装：** 从 [版本归档](packages/top.ilay.re0/) 下载同一版本的原始 ZIP、独立签名和校验文件。在 FBZ 本地上传，保留原有验签、批准和启用设置。首次使用可信发布者公钥时，在现有 `PLUGIN_TRUSTED_SIGNATURE_KEYS` 中追加（不要覆盖其他公钥）：

```
pub-cb2d3bed028e:8ac9b4aa3663fa8e8acde3916ce577c94c2c3b4433ecffc46c39f2e6b29f7405
```

自动同步只分发原发行 ZIP 和对应签名/校验文件，不重新压缩或修改包。验证使用模拟服务，不使用真实 RE0 凭据、不消耗积分。

## 完整签名目录部署（推荐）

当前仓库同时准备了一个完整 Ed25519 签名目录快照，采用示例 Hub 的实际协议：
`schemaVersion: "2.0"`、插件元数据、签名与吊销列表；目录签名消息为 `fbz-hub-catalog-v2\\n<SHA256>`（中间为真实换行）。完整签名快照的 `hub.publicKeyHex` 与响应头通过自验。

### Cloudflare Workers Builds（现有 `fbz-plugins` Worker）

在 Worker 的 Settings → Builds 中连接 `iLay1678/fbz-plugins`：

| 设置 | 值 |
| --- | --- |
| 生产分支 | `main` |
| 禁用构建 | 关闭 |
| 构建命令 | 留空 |
| 部署命令 | `npx wrangler deploy` |
| 根目录 | `/`（仓库根目录，不是 `/site`） |
| 构建监视路径 | `site/*` 与 `wrangler.jsonc` |

仓库根目录的 `wrangler.jsonc` 指定现有 Worker 名称及 `site/` 静态资源目录，不需要 Worker 脚本或单独的构建步骤。Workers Static Assets 同样支持 `site/_headers` 中的目录签名和 CORS 响应头。若 Git 账户显示断开，先在 [GitHub 应用授权](https://github.com/settings/installations) 恢复 Cloudflare Workers & Pages 对仓库的权限并重新连接，然后部署。其他 Worker 名称需同步修改 Wrangler 的 `name`，不要误部署到其他服务。

### Cloudflare Pages（可选）

1. Cloudflare Pages 创建项目，连接本 GitHub 仓库，生产分支 `main`。
2. Framework preset 选 None，不设置构建命令，输出目录 `site`。GitHub CI 已校验生成物。
3. Deploy 后，使用 Pages 给出的域名或自行配置的域名 + `/v2/catalog.json` 作为 FBZ 市场源。

   部署后的站点首页采用目录优先布局，提供顶部搜索及订阅源复制、分类/运行环境/收费模式筛选、最新/口碑/名称排序、签名及权限详情和下载。口碑排序仅读取目录中实际评分，无评分类目不虚构评分。展示内容直接从同源 `/v2/catalog.json` 读取，新增插件无需手工修改网页。页面不代替 FBZ 的实际安装或可信发布者审批。
4. 确认 HTTP 响应包含 `ETag`、`X-FBZ-Hub-Catalog-Sha256` 和 `X-FBZ-Hub-Signature`。仓库中的 `site/_headers` 为静态目录添加这些签名响应头和 CORS；部署后运行 `python3 tools/verify-url.py https://<实际域名>/v2/catalog.json` 验证签名及真实下载。

参照 [FBZ 插件市场文档](https://doc.videohack.shop/operations/plugins-and-metadata)、[实际示例目录](https://fbz-plugin-hub-api.1129728041.workers.dev/v2/catalog.json) 和 [Cloudflare Pages 自定义响应头](https://developers.cloudflare.com/pages/configuration/headers/)。本仓库是静态分发源，`hub.apiBaseUrl` 为 null，不模拟评分、交易、登录或公开提交 API。Workers Builds 与 Pages 二选一即可；实际项目的 Git 授权及域名由 Cloudflare 控制台管理。

## 目录结构

```
packages/<插件ID>/<版本>/       原 ZIP、.sig.json、.sig.txt、SHA256SUMS.txt
plugins/<插件ID>.json           当前市场版本、分类、标签、安全/兼容信息
hub/config.json                目录身份、固定公钥、生成时间
hub/revocations.json           吊销记录（空数组时无已知吊销）
hub/catalog-signature.json     公开目录签名凭据（不含密钥）
v2/catalog.json                GitHub Raw 静态兼容目录
site/v2/catalog.json           完整签名目录
site/_headers                 完整目录签名 HTTP 头
action.yml                   可复用 GitHub Composite Action
tools/                        自动同步、生成、验签、远程验证与回归测试
.github/workflows/             CI 校验
```

## 自动同步（推荐）

市场仓库提供可复用的 GitHub Composite Action：`iLay1678/fbz-plugins@v1`。RE0 或其他插件工程发布正式 Release 后调用；`v1` 为经过 CI 验证的主版本 Tag；后续 v1 兼容更新经验证后提升该 Tag。需要完全不可变的引用时可使用具体版本 Tag 或 commit SHA。不要从 PR、未审查分支、外部 Fork 触发有密钥的同步。

### 一次性配置

在 [GitHub Fine-grained PAT](https://github.com/settings/personal-access-tokens/new) 创建仅选择 `iLay1678/fbz-plugins` 仓库的 Token，**Repository permissions → Contents: Read and write**，设置有效期。将其保存到原插件仓库 **Settings → Secrets and variables → Actions → New repository secret**，名称 `FBZ_MARKET_TOKEN`。不需要 Workflow 权限或整个账户的 repo 访问。原插件的 `GITHUB_TOKEN` 只用于读取本仓库 Release，不能代替市场写入 Token。

市场目录签名私钥须与 `hub/config.json` 的公钥匹配。RE0 当前的 `FBZ_SIGNING_KEY_JSON` 正好是该公钥对应的私钥，可直接用于目录签名；其余插件若使用独立发布者密钥，在各自可信发行环境配置匹配 Hub 公钥的 `FBZ_HUB_SIGNING_KEY_JSON`。不要把私钥写进文件或仓库。首次新插件须提供明确公开的 [元数据模板](examples/plugin-metadata.json)，原有插件默认沿用市场元数据；发布权限/域名发生改变时务必同步审查元数据。

### 在原插件的 Release 流程调用

在原本发布 Release 的步骤之后（或另一个依赖 release job 的 job）调用：

```yaml
- name: Sync published plugin to FBZ marketplace
  uses: iLay1678/fbz-plugins@v1
  with:
    plugin-id: top.ilay.re0
    release-tag: v1.2.3 # 换成刚刚已发布的稳定 tag，例如 needs.build.outputs.version
    source-token: ${{ github.token }} # 默认当前仓库 token，contents: read 即可
    market-token: ${{ secrets.FBZ_MARKET_TOKEN }}
    hub-signing-key-json: ${{ secrets.FBZ_SIGNING_KEY_JSON }} # RE0 可复用
    changelog: "本版本公开更新说明" # 选填，绝不自动复制私有 Release 正文
    # metadata-file: .github/fbz-market.json # 新插件必须提供，已有插件可选
```

运行于 Linux GitHub-hosted runner，Action 自带 Node 22，使用 Python 3、Git、GitHub CLI 和 OpenSSL。发布源仓库可选 `source-repository`（默认调用者），`source-token` 要有读取该 Release 的权限。现有插件更新不要求 checkout 原私有仓库；新插件的 `metadata-file` 是调用者已 checkout 工作区内的公开 JSON 文件，格式见模板。支持稳定 `vX.Y.Z` 且必须已正式发布的 Release，暂不自动收录 draft 或 prerelease。

原 Release 必须提供四个不可变附件：

- `<plugin-id>-<version>.zip`
- `<plugin-id>-<version>.sig.json`（Hub 兼容独立签名 JSON）
- `<plugin-id>-<version>.sig.txt`
- `SHA256SUMS.txt`

Action 只下载上述具名附件并核对 GitHub Release 的大小与摘要；随后验签、检查 ZIP/manifest/native 二进制哈希、版本和发布者公钥，保留历史包。自动使用包含包的 commit SHA 构造不可变下载地址，更新市场元数据及原生平台，生成并签名两个目录与响应头。新包与对应目录通过同一次快速前进 push 提交至市场 `main`；新目录不会先于安装包发布。并发同步自动重试且不 force push；同版本同文件幂等，拒绝旧版本降级、同版本覆盖、匹配吊销或发布者换钥。若需要换钥或覆盖，请人工审查，不应绕过。

Action outputs: `result`（`published` / `unchanged`）、`commit`（市场提交 SHA）、`version`。公开变化会触发市场 CI；如果已正确连接 Cloudflare Workers Builds 或 Pages，main 中的站点更新会触发部署。重跑失败的市场同步不应重新发布原插件。RE0 仓库已保留独立市场同步入口用于按 tag 补录。

## 手动新增或更新插件（备用）


1. 在原插件工程完成发布，获得正式 ZIP、签名 JSON、签名文本及 SHA256SUMS.txt；不要重打包、修改已签名内容。将四个文件按 ID 和版本放入 `packages/`，提交到本仓库。每个版本的 URL 固定到含该 ZIP 的 Git commit SHA（或已上传的本仓库 Release 附件），不要用可变分支或私有下载地址作为目录下载链接。
2. 新建或修改 `plugins/<插件ID>.json`，参照 RE0 元数据。生成脚本从原 ZIP 的 manifest、实际文件大小、SHA256 及签名派生所有关键字段；Native 平台必须与清单二进制一致。更新 `hub/config.json` 的 `generatedAt` 为本轮 ISO 8601 UTC 时间。按实际情况维护吊销记录，避免旧版无声替换。
3. 运行：

   ```bash
   python3 tools/catalog.py prepare
   # 在可信本地环境或受控发行 CI 将匹配 hub 公钥的密钥 JSON
   # 注入 FBZ_HUB_SIGNING_KEY_JSON 环境变量；绝不要提交私钥。
   node tools/sign-catalog.mjs
   python3 tools/catalog.py build
   python3 tools/catalog.py check
   python3 -m unittest discover -s tools -p 'test_*.py'
   ```

   首版使用现有发布者公钥完成目录快照签名，Key ID `hub-ilay-2026`，包签名与目录签名采用不同的协议域分隔。签名脚本会拒绝公钥不匹配；若未来更换 Hub 公钥，需同时通知已钉扎该公钥的 FBZ 管理员确认轮换。GitHub CI 只检查公钥、哈希和签名，不读取私钥，不替未签名包自动背书。

4. 提交生成后的两个目录、公开签名凭据以及 `site/_headers`。CI 检查包内清单、原始 ZIP、各二进制文件、签名和目录一致性；部署 Pages 后运行远程校验。Raw 源本地验证命令：
   ```bash
   python3 tools/verify-url.py --allow-unsigned https://raw.githubusercontent.com/iLay1678/fbz-plugins/main/v2/catalog.json
   ```

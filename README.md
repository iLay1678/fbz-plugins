# iLay FBZ Plugins

[iLay1678](https://github.com/iLay1678) · [ilay.top](https://ilay.top)

独立的 FBZ 社区插件分发仓库，使用 FBZ 外部插件市场 v2 目录协议。这里公开的是经签名的发行包、市场元数据及校验工具；私有插件源码和签名私钥仍单独保管。不是 FBZ 官方市场或审核认证。

## 插件市场源

| 方式 | 目录地址 |
| --- | --- |
| GitHub Raw（静态兼容源） | [v2/catalog.json](https://raw.githubusercontent.com/iLay1678/fbz-plugins/main/v2/catalog.json) |
| Cloudflare Pages（完整目录签名） | 部署本仓库的 `site/` 后使用 `https://<你的 Pages 域名>/v2/catalog.json` |

在 FBZ **扩展中心 → 插件市场 → 市场源** 添加 HTTPS 目录地址，刷新目录，选择插件安装并按宿主流程审查、批准及启用。不同 FBZ 版本的按钮名称可能有差异。

GitHub Raw 不提供 `X-FBZ-Hub-Signature` 或 `X-FBZ-Hub-Catalog-Sha256` 响应头，因此 Raw 目录不声明 Hub 公钥（`null`），不是签名目录快照；原插件包的数字签名仍完整保留。对目录签名有要求的 FBZ 实例使用下方完整签名部署方案。仓库并未自动获得官方市场上架资格或部署新的 Pages 项目。实际 FBZ 市场导入、权限审批及第三方进程启动仍需在目标版本验证。

## 插件

| 插件 | 版本 | 类型 | 平台 | 下载 |
| --- | --- | --- | --- | --- |
| iLay RE0 资源助手（原生） | 1.2.2 | 自动化 / 原生 Rust HTTP | Linux AMD64、ARM64 | [已签名 ZIP](https://raw.githubusercontent.com/iLay1678/fbz-plugins/main/packages/top.ilay.re0/1.2.2/top.ilay.re0-1.2.2.zip) · [独立签名](packages/top.ilay.re0/1.2.2/top.ilay.re0-1.2.2.sig.txt) · [校验和](packages/top.ilay.re0/1.2.2/SHA256SUMS.txt) |

### RE0 资源助手

- 普通签到（默认）、可选赌狗签到（可能扣积分）、积分查询。
- 通过 FBZ 配置和现有 Telegram Bot 搜索 115 分享资源、二次确认解锁并显示分享链接和访问码；不执行转存、挂载或下载。
- 默认 RE0 地址为 `https://re0.ilay.workers.dev`，管理员可配置自己信任的兼容服务 HTTPS origin，另可选 TMDB 片名搜索。目录 `allowedHosts` 列出默认和可选 API 域名，不表示原生进程受到操作系统域名沙箱；自定义 origin 会改变实际出站目标。
- 市场运行时分类为 `http-sidecar` / `host_process`，实际清单是 `runtime:http` + `exec.kind:native`，含两个静态 Rust 二进制。需要 FBZ 支持第三方原生托管；不额外运行 Node 或独立容器。若目标实例要求独立 Sidecar 或不支持该原生包，请不要关闭安全限制。
- 通过 `/re0_setup` 应用配置，`/re0_diag` 检查 Telegram 权限；`/re0_search movie 62331` 或 `/re0_search tv 62331` 可按媒体类型和 TMDB ID 搜索。需要手动输入令牌或安全可访问的授权回环网页；首次使用必须通过 RE0 授权。网页需要安全转发，不能暴露不安全端口。详细安装及使用参考 [FBZ 开发文档](https://doc.videohack.shop/developers/)。
- 本仓库发布信息不宣称源码公开或经过第三方安全审计；未虚构评分或未经验证的具体 FBZ 兼容版本。

**手动安装：** 也可以下载原 ZIP 和对应签名文本，使用 FBZ 本地上传，保留原有验签、批准和启用设置。首次使用可信发布者公钥时，在现有 `PLUGIN_TRUSTED_SIGNATURE_KEYS` 中追加（不要覆盖其他公钥）：

```
pub-cb2d3bed028e:8ac9b4aa3663fa8e8acde3916ce577c94c2c3b4433ecffc46c39f2e6b29f7405
```

原发行 ZIP 及三个签名/校验文件与已发布版本的 SHA-256 完全一致。本次没有重新打包或修改插件清单，不使用真实 RE0 凭据、不签到、不扣积分。

## 完整签名目录部署（推荐）

当前仓库同时准备了一个完整 Ed25519 签名目录快照，采用示例 Hub 的实际协议：
`schemaVersion: "2.0"`、插件元数据、签名与吊销列表；目录签名消息为 `fbz-hub-catalog-v2\\n<SHA256>`（中间为真实换行）。完整签名快照的 `hub.publicKeyHex` 与响应头通过自验。

1. Cloudflare Pages 创建项目，连接本 GitHub 仓库，生产分支 `main`。
2. Framework preset 选 None，不设置构建命令，输出目录 `site`。GitHub CI 已校验生成物。
3. Deploy 后，使用 Pages 给出的域名或自行配置的域名 + `/v2/catalog.json` 作为 FBZ 市场源。
4. 确认 HTTP 响应包含 `ETag`、`X-FBZ-Hub-Catalog-Sha256` 和 `X-FBZ-Hub-Signature`。仓库中的 `site/_headers` 为静态目录添加这些签名响应头和 CORS；部署后运行 `python3 tools/verify-url.py https://<实际域名>/v2/catalog.json` 验证签名及真实下载。

参照 [FBZ 插件市场文档](https://doc.videohack.shop/operations/plugins-and-metadata)、[实际示例目录](https://fbz-plugin-hub-api.1129728041.workers.dev/v2/catalog.json) 和 [Cloudflare Pages 自定义响应头](https://developers.cloudflare.com/pages/configuration/headers/)。本仓库是静态分发源，`hub.apiBaseUrl` 为 null，不模拟评分、交易、登录或公开提交 API。尚未替用户创建 Cloudflare 项目或修改 DNS。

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
tools/                        生成、验签、远程验证与回归测试
.github/workflows/             CI 校验
```

## 后续新增或更新插件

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

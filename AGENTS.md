# AGENTS.md — 云端多 Agent 协同与无损接手规范

> **纯云端事实源**：本仓库完整自包含全部规则源码、派生产物、实机防坑约束、校验套件与发版历史，不依赖任何本地路径或历史对话上下文。任何新 Agent（Antigravity / Codex / Claude / Cursor 等）克隆本仓库并通读本文件与 [CHANGELOG.md](CHANGELOG.md)，即可无损、无缝接手维护。

## 1. 仓库心智模型：只维护源文件，产物全自动派生

**硬原则**：仓库内严禁出现机场订阅 URL、真实节点凭据、`pass`word / `uuid` / 签名私钥、节点 URI 凭据串、具体机场或 VPS 品牌名，以及与具体机场绑定的地区/节点名。

### 源文件（可编辑）与派生产物（严禁手改）

| 源文件（改后跑生成器） | 负责内容 | 自动派生的文件（勿手改） |
|---|---|---|
| [data/financial-services.yaml](data/financial-services.yaml) | 76 条已核实金融/券商域族与共享入口 | `rules/bank-*.yaml`、`rules/broker-*.yaml`、`rules/finance*.yaml`（运行 `python3 scripts/gen_financial_rules.py`） |
| [tower.yaml](tower.yaml) | Clash/Mihomo 主规则集顺序、18 个 `select` 组与基础 DNS | [tower-qx.yaml](tower-qx.yaml)、[mihomo/openclash-ruleset.conf](mihomo/openclash-ruleset.conf) |
| [rules/direct.yaml](rules/direct.yaml)、[rules/ipv6-probes.yaml](rules/ipv6-probes.yaml)、[rules/proxy.yaml](rules/proxy.yaml)、[rules/hk.yaml](rules/hk.yaml)、[rules/us.yaml](rules/us.yaml)、[rules/cn-light-extra.yaml](rules/cn-light-extra.yaml)、[rules/crypto.yaml](rules/crypto.yaml)、[rules/ai-x.yaml](rules/ai-x.yaml) | 个人置顶直连/纯 IPv6 探测拦截/代理/港美专项/加密/AI 域名规则 | 全部同步进入 [qx/rules/routing.list](qx/rules/routing.list)、[qx/rules/cn-direct.list](qx/rules/cn-direct.list) |
| [dns/mihomo.yaml](dns/mihomo.yaml)、[mihomo/tello-udp.yaml](mihomo/tello-udp.yaml) | Mihomo 高级 DNS 策略、`fake-ip-filter` 与 Tello UDP 兜底 | [mihomo/openclash-stability.conf](mihomo/openclash-stability.conf)、[dns/clashmac-travel.yaml](dns/clashmac-travel.yaml)、[mihomo/clashmac-travel.yaml](mihomo/clashmac-travel.yaml)、[shadowrocket/stability.sgmodule](shadowrocket/stability.sgmodule)、[qx/profile.conf](qx/profile.conf)、[qx/profile-cn.conf](qx/profile-cn.conf)、[qx/dns-snippet.conf](qx/dns-snippet.conf) |
| [qx/parser-core.js](qx/parser-core.js) + `qx/vendor/` | 极简备用 QX 资源解析器源码 | [qx/resource-parser.js](qx/resource-parser.js)（运行 `node scripts/build_qx_parser.js`） |
| [qx/exit-check.js](qx/exit-check.js) | QX 节点出口/TLS 纯净度体检脚本 | 被 [qx/profile.conf](qx/profile.conf) 与 [qx/profile-cn.conf](qx/profile-cn.conf) 直接引用 |

每次修改规则后，在仓库根目录运行：

```bash
python3 scripts/gen_financial_rules.py   # 仅修改 data/financial-services.yaml 时需要
python3 scripts/gen_overwrites.py        # 修改任一规则或 DNS 源后必跑
./scripts/verify.sh                      # 含 --check 同步校验、purge 路径检查、真实 mihomo -t、600+ 路由用例与 JS 校验
```

推送 `main` 后，CI 会自动运行 `python3 scripts/purge_jsdelivr.py` 刷新 jsDelivr `@main` 边缘缓存。

---

## 2. 实机踩坑硬约束（违反会导致断流或导入失败）

### OpenWrt / OpenClash 与 macOS ClashMac 物理边界
1. **`openclash-stability.conf` 的 `direct-nameserver` 与 `nameserver-policy` 严禁写 `system` 或 DoH**：OpenWrt 旁路由上 `system` 指向本机 `127.0.0.1` dnsmasq，会触发解析自回环（如 `captive.apple.com` 解析为空）；单点 DoH（如 AliDNS HTTP/2）在直连池易挂起触发 Mihomo 精确 5.0 秒超时 `SSL_ERROR_SYSCALL`。必须保留无状态双备份纯 UDP（`223.5.5.5` + `119.29.29.29`）。**例外边界**：macOS 随身 ClashMac 专用派生产物 [dns/clashmac-travel.yaml](dns/clashmac-travel.yaml) 与 [mihomo/clashmac-travel.yaml](mihomo/clashmac-travel.yaml) 不存在 OpenWrt dnsmasq 回环，允许并必须使用 `direct-nameserver: [system]`（配合 Captive Portal `system`），避免出国切 `DIRECT` 时跨墙反向发往 `223.5.5.5`；在家连已启用 OpenClash Fake-IP 的旁路由时请勿同时开启 ClashMac TUN。
2. **`dns.ipv6` 必须为 `false`**：IPv6 路线已回滚，禁止开启 IPv6 DNS 解析。
3. **`nameserver-policy` 禁止用 `rule-set:`**：塔台静态导出（含 Tailscale）不含 `rule-providers`，必须用 `geosite:` + 显式国内/Apple CDN 后缀兜底。
4. **Tailscale 保护**：[mihomo/openclash-stability.conf](mihomo/openclash-stability.conf) 的 `+rules` 只能前置 Tello UDP 500/4500 两条规则，严禁前置 `private` / `private-ip`。
5. **OpenClash 上传格式**：OpenClash 网页仅接受 `.conf` / `.txt`（不认 `.ini`），且 `dns.fake-ip-filter` 必须使用标准完整 `fake-ip-filter:`（不依赖 `+fake-ip-filter:` 嵌套语法）。
6. **顶层 `ipv6: false` 与纯 IPv6 探针双层拦截**：[tower.yaml](tower.yaml)、[tower-qx.yaml](tower-qx.yaml)、[mihomo/openclash-stability.conf](mihomo/openclash-stability.conf) 与 [mihomo/clashmac-travel.yaml](mihomo/clashmac-travel.yaml) 顶层均须保持 `ipv6: false`（塔台解析器读取顶层 `ipv6: false` 后会自动关闭导出配置的 IPv6）；纯 `AAAA`-only 探测域名（如 `v6.ipinfo.io`、`api-ipv6.ip.sb`、`6.ipw.cn`）以 [rules/ipv6-probes.yaml](rules/ipv6-probes.yaml) 为单一事实源，由生成器自动合并进 Mihomo `fake-ip-filter`、QX `dns_exclusion_list` 与 Shadowrocket `always-real-ip`，防止 Fake-IP 或 HTTP `CONNECT` 代拨远端机场 IPv6 造成检测站假阳性。严禁将双栈主站域名（如 `test-ipv6.com`、`ipinfo.io`、`ip.sb`、`google.com`）放入 `ipv6-probes.yaml`。
7. **国内外测 IP 边界与远端机场服务端行为区分**：`+.ipip.net` 须保留在 [rules/direct.yaml](rules/direct.yaml)、`nameserver-policy`（`223.5.5.5` + `119.29.29.29`）与 `fake-ip-filter` 中以直取国内真实 CDN IP；严禁将 `api.ip.sb` 改为 `DIRECT`（它是面板代理出口槽位；部分商业机场落地机在服务端按 TLS SNI 拦截 `api.ip.sb` / `ip.net.coffee`，或将 `chatgpt.com` / `claude.ai` 的 TLS SNI 强制分流至美区 `/48` IPv6 解锁池，这属于远端机场服务端策略，并非本地 IPv6 泄漏或规则故障）。

### Quantumult X
1. **官方 12 段头齐备且非空（单链统一 CDN）**：[qx/profile.conf](qx/profile.conf) 已统一使用 `fastly.jsdelivr.net`（国内外无代理均直连可达），[qx/profile-cn.conf](qx/profile-cn.conf) 保留为 1:1 兼容别名；两者必须严格包含官方 `sample.conf` 全部 12 个 `[section]` 且顺序一致，空段下必须留标准 `;` 占位注释。
2. **`[policy]` 双层零混写与严格拓扑序**：QX 不允许同一行混写显式策略名与 `server-tag-regex=.+`，且被引用组必须在引用行之前声明。因此 `[policy]` 顶部是 7 个纯正则选节点组（`出口-*`），下方是 18 个纯显式业务组（默认直指对应 `出口-*`）；去日本把 `🌍 海外默认` 改 `direct` 时，其余 14 个锁区组绝不泄漏。
3. **`.list` 严格 3 段小写策略**：QX `ip-cidr` / `ip6-cidr` 不支持 Clash 的 `, no-resolve`；内置策略必须为小写 `direct` / `reject`（不可大写）。
4. **`dns_exclusion_list` 放在 `[general]` 且禁用 Clash 通配符**：只能用精确域名或前缀 `*.suffix`（自动过滤 `stun.*`、`*.stun.*.*`、`+.`）。
5. **`[filter_remote]` 仅 3 条自托管 `.list` 且全 `opt-parser=false`**：所有外部 MetaCubeX 规则已预编译合并到 [qx/rules/routing.list](qx/rules/routing.list)、[qx/rules/ads.list](qx/rules/ads.list)、[qx/rules/cn-direct.list](qx/rules/cn-direct.list)，由 [.github/workflows/sync-qx-rules.yml](.github/workflows/sync-qx-rules.yml) 每周自动同步，确保 QX 不在更新规则时跨仓库超时。
6. **`[dns]` 旅居免改**：严禁写入 `no-system` 或无域名限定的 `doh-server`，保留系统 DNS（国内宽带 / 日本酒店本地 DNS 自动无缝接管）+ `server = /*.cn/223.5.5.5`。
7. **`resource_parser_url` 用 KOP-XIAO（`fastly.jsdelivr.net`）**：国内外直连可达，全协议通吃。

### Tower 与 Shadowrocket
- [tower.yaml](tower.yaml) 与 [tower-qx.yaml](tower-qx.yaml) 的 `dns:` 段必须保留 4 空格多行列表语法，不可序列化为流式 `[]`。
- [tower-qx.yaml](tower-qx.yaml) 必须严格 Non-IP 先于 IP/GEOIP（`private-ip` 在域名列表之后），且保持轻量防 iOS 50 MB Jetsam OOM。
- [shadowrocket/stability.sgmodule](shadowrocket/stability.sgmodule) 必须将 `+.` 转换为 `*.`。

---

## 3. 安全与变更边界

- **禁止**在未经用户明确授权时直接连接/修改局域网路由器、OpenClash 配置或重启远程网络服务。
- 任何对外分享或提交代码前，`scripts/validate.py` 会自动扫描 `FORBIDDEN_MARKERS` 与 `DOC_FORBIDDEN_MARKERS`；人工也需核查 `git diff` 确认零凭据、零订阅 URL 泄漏。

---

## 4. 发版、备份与一键回滚手册

### 日常发版
1. 改完源文件 -> 运行 `python3 scripts/gen_overwrites.py` 与 `./scripts/verify.sh`（全部通过）。
2. 提交并推送至 `main`；若为稳定里程碑，打附注版本标签：`git tag -a vYYYY.MM.DD -m "..." && git push origin vYYYY.MM.DD`。
3. 推送 `main` 或 `v*` 标签后，GitHub Actions [.github/workflows/validate.yml](.github/workflows/validate.yml) 自动全量复检；若配置了仓库变量 `MIRROR_ENABLED=true` 与密文 `GITLAB_MIRROR_URL`，[.github/workflows/mirror-gitlab.yml](.github/workflows/mirror-gitlab.yml) 会同步 `git push --mirror` 到第二云端。

### 两种回滚方式
1. **客户端零秒免 Git 回滚**：将订阅链接中的 `@main`（或 `raw.githubusercontent.com/.../main/`）改为上一次稳定标签（如 `@v2026.12.25` 或更早的 `@v2026.12.05`）：
   - `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@v2026.12.25/qx/profile.conf`
   - `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@v2026.12.25/mihomo/openclash-stability.conf`
2. **仓库历史回滚**（保留完整历史、禁止强推抹除）：
   - 撤销单次错误提交：`git revert <bad_sha>` -> `./scripts/verify.sh` -> `git push origin main`
   - 整体退回某稳定标签的内容：先核对差异 `git diff vYYYY.MM.DD..HEAD`，再通过恢复快照提交到 `main` 并 `./scripts/verify.sh` 验证后推送。

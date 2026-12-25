# Changelog & 回滚基线索引

重大稳定节点均使用不可变 Git 标签（`vYYYY.MM.DD`）标记；任意客户端直接把 URL 中的 `@main` / `main` 改为对应标签名（例如 `@v2026.12.25`，历史基线 `@v2026.12.05` 亦完整保留）即可瞬间锁回该版本。

## [main] — 2026-12-25（ClashMac 全球旅居方案、国内高频 App 提速、Stripe 后台锁定与 CDN 自动刷新）

> 稳定标签 `v2026.12.25`（commit `cdc5722`）保持不动作为零秒回滚点。

- **ClashMac 全球旅居自适应方案（不影响软路由 OpenClash）**
  - 新增 [mihomo/clashmac-travel.yaml](mihomo/clashmac-travel.yaml)（免塔台一步直连，搭配「挂载代理提供者…」注入订阅，所有 `rule-providers` 走 `fastly.jsdelivr.net` 且移除 `proxy` 字段避免冷启动死锁）与 [dns/clashmac-travel.yaml](dns/clashmac-travel.yaml)（塔台导出合并用片段）。
  - 使用 macOS 物理网卡 `direct-nameserver: [system]` 与 Captive Portal `system`，避免出国切 `🌍 海外默认 -> DIRECT` 时反向跨墙发往 `223.5.5.5`；保留软路由 [mihomo/openclash-stability.conf](mihomo/openclash-stability.conf) 严禁 `system` 的防回环约束。
- **9 款国内高频 App 提速与业务分流补齐**
  - 在 [rules/direct.yaml](rules/direct.yaml) 加入 `+.pingpongx.com`（固定直连）及 8 条被通用广告库误杀导致超时重试的风控/百川鉴权/HTTPDNS 边缘调度域（`fourier.taobao.com`、`retcode.taobao.com`、`baichuan-sdk.alicdn.com`、`nbsdk-baichuan.alicdn.com`、`nbsdk-baichuan.taobao.com`、`gia.jd.com`、`dig.bdurl.net`、`sf3-ttcdn-tos.pstatp.com`）。
  - 扩展 [rules/cn-light-extra.yaml](rules/cn-light-extra.yaml) 与 [dns/mihomo.yaml](dns/mihomo.yaml) `nameserver-policy`，补齐抖音（视频/直播）、小红书、米家、淘宝、闲鱼、美团、京东、网易邮箱与网易云音乐的高频及边缘 CDN 后缀（免触发底部 `GEOIP,CN` 现场 DNS 解析）。
  - 将米家 IoT 域（`+.io.mi.com`、`+.mijia.tech`、`+.xiaomi.net`、`+.ijai.com`）加入 `fake-ip-filter` 与 `sniffer.skip-domain`（同步至 QX 与 Shadowrocket），避免 Fake-IP 与 443 嗅探干扰私有连接握手。
  - 在 [data/financial-services.yaml](data/financial-services.yaml) 新增 Stripe 商户管理后台精确主机（76 条金融记录，归入 `🏦 银行-美国`），刻意排除 `js.stripe.com`、`checkout.stripe.com`、`billing.stripe.com`、`api.stripe.com`；`ip.net.coffee` 保留在 `🌍 海外默认`。
- **工程护栏、真实内核 CI 与 jsDelivr 自动刷新**
  - [rules/ipv6-probes.yaml](rules/ipv6-probes.yaml) 收敛为三端真实 IP 排除表单一事实源，补齐此前漏出 QX / `dns/mihomo.yaml` 的 5 条纯 IPv6 探针。
  - [scripts/gen_overwrites.py](scripts/gen_overwrites.py) 新增 `--check` 离线同步校验（同时核对本仓库 `rules/*.yaml` 已编入 `qx/rules/*.list`），[qx/filter-remote-snippet.conf](qx/filter-remote-snippet.conf) 与文档主链接统一切至 `fastly.jsdelivr.net`。
  - 新增 [scripts/purge_jsdelivr.py](scripts/purge_jsdelivr.py)，在 [.github/workflows/validate.yml](.github/workflows/validate.yml)（推送 `main`）与 [.github/workflows/sync-qx-rules.yml](.github/workflows/sync-qx-rules.yml) 自动刷新 `@main` 边缘缓存；CI 缓存并实跑官方 Mihomo `-t` 校验 4 套配置（含合并后的 `openclash-stability.conf` 与零节点 `clashmac-travel.yaml`）。

## [v2026.12.25] — 2026-12-25（三链合一、塔台原生禁 IPv6 与纯 IPv6 探针防假阳性实机验收基线）

- **IPv6 探测假阳性拦截与塔台原生禁 IPv6**
  - 新增 [rules/ipv6-probes.yaml](rules/ipv6-probes.yaml)（14 条纯 IPv6 探测域名/后缀，`REJECT`），同时在 [dns/mihomo.yaml](dns/mihomo.yaml) 的 `fake-ip-filter` 加入对应通配与精确域名，阻断 Fake-IP 与 HTTP 代理代拨 `AAAA`-only 探测站（如 `v6.ipinfo.io` 被代理节点经香港 IPv6 返回）。
  - 在 [tower.yaml](tower.yaml) 与派生 [tower-qx.yaml](tower-qx.yaml) 顶层原生写入 `ipv6: false`，确保塔台导出配置默认关闭 IPv6（不再依赖覆写模块补丁）。
- **核心链接精简至 3 条（国内外直连统一）**
  - [qx/profile.conf](qx/profile.conf) 统一切换为 `fastly.jsdelivr.net` CDN 地址，国内外无代理均直连可达；[qx/profile-cn.conf](qx/profile-cn.conf) 保留为完全一致的兼容别名。[README.md](README.md) 顶部仅保留 `qx/profile.conf`、`tower.yaml`、`mihomo/openclash-stability.conf` 3 条核心链接，其余备用链接折叠收起。
- **OpenClash / 多端稳态加固**
  - [mihomo/openclash-stability.conf](mihomo/openclash-stability.conf) 增加顶层 `ipv6: false`，防止塔台导出的配置残留 `ipv6: true` 重新打开本地 IPv6 监听。
  - 将 `+.ipip.net` 加入 [rules/direct.yaml](rules/direct.yaml) 与 [dns/mihomo.yaml](dns/mihomo.yaml)（显式国内 UDP `nameserver-policy` + `fake-ip-filter`），并同步派生至 OpenClash、Quantumult X（[qx/profile.conf](qx/profile.conf) / [qx/profile-cn.conf](qx/profile-cn.conf)）与 Shadowrocket（[shadowrocket/stability.sgmodule](shadowrocket/stability.sgmodule)），避免 `myip.ipip.net` 命中 Fake-IP 或被境外 DNS 解析到海外节点。

## [v2026.12.05] — 2026-12-05（首个云端无缝接手与多端稳态基线）

- **OpenClash / Mihomo 稳态与 5s 超时根治**
  - 移除 OpenWrt 旁路由下导致自回环的 `system`（修复 `captive.apple.com` 解析为空）与直连 HTTP/2 DoH（根治知乎、36Kr、财新、B站、淘宝、QQ 等国内直连 5.0 秒 `SSL_ERROR_SYSCALL`）。
  - `direct-nameserver`、`proxy-server-nameserver` 与国内 `nameserver-policy` 改为无状态双备份纯 UDP（`223.5.5.5` + `119.29.29.29`），并显式设置 `dns.ipv6: false`。
  - 新增网易 UU 远程（`+.uuyc.163.com`、`+.uu.163.com`）强直连与真实 IP 白名单（`fake-ip-filter` / QX `dns_exclusion_list` / Shadowrocket `always-real-ip`），解决 P2P 错误 `1001`。
- **Quantumult X 单链接零剪贴完整配置**
  - 新增 [qx/profile.conf](qx/profile.conf) 与中国大陆直连镜像版 [qx/profile-cn.conf](qx/profile-cn.conf)，严格齐备官方 12 段头与 `;` 占位注释。
  - `[policy]` 采用“7 个纯正则选节点组（`出口-*`）+ 18 个纯显式业务组（严格拓扑序）”分层设计，默认直连对应出口，旅日一键切换 `🌍 海外默认 -> direct` 零泄漏。
  - 将全部 34 条规则预编译为 3 个自托管 `opt-parser=false` 原生列表（`routing.list`、`ads.list`、`cn-direct.list`），消除跨仓库拉取失败并支持 GitHub Actions 每周自动同步；启用标准 KOP-XIAO 资源解析器（`fastly.jsdelivr.net`）。
- **Shadowrocket / Tower**
  - 双模板架构（[tower.yaml](tower.yaml) 满血版 + [tower-qx.yaml](tower-qx.yaml) ~5,600 行防 iOS OOM 轻稳版）及 [shadowrocket/stability.sgmodule](shadowrocket/stability.sgmodule)。
- **跨 Agent 与云端工程化**
  - 新增 [AGENTS.md](AGENTS.md)、[CLAUDE.md](CLAUDE.md)、[CHANGELOG.md](CHANGELOG.md)、[scripts/verify.sh](scripts/verify.sh) 与可选 GitLab 灾备同步工作流 [.github/workflows/mirror-gitlab.yml](.github/workflows/mirror-gitlab.yml)。

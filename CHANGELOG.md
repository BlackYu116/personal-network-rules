# Changelog & 回滚基线索引

重大稳定节点均使用不可变 Git 标签（`vYYYY.MM.DD`）标记；任意客户端直接把 URL 中的 `@main` / `main` 改为对应标签名（例如 `@v2026.12.05`）即可瞬间锁回该版本。

## [Unreleased] — 2026-12-25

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

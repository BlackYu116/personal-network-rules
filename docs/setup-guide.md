# 各客户端安装与使用手册（Raw 链接总指南）

仓库所有产物均可通过 GitHub Raw URL 直接导入或下载，无需翻找本地文件。

---

## 1. 塔台（Tower）：统一管节点，按端导两套方案

在塔台只维护一份机场订阅与节点列表（**不要开启自动更新订阅/代理集合，开启“优先使用规则集”**），在「规则 → 导入」分别导入：

- **Clash / Mihomo 满血版（ClashMac / OpenClash）**：
  `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower.yaml`
- **iOS 轻稳版（Quantumult X / Shadowrocket）**：
  `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower-qx.yaml`

两套方案均有 **18 个 `select` 策略组**（禁止自动测速切换保护账户风控）：
- `🏦 银行-内地`、`🍎 Apple CDN` 默认 `DIRECT`。
- `🌍 海外默认`、`🤖 AI / X`、`🏦 金融`、`🪙 Crypto`、`🇭🇰 香港服务`、`🇺🇸 美国服务`、港/美/新银行与券商初始 `REJECT`，使用哪组就在客户端手选固定纯净节点；`📈 富途/Moomoo`、`📈 Webull`、`📈 Tiger` 默认跟随 `📈 券商-香港`。
- **全球旅居一键切换**：在国内时 `🌍 海外默认` 手选港/日/新高速节点；**出国（如日本）只需将 `🌍 海外默认` 改为 `DIRECT`**，日本本地网络、酒店认证页、中国网站、Apple CDN 与 Tello 均直连，而 AI/X、银行、券商与港美服务依然死锁各自纯净节点。

---

## 2. OpenClash（软路由旁路由）

1. 在塔台导入 `tower.yaml` 并导出完整 Clash/Mihomo 配置，上传并切换到该配置。
2. **下载并上传稳态模块（强烈推荐，兼容 Tailscale）**：
   - 下载地址（右键另存为 `.conf`）：
     `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/openclash-stability.conf`
   - 在 OpenClash「运行状态」→「覆写模块」→ 上传此 `.conf`（**匹配配置文件填 `all`**）→ 启用 → 重启插件。
   - 效果：补齐 Mihomo `nameserver-policy`（内置显式国内与 Apple CDN 兜底，不依赖 `GeoSite.dat` 或 `rule-set:`）、完整 `fake-ip-filter`（Tello ePDG / 酒店认证页 / Apple Push / NTP / STUN）、`sniffer` 嗅探、`tcp-concurrent` 并发与 Tello UDP 500/4500 直连。
   - **冲突提醒**：开启本模块后，OpenClash 自带的 `Tello` / `Wi-Fi Calling` 覆写模块可保持关闭避免重复。
3. **可选自动更新规则集模块（仅非 Tailscale 配置启用）**：
   - `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/openclash-ruleset.conf`
   - 含内置 Tailscale 节点/前置规则的配置**不要**启用此模块，以免通用私网规则抢在 Tailscale 前面。
4. **OpenClash 网页建议确认的 3 个开关**：
   - 「覆写设置」→「TUN 堆栈类型」：若 `gVisor` 偶发微卡顿可切换为 `mixed` 观察 48 小时；
   - 「模式设置」→「防火墙流量卸载」：保持「无」（避免与 TUN/Fake-IP 冲突）；
   - 「插件设置」→「禁用 QUIC」：保持开启（海外 UDP 443 回落 TCP 更稳）。

---

## 3. ClashMac（macOS 客户端）

- 直接导入塔台基于 `tower.yaml` 导出的配置即可。
- 如需补全高级分流 DNS 与 Tello UDP 兜底，可在 ClashMac 配置覆写（Override/Merge）中合并以下两份：
  - `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/dns/mihomo.yaml`
  - `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/tello-udp.yaml`

---

## 4. Quantumult X（iOS 主力）

塔台直接导出 QX 会将规则展开为本地文本。建议按以下步骤替换为“远程原生轻量列表”，把内存压回 15–20 MB、彻底消除 50 MB Jetsam 卡死重启：

1. 在塔台导入 `tower-qx.yaml` 并导出导入 QX，保留里面的 `[server_local]`（节点）和 `[policy]`（18 个策略组）。
2. 将配置中的 `[general]`（含 `resource_parser_url`）、`[filter_remote]`、`[filter_local]` 替换为下方片段内容：
   - `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/filter-remote-snippet.conf`
   - 说明：22 个仓库自建列表已预编译为 `qx/rules/*.list`（`opt-parser=false`，零 JS 解析开支），`private-ip` 与 `geoip-cn` 位于 `[filter_remote]` 最底部，确保 Non-IP 严格先于 IP/GEOIP。
3. 在本机配置合并 `[general]` 下的 `dns_exclusion_list` 与 `[dns]`：
   - `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/dns-snippet.conf`
   - 含 `no-ipv6`、纯 IP DoH、`server=/*.cn/223.5.5.5` 以及 Tello/酒店认证页/Push/NTP/STUN 防 Fake-IP 过滤；出国时按文件内注释切换到 `1.1.1.1 / 8.8.8.8`。
4. **节点纯净度体检脚本（可选手动运行）**：
   - `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/exit-check.js`（详见 [node-quality.md](node-quality.md)）。

---

## 5. Shadowrocket（小火箭）

1. 在塔台导入 `tower-qx.yaml` 并导出给 Shadowrocket（仅 ~5,600 条域名 + `GEOIP,CN,DIRECT`，轻量不膨胀）。
2. 在 Shadowrocket「配置 → 模块 → +」直接粘贴以下 Raw URL 安装稳态模块：
   - `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/shadowrocket/stability.sgmodule`
   - 自动启用 `ipv6 = false`、Captive Portal / LAN 跳过代理，以及 Tello ePDG / Push / NTP / STUN 真实 IP 解析。

---

## 6. Tello Wi-Fi Calling 与 DNS 排障要点

- Tello（`+.tello.com`、`+.wifi.t-mobile.com`、`+.mnc240/260.mcc310.pub.3gppnetwork.org`）与酒店认证页探针（`captive.apple.com` 等）全部在 [rules/direct.yaml](../rules/direct.yaml) 置顶 `DIRECT`。
- 如果 Tello 仍无法注册：先确认上述稳态模块已生效且 ePDG 域名在设备查到的是**真实公网 IP**（而非 `198.18.x.x` Fake-IP）；切换飞行模式 10 秒后重连 Wi-Fi 清除旧 DNS 缓存；再排查是否受上层路由器 NAT 或 UDP 500/4500 阻断影响。

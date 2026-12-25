# 各客户端安装与使用手册（jsDelivr 直连链接总指南）

仓库所有产物均可通过 `fastly.jsdelivr.net` CDN URL 直接导入或下载（国内外无代理均直连可达，push 后由 CI 自动刷新缓存），无需翻找本地文件。

---

## 1. 塔台（Tower）：统一管节点，按端导两套方案

在塔台只维护一份机场订阅与节点列表（**不要开启自动更新订阅/代理集合，开启“优先使用规则集”**），在「规则 → 导入」分别导入：

- **Clash / Mihomo 满血版（ClashMac / OpenClash，内置 `ipv6: false` 与纯 IPv6 探测拦截）**：
  `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/tower.yaml`
- **iOS 轻稳版（Shadowrocket / 塔台直导 QX，备用）**：
  `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/tower-qx.yaml`

两套方案均有 **18 个 `select` 策略组**（禁止自动测速切换保护账户风控）：
- `🏦 银行-内地`、`🍎 Apple CDN` 默认 `DIRECT`。
- `🌍 海外默认`、`🤖 AI / X`、`🏦 金融`、`🪙 Crypto`、`🇭🇰 香港服务`、`🇺🇸 美国服务`、港/美/新银行与券商初始 `REJECT`，使用哪组就在客户端手选固定纯净节点；`📈 富途/Moomoo`、`📈 Webull`、`📈 Tiger` 默认跟随 `📈 券商-香港`。
- **全球旅居一键切换**：在国内时 `🌍 海外默认` 手选港/日/新高速节点；**出国（如日本）只需将 `🌍 海外默认` 改为 `DIRECT`**，日本本地网络、酒店认证页、中国网站、Apple CDN 与 Tello 均直连，而 AI/X、银行、券商与港美服务依然死锁各自纯净节点。

---

## 2. OpenClash（软路由旁路由）

1. 在塔台导入 `tower.yaml` 并导出完整 Clash/Mihomo 配置，上传并切换到该配置。
2. **下载并上传稳态模块（强烈推荐，兼容 Tailscale）**：
   - 下载地址（右键另存为 `.conf`）：
     `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/mihomo/openclash-stability.conf`
   - 在 OpenClash「运行状态」→「覆写模块」→ 上传此 `.conf`（**匹配配置文件填 `all`**）→ 启用 → 重启插件。
   - 效果：补齐 Mihomo `nameserver-policy`（内置显式国内与 Apple CDN 兜底，不依赖 `GeoSite.dat` 或 `rule-set:`）、完整 `fake-ip-filter`（Tello ePDG / 酒店认证页 / Apple Push / 米家 IoT / NTP / STUN / 纯 IPv6 探针）、`sniffer` 嗅探、`tcp-concurrent` 并发与 Tello UDP 500/4500 直连。
   - **冲突提醒**：开启本模块后，OpenClash 自带的 `Tello` / `Wi-Fi Calling` 覆写模块可保持关闭避免重复。
3. **可选自动更新规则集模块（仅非 Tailscale 配置启用）**：
   - `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/mihomo/openclash-ruleset.conf`
   - 含内置 Tailscale 节点/前置规则的配置**不要**启用此模块，以免通用私网规则抢在 Tailscale 前面。
4. **OpenClash 网页建议确认的 3 个开关**：
   - 「覆写设置」→「TUN 堆栈类型」：若 `gVisor` 偶发微卡顿可切换为 `mixed` 观察 48 小时；
   - 「模式设置」→「防火墙流量卸载」：保持「无」（避免与 TUN/Fake-IP 冲突）；
   - 「插件设置」→「禁用 QUIC」：保持开启（海外 UDP 443 回落 TCP 更稳）。

---

## 3. ClashMac（macOS 全球旅居自适应）

随身 MacBook 出国切 `🌍 海外默认 -> DIRECT` 时，**不要**照搬软路由的 [mihomo/openclash-stability.conf](../mihomo/openclash-stability.conf)（其 `direct-nameserver` 固定为国内纯 UDP，海外直连会跨墙反向查询 `223.5.5.5`）。请改用专为 macOS 设计的旅居自适应方案（`direct-nameserver: [system]`，Captive Portal 探针强制 `system`）：

### 方式 A（推荐）：1 条链接免塔台 + 挂载代理提供者

1. 先在 ClashMac「配置文件」页添加你的机场远程订阅。
2. 点「导入远程配置」粘贴下方链接并切为当前配置：
   `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/mihomo/clashmac-travel.yaml`
   （全部 34 个规则集走 `fastly.jsdelivr.net` 且无 `proxy` 字段，避免首次冷启动时 `🌍 海外默认=REJECT` 导致拉取死锁。）
3. 对该配置执行「挂载代理提供者…」（`Mount Proxy Providers…`）勾选你的订阅，节点即自动注入全部 18 个策略组。
4. 国内按需手选固定出口；出国（如赴日）只需将 `🌍 海外默认` 一键切为 `DIRECT`，当地与海外直连域名立即走物理网卡 `system` DNS，酒店认证页秒弹，锁区业务仍稳锁各自纯净出口。

### 方式 B：继续从塔台导出带内置 Tailscale / 节点的本地配置

- 导入后在文本编辑器合并 [dns/clashmac-travel.yaml](../dns/clashmac-travel.yaml) 的 `sniffer:` 与 `dns:` 段，或在 ClashMac「内核设置… → DNS」将直连 DNS 设为 `system`。
- **防双层代理提醒**：在家连接已开启 OpenClash Fake-IP 的旁路由时，无需同时打开 ClashMac TUN（避免 `system` DNS 读到上层 `198.18.x.x` Fake-IP）；单独使用（主路由、手机热点、咖啡厅、酒店 Wi-Fi）时开启即可。

---

## 4. Quantumult X（iOS 主力，1 条链接零编辑）

无需经过塔台、也无需任何文本复制剪贴。QX 直接下载仓库生成的完整配置文件，再在 App 图形界面添加机场订阅即可：

1. **下载 1 条完整配置（唯一需要粘贴的链接）**：
   - 打开 QX「设置 → 配置文件 → 下载」，粘贴下方 URL 并启用：
     `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/qx/profile.conf`
   - 已全部内置：
     - **KOP-XIAO 标准资源解析器**（通过 `fastly.jsdelivr.net` 国内外直连，全协议与各类机场订阅原生支持）；
     - 7 个纯节点出口组（`🌐 出口-默认`、`🇭🇰 出口-香港`、`🇺🇸 出口-美国`、`🇸🇬 出口-新加坡`、`🏦 出口-金融`、`🪙 出口-Crypto`、`🤖 出口-AI`）+ 18 个业务策略组（默认直指各自专属 `出口-*`，不用逐个从 `reject` 翻开关）；
     - **3 个全部托管在你自己 GitHub 仓库的预编译原生 `.list` 规则**（[routing.list](../qx/rules/routing.list)、[ads.list](../qx/rules/ads.list)、[cn-direct.list](../qx/rules/cn-direct.list)，全部 `opt-parser=false`、无需跑规则解析器，常驻内存仅 15–20 MB，GitHub Actions 每周自动同步上游）；
     - `excluded_routes`、`dns_exclusion_list`、`fallback_udp_policy = reject`、`server_check_timeout = 3000` 与 [exit-check.js](../qx/exit-check.js)。
2. **加好你的节点 / 订阅后只需选 7 个 `出口-*`**：
   - 按你自己的方式在 QX「节点」里加好自用节点或订阅（如加非原生 QX 订阅，开启卡片里的「资源解析器」即可）。
   - 回到主界面策略组，只需在顶部的 7 个 `出口-*` 组选好固定节点，下面 18 个业务组会自动跟随对应出口，立即全线可用。
   - 点一次「更新全部资源」，拉齐 3 条自托管 `.list` 规则即可。
3. **全球旅居免改配置**：
   - 本配置故意不开启 `no-system` 与全局 `doh-server`，保留系统 DNS 自动切换能力：在国内自动用宽带 DNS + `223.5.5.5` / `119.29.29.29`；出国（如日本）只需在首页把 `🌍 海外默认` 一键改为 `direct`，当地网络与酒店认证页直接用日本本地 DNS，中国网站仍走 `223.5.5.5`，所有代理组继续在远端节点解析，**全程不改一行配置文件**。

> **备选（如果你习惯继续从塔台导出 QX）**：导入 `tower-qx.yaml` 后直接导出到 QX 也能直接使用（已精简为 ~5,600 条，不再要求手工拼接片段）；但上述 `qx/profile.conf` 更简单且完整自带 DNS 排除表、旅居免改 DNS、`excluded_routes` 与 `出口体检`。
> **分拆复用（仅高级自定义备用）**：[qx/filter-remote-snippet.conf](../qx/filter-remote-snippet.conf)、[qx/dns-snippet.conf](../qx/dns-snippet.conf)。
> **节点纯净度体检**：主界面长按节点即可使用已内置的 `出口体检` 脚本，详情见 [node-quality.md](node-quality.md)。

---

## 5. Shadowrocket（小火箭）

1. 在塔台导入 `tower-qx.yaml` 并导出给 Shadowrocket（仅 ~5,600 条域名 + `GEOIP,CN,DIRECT`，轻量不膨胀）。
2. 在 Shadowrocket「配置 → 模块 → +」直接粘贴以下 CDN URL 安装稳态模块：
   - `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/shadowrocket/stability.sgmodule`
   - 自动启用 `ipv6 = false`、Captive Portal / LAN 跳过代理，以及 Tello ePDG / Push / NTP / STUN 真实 IP 解析。

---

## 6. Tello Wi-Fi Calling 与 DNS 排障要点

- Tello（`+.tello.com`、`+.wifi.t-mobile.com`、`+.mnc240/260.mcc310.pub.3gppnetwork.org`）与酒店认证页探针（`captive.apple.com` 等）全部在 [rules/direct.yaml](../rules/direct.yaml) 置顶 `DIRECT`。
- 如果 Tello 仍无法注册：先确认上述稳态模块已生效且 ePDG 域名在设备查到的是**真实公网 IP**（而非 `198.18.x.x` Fake-IP）；切换飞行模式 10 秒后重连 Wi-Fi 清除旧 DNS 缓存；再排查是否受上层路由器 NAT 或 UDP 500/4500 阻断影响。

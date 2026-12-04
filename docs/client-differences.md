# 多端差异与全球旅居使用指南

同一份业务规则（`data/financial-services.yaml`、`rules/*.yaml`）通过 `scripts/gen_overwrites.py` 自动派生两套塔台（Tower）模板与各自客户端的配套调优片段，既保单一事实源不漂移，又发挥不同内核的原生优势。

## 1. 两套塔台导入地址与适用设备

在塔台「规则 → 导入」分别导入两条地址（节点与订阅仍只在塔台管理一份）：

| 方案 | 塔台导入 Raw URL | 适用客户端 | 核心优化 |
|---|---|---|---|
| **满血版** | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower.yaml` | **ClashMac / OpenClash**（Mihomo 内核） | 完整 `geosite/cn`（11 万+条）+ `geoip/cn`（5,400+ 条）+ `private-ip,DIRECT,no-resolve` 置顶；配合 `mihomo/openclash-stability-overwrite.ini` 吃满 `nameserver-policy`、Sniffer 与 Tello UDP 兜底 |
| **移动轻稳版** | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower-qx.yaml` | **Quantumult X / Shadowrocket**（iOS） | 1) 严守 Non-IP 置顶、IP/GeoIP 置底（`private-ip` 移至域名规则之后，不提前触发 DNS）<br>2) 用 MetaCubeX `geolocation-cn`（~5,574 条）+ `rules/cn-light-extra.yaml` + 原生 `GEOIP,CN,DIRECT` 替代 11 万条 `cn.yaml`，把 iOS 扩展内存压回 **15–20 MB** 避免 50 MB Jetsam 杀进程 |

## 2. 18 个策略组与“全球一套规则”用法

模板共有 **18 个 `select` 策略组**（禁用 `url-test`/`fallback` 自动换线，保护银行/券商/AI 风控）：

- **日常跟随地区切换的总开关（1 组）**：
  - `🌍 海外默认`：在中国大陆时手动选主力高速出口（推荐香港/日本/新加坡稳定节点）；**出国（如去日本/美国/欧洲）时一键切为 `DIRECT`**，当地网络与酒店 Wi-Fi 立即直连，同时中国网站、`🍎 Apple CDN` 与 Tello 仍保持 `DIRECT`。
- **默认 `DIRECT`（2 组）**：
  - `🏦 银行-内地`：大陆银行与内地分行入口。
  - `🍎 Apple CDN`：MetaCubeX `apple-cn`（App Store、系统更新、测速 `mensura.cdn-apple.com` 等加速 CDN；不含 `apple.news` 与 `gateway.icloud.com`），无论国内外均就近走本地苹果 CDN。
- **独立死锁固定纯净节点（14 组，均初始 `REJECT`，不随 `🌍 海外默认` 联动）**：
  - `🤖 AI / X`（X、Claude、ChatGPT、Gemini、Perplexity、Copilot、Cursor）
  - `🏦 金融`（IBKR、渣打、HSBCnet、Citi/Amex/TD 等共享金融入口）
  - `🪙 Crypto`（交易所、TradingView）
  - 地区银行：`🏦 银行-香港`、`🏦 银行-美国`、`🏦 银行-新加坡`
  - 地区券商：`📈 券商-香港`、`📈 券商-美国`、`📈 券商-新加坡`
  - 跨地区品牌共享组（默认跟随 `📈 券商-香港`）：`📈 富途/Moomoo`、`📈 Webull`、`📈 Tiger`
  - 非金融地区扩展组：`🇭🇰 香港服务`（维护在 [rules/hk.yaml](../rules/hk.yaml)）、`🇺🇸 美国服务`（维护在 [rules/us.yaml](../rules/us.yaml)）
- **可切换拦截（1 组）**：`🛑 广告过滤`（默认 `REJECT`；遇误杀时可临时改切 `🌍 海外默认` 排错）。

> 关键设计：**`🤖 AI / X`、`🏦 金融` 与各地区银行/券商不再默认指向 `🌍 海外默认`**。因此在日本把 `🌍 海外默认` 改为 `DIRECT` 时，X、AI、港美银行与券商仍死锁在各自手选的纯净出口上，不会泄漏成日本本地 IP。

## 3. 各客户端特性发挥与补齐步骤

| 客户端 | 从塔台导出后还建议补充的本机/覆写模块 | 发挥的独门特性 |
|---|---|---|
| **OpenClash（旁路由）** | 1) 添加 [mihomo/openclash-stability-overwrite.ini](../mihomo/openclash-stability-overwrite.ini)（Tailscale 兼容，零 `rule-set:` 依赖）<br>2) 非 Tailscale 配置可叠加 [mihomo/openclash-ruleset-overwrite.ini](../mihomo/openclash-ruleset-overwrite.ini)<br>3) 界面建议：TUN 堆栈试切 `mixed`、流量卸载保持「无」、禁用 QUIC 保持「开启」 | `nameserver-policy` 按 `geosite` 分流（纯静态导出也能启动）+ `respect-rules` + `+fake-ip-filter` 追加合并（防 Tello/推送/酒店认证页翻车）+ `sniffer` + `tcp-concurrent` + Tello UDP 500/4500 直连 |
| **ClashMac** | 可选合并 [dns/mihomo.yaml](../dns/mihomo.yaml) 与 [mihomo/tello-udp.yaml](../mihomo/tello-udp.yaml) | 与 OpenClash 共用同一套 Mihomo 内核规则与 `nameserver-policy` |
| **Quantumult X** | 1) 用 [qx/filter-remote-snippet.conf](../qx/filter-remote-snippet.conf) 替换展开的本地规则（22 个自建 `.list` 且 `opt-parser=false`）<br>2) 按 [qx/dns-snippet.conf](../qx/dns-snippet.conf) 配置 `[general]` 的 `dns_exclusion_list` 与 `[dns]`（`no-ipv6` + `server=/*.cn/223.5.5.5`）<br>3) 可保留 `qx/exit-check.js` 节点体检 | iOS 最低内存占用（15–20 MB）、原生 `geoip, cn, DIRECT` 零 JS 解析开支、支持退出检测脚本与本地重写 |
| **Shadowrocket** | 直接导入 `tower-qx.yaml` 导出结果即可 | 原生支持轻量规则集与 `GEOIP,CN,DIRECT`，不展开几十万行 |

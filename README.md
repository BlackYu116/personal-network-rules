# Personal Network Rules

**只维护业务分流，不绑定机场、VPS、节点名称或国家标签。** 节点凭据仅在客户端/塔台（Tower）管理；仓库本身完整包含源码、派生产物、实机踩坑规范（[AGENTS.md](AGENTS.md)）与自动化测试，任何新 Agent 云端拉取即可无缝接手。

## 只记这 3 条链接（国内外直连通用）

> 全部走 **jsDelivr（Fastly CDN）**，国内无代理也可直连。若需锁回稳定历史版本秒级回滚，只需把 URL 中的 `@main` 改为对应标签（如 `@v2026.12.05`，见 [CHANGELOG.md](CHANGELOG.md)）。

| 客户端 / 用途 | 唯一链接 |
|---|---|
| **Quantumult X（手机一步完整配置）** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/qx/profile.conf` |
| **塔台（合并多机场 → 导出 OpenClash / ClashMac）** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/tower.yaml` |
| **OpenClash 稳态模块（兼容 Tailscale）** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/mihomo/openclash-stability.conf` |

**为什么精简到这 3 条就够了（第一性原理）**：① `qx/profile.conf` 已内置全部规则、DNS、解析器与体检脚本，全球（含国内无代理）统一用这一条即可（旧 `qx/profile-cn.conf` 保留为同内容兼容别名，不会 404）；② `tower.yaml` 现已内置顶层 `ipv6: false` 与纯 IPv6 探测域名拦截（[rules/ipv6-probes.yaml](rules/ipv6-probes.yaml)），负责在塔台合并多机场；③ `mihomo/openclash-stability.conf` 之所以仍需单独挂载，是因为塔台导出的 Clash 配置仅写死 4 条基础 `fake-ip-filter`，不含 OpenWrt 防自回环的 `nameserver-policy` 与 Tello UDP 兜底规则。随身 MacBook（ClashMac）可直接使用下方的 `mihomo/clashmac-travel.yaml` 搭配「挂载代理提供者…」，避免出国切直连时反向跨墙查询国内 DNS。

<details>
<summary>其他备用链接（ClashMac 旅居版 / Shadowrocket / GitHub Raw 回源）</summary>

| 用途 / 客户端 | jsDelivr CDN | GitHub Raw 回源 |
|---|---|---|
| **ClashMac 全球旅居一步直连（免塔台，挂载代理提供者）** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/mihomo/clashmac-travel.yaml` | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/clashmac-travel.yaml` |
| **ClashMac 旅居自适应 DNS / Sniffer 片段（塔台导出合并用）** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/dns/clashmac-travel.yaml` | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/dns/clashmac-travel.yaml` |
| **塔台导入：iOS 轻稳版（Shadowrocket / 塔台直导 QX）** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/tower-qx.yaml` | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower-qx.yaml` |
| **Shadowrocket 稳态模块** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/shadowrocket/stability.sgmodule` | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/shadowrocket/stability.sgmodule` |
| **OpenClash 规则集自动更新模块（仅非 Tailscale）** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/mihomo/openclash-ruleset.conf` | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/openclash-ruleset.conf` |
| **ClashMac 高级 DNS / Tello UDP** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/dns/mihomo.yaml`<br>`https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/mihomo/tello-udp.yaml` | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/dns/mihomo.yaml`<br>`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/tello-udp.yaml` |
| **QX 兼容别名 / 分拆片段** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/qx/profile-cn.conf`<br>`https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/qx/filter-remote-snippet.conf`<br>`https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/qx/dns-snippet.conf` | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/profile.conf`<br>`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/filter-remote-snippet.conf`<br>`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/dns-snippet.conf` |
| **QX 体检 & 极简解析器备选** | `https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/qx/exit-check.js`<br>`https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/qx/resource-parser.js` | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/exit-check.js`<br>`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/resource-parser.js` |
| **核心 3 条 GitHub Raw 回源** | — | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower.yaml`<br>`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/openclash-stability.conf` |

</details>

详细分步配置见 [各客户端安装与使用手册](docs/setup-guide.md)。

## 18 个策略组与全球旅居用法

全部采用 `select` 手选组（**禁用自动测速切换**，保护银行/券商/AI 账号 IP 稳定性）。**出国（如赴日本）只需将 `🌍 海外默认` 一键切为 `DIRECT`**，当地网络、酒店认证页、中国网站与 Apple CDN 立即直连，锁区业务仍稳稳走各自固定纯净节点。

| 组 | 初始选择 | 用途 |
|---|---|---|
| 🌍 海外默认 | REJECT | 其他境外流量；**出国一键改 `DIRECT` 即直连当地网络** |
| 🍎 Apple CDN | DIRECT | MetaCubeX `apple-cn`（App Store/更新/测速 CDN，国内外均就近直连） |
| 🇭🇰 香港服务 | REJECT | 需固定香港纯净节点的非金融服务（[rules/hk.yaml](rules/hk.yaml)） |
| 🇺🇸 美国服务 | REJECT | 需固定美国纯净节点的非金融服务（[rules/us.yaml](rules/us.yaml)） |
| 🏦 金融 | REJECT | IBKR、渣打、HSBCnet、Citi/Amex/TD 共享入口（独立固定手选） |
| 🏦 银行-内地 | DIRECT | 大陆银行及列明内地分行入口 |
| 🏦 银行-香港 | REJECT | 香港主流传统和数字银行专用域名 |
| 🏦 银行-美国 | REJECT | HSBC 美国、Mercury、华美/Velo、Chase、BOA、Wells Fargo 等 |
| 🏦 银行-新加坡 | REJECT | HSBC、DBS/POSB、OCBC、UOB、Starryblu |
| 📈 券商-香港 | REJECT | 长桥完整已核实域族、Phillip 香港 |
| 📈 券商-美国 | REJECT | 嘉信/thinkorswim、Fidelity、ETrade、Firstrade 等 |
| 📈 券商-新加坡 | REJECT | 列明新加坡专用券商入口 |
| 📈 富途/Moomoo | 香港券商 | 地区网站与共享登录/行情统一出口，可改美国/新加坡 |
| 📈 Webull | 香港券商 | 地区网站与共享服务统一出口，可改地区 |
| 📈 Tiger | 香港券商 | 地区网站与共享服务统一出口，可改地区 |
| 🪙 Crypto | REJECT | Binance、OKX、TradingView 等 |
| 🤖 AI / X | REJECT | 境外 AI 和 X（独立固定手选，出国切直连时不误伤） |
| 🛑 广告过滤 | REJECT | 可临时切为海外默认排查误杀 |

已核查 27 家香港银行及主要美/新银行与券商，75 条机构/共享入口记录均带官方来源，详见 [金融覆盖与边界](docs/financial-coverage.md)。不使用独立 Microsoft 规则集，国内微软域名/IP 依赖通用 `cn`/`cn-ip`/`GEOIP,CN` 直连，Copilot 等进入 `🤖 AI / X`。

## 日常只维护少量源文件

| 需求 | 修改源文件（改后运行 `python scripts/gen_overwrites.py` 自动派生） |
|---|---|
| 强制直连（Tello / Captive Portal） | [rules/direct.yaml](rules/direct.yaml) |
| 强制走海外默认 | [rules/proxy.yaml](rules/proxy.yaml) |
| 固定香港 / 美国纯净出口（非金融） | [rules/hk.yaml](rules/hk.yaml)、[rules/us.yaml](rules/us.yaml) |
| 移动端轻版高频国内后缀 | [rules/cn-light-extra.yaml](rules/cn-light-extra.yaml) |
| Crypto / AI / X 例外 | [rules/crypto.yaml](rules/crypto.yaml)、[rules/ai-x.yaml](rules/ai-x.yaml) |
| 银行、券商及共享金融入口 | [data/financial-services.yaml](data/financial-services.yaml)（先跑 `scripts/gen_financial_rules.py`） |
| 策略组、规则顺序、基础 DNS | [tower.yaml](tower.yaml) |
| 高级分流 DNS 与 Fake-IP 例外 | [dns/mihomo.yaml](dns/mihomo.yaml) |

## 跨 Agent 接手、回滚与异地灾备

- **新 Agent 接手入口**：[AGENTS.md](AGENTS.md) / [CLAUDE.md](CLAUDE.md)（含全部源文件职责表、OpenWrt/QX 实机防坑约束与发版步骤）
- **版本历史与快速回滚**：[CHANGELOG.md](CHANGELOG.md)（客户端把 `@main` 改为稳定标签如 `@v2026.12.25` 即可零秒回退；仓库侧用 `git revert`）
- **自动同步与 CDN 刷新**：只保留 GitHub + jsDelivr；[.github/workflows/validate.yml](.github/workflows/validate.yml) 在每次推送 `main` 后实跑 Mihomo 内核校验并自动刷新 jsDelivr `@main` 缓存，[.github/workflows/sync-qx-rules.yml](.github/workflows/sync-qx-rules.yml) 每周一自动同步上游规则并刷新 CDN（[.github/workflows/mirror-gitlab.yml](.github/workflows/mirror-gitlab.yml) 默认关闭）

## 文档索引

- [各客户端安装与使用手册](docs/setup-guide.md)（Tower / OpenClash / ClashMac / QX / Shadowrocket / Tello）
- [金融覆盖与边界](docs/financial-coverage.md)（75 条金融记录、共享入口与取证目录 `docs/evidence/`）
- [规则架构与演进设计](docs/routing-design.md)
- [Tailscale 与塔台/OpenClash 协同验收](docs/tailscale.md)
- [节点出口体检与优选方法](docs/node-quality.md)
- [IPv6 路线与防泄漏评估](docs/ipv6.md)

## 本地与 CI 统一验证

```sh
python -m pip install -r requirements.txt
python scripts/gen_overwrites.py
./scripts/verify.sh
```

公共域名与 IP 数据统一采用单一上游 [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat)，不叠加多套数据库。

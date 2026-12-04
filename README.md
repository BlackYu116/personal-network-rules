# Personal Network Rules

**只维护业务分流，不绑定机场、VPS、节点名称或国家标签。** 节点凭据只在塔台（Tower）管理，仓库通过单一事实源自动派生各端配置并全部提供可直连的 GitHub Raw URL。

## 全客户端 GitHub Raw 链接总控台

| 用途 / 客户端 | 类型 | 直接可用的 GitHub Raw URL |
|---|---|---|
| **Quantumult X 一键完整配置（推荐）** | 下载即用完整配置（KOP-XIAO 全协议解析 + 3 条自托管规则） | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/profile.conf` |
| **塔台导入：Clash / Mihomo 满血版** | 规则方案（ClashMac / OpenClash） | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower.yaml` |
| **塔台导入：iOS 轻稳版** | 规则方案（Shadowrocket / 塔台直导 QX） | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower-qx.yaml` |
| **OpenClash 稳态调优模块（推荐）** | `.conf` 覆写上传（兼容 Tailscale） | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/openclash-stability.conf` |
| **OpenClash 规则集自动更新模块** | `.conf` 覆写上传（非 Tailscale） | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/openclash-ruleset.conf` |
| **ClashMac 高级 DNS / Tello UDP** | Mihomo YAML 覆写片段 | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/dns/mihomo.yaml`<br>`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/mihomo/tello-udp.yaml` |
| **Quantumult X 分拆片段（仅高级自定义）** | 单独复用 `[filter_remote]` / `[dns]` 时备用 | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/filter-remote-snippet.conf`<br>`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/dns-snippet.conf` |
| **Quantumult X 体检 & 极简解析器备选** | 体检脚本已内置 `profile.conf`；极简解析器仅供纯自用备用 | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/exit-check.js`<br>`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/resource-parser.js` |
| **Shadowrocket 稳态模块** | `.sgmodule` URL 直接安装 | `https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/shadowrocket/stability.sgmodule` |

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

## 文档索引

- [各客户端安装与使用手册](docs/setup-guide.md)（Tower / OpenClash / ClashMac / QX / Shadowrocket / Tello）
- [金融覆盖与边界](docs/financial-coverage.md)（75 条金融记录、共享入口与取证目录 `docs/evidence/`）
- [规则架构与演进设计](docs/routing-design.md)
- [Tailscale 与塔台/OpenClash 协同验收](docs/tailscale.md)
- [节点出口体检与优选方法](docs/node-quality.md)
- [IPv6 路线与防泄漏评估](docs/ipv6.md)

## 本地验证

```sh
python -m pip install -r requirements.txt
python scripts/gen_financial_rules.py --check
python scripts/gen_overwrites.py
python scripts/validate.py
node scripts/build_qx_parser.js --check
node scripts/test_qx_parser.js
node scripts/test_exit_check.js
```

公共域名与 IP 数据统一采用单一上游 [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat)，不叠加多套数据库。

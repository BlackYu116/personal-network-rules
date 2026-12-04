# Personal Network Rules

**只维护业务分流，不绑定VPS、机场、节点名称或国家标签。** 节点来源由塔台管理；GitHub保存个人例外、上游规则引用和策略关系，不保存节点凭据。

## 导入（一源双模板，按客户端选用）

在塔台「规则 → 导入」按目标客户端导入对应 Raw URL（塔台仍只维护同一份机场订阅和节点池）：

- **Clash / Mihomo 满血版（ClashMac / OpenClash）**：
  ```text
  https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower.yaml
  ```
- **iOS 轻稳版（Quantumult X / Shadowrocket，防 50MB OOM 与提前解析 DNS）**：
  ```text
  https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/tower-qx.yaml
  ```

两套模板共用完全相同的 **18 个 `select` 策略组** 与业务优先级；唯一差异在于移动端轻稳版将 11 万条 `cn.yaml` 与 `geoip/cn.yaml` 替换为同源 MetaCubeX `geolocation-cn`（~5,574 条）+ [rules/cn-light-extra.yaml](rules/cn-light-extra.yaml) + 原生 `GEOIP,CN,DIRECT`，并将 `private-ip` 移至所有域名规则之后。详细差异与各端特性发挥见 [多端差异与全球旅居指南](docs/client-differences.md)。

| 组 | 初始选择 | 用途 |
|---|---|---|
| 🌍 海外默认 | REJECT | 其他境外流量；**出国（如日本）时一键改切 `DIRECT` 即可直连当地网络** |
| 🍎 Apple CDN | DIRECT | MetaCubeX `apple-cn`（App Store/更新/测速 CDN，国内外均就近直连） |
| 🇭🇰 香港服务 | REJECT | 需固定香港纯净节点的非金融服务（[rules/hk.yaml](rules/hk.yaml)） |
| 🇺🇸 美国服务 | REJECT | 需固定美国纯净节点的非金融服务（[rules/us.yaml](rules/us.yaml)） |
| 🏦 金融 | REJECT | IBKR、渣打、HSBCnet、部分Citi/Amex/TD等共享入口（独立固定手选，不随海外默认联动） |
| 🏦 银行-内地 | DIRECT | 大陆银行及列明内地分行入口 |
| 🏦 银行-香港 | REJECT | 香港主流传统和数字银行的专用域名 |
| 🏦 银行-美国 | REJECT | HSBC美国、Mercury、华美/Velo、Chase、BOA、Wells Fargo等 |
| 🏦 银行-新加坡 | REJECT | HSBC、DBS/POSB、OCBC、UOB、Starryblu |
| 📈 券商-香港 | REJECT | 长桥完整已核实域族、Phillip香港 |
| 📈 券商-美国 | REJECT | 嘉信/thinkorswim、Fidelity、ETrade、Firstrade等 |
| 📈 券商-新加坡 | REJECT | 列明新加坡专用券商入口 |
| 📈 富途/Moomoo | 香港券商 | 地区网站与共享登录/行情统一出口，可改美国/新加坡 |
| 📈 Webull | 香港券商 | 地区网站与共享服务统一出口，可改地区 |
| 📈 Tiger | 香港券商 | 地区网站与共享服务统一出口，可改地区 |
| 🪙 Crypto | REJECT | Binance、OKX、TradingView等，维持原有规则 |
| 🤖 AI / X | REJECT | 境外AI和X（独立固定手选，出国切直连时不误伤） |
| 🛑 广告过滤 | REJECT | 可临时放行排查误杀 |

全部是 `select`，不按节点名猜国家、不自动测速换出口。首次使用哪个境外/AI/金融组，就为其手选一个稳定纯净节点；不使用的保持 `REJECT`。

已核查27家香港银行，并补齐主要美国银行与地区券商；75条机构/共享入口记录带官方来源，生成金融域名列表。[完整覆盖与边界](docs/financial-coverage.md)。

Apple CDN 使用 `geosite:apple-cn` 默认走 `DIRECT`，不强制 `gateway.icloud.com` 或 `apple.news` 的特殊路由。不使用独立的 Microsoft 规则集：国内微软域名/IP 依赖通用 `cn`/`cn-ip`/`GEOIP,CN` 直连，其余走 `🌍 海外默认`，Copilot 等 AI 服务优先进入 `🤖 AI / X`。

## 日常只维护少量例外

| 需求 | 修改文件 |
|---|---|
| 强制直连（含 Tello / Wi-Fi Calling） | [rules/direct.yaml](rules/direct.yaml) |
| 强制走海外默认 | [rules/proxy.yaml](rules/proxy.yaml) |
| 固定香港纯净出口（非金融） | [rules/hk.yaml](rules/hk.yaml) |
| 固定美国纯净出口（非金融） | [rules/us.yaml](rules/us.yaml) |
| 移动端轻版补充高频国内后缀 | [rules/cn-light-extra.yaml](rules/cn-light-extra.yaml) |
| 银行、券商及共享金融入口（维护源） | [data/financial-services.yaml](data/financial-services.yaml)，运行 `scripts/gen_financial_rules.py` |
| 金融派生列表（不要手改） | `rules/bank-*.yaml`、`rules/broker-*.yaml`、`rules/finance*.yaml` |
| Crypto/TradingView补充 | [rules/crypto.yaml](rules/crypto.yaml) |
| AI/X补充 | [rules/ai-x.yaml](rules/ai-x.yaml) |
| 策略关系、顺序、基础DNS | [tower.yaml](tower.yaml)（运行 `scripts/gen_overwrites.py` 派生 `tower-qx.yaml` 等文件） |

修改 `rules/*.yaml` 后，运行 `python scripts/gen_overwrites.py` 同步更新预编译原生 QX `.list`（`qx/rules/*.list`）及各端覆写模块。文件中不写节点名称、订阅URL、证书或密码。

## 规则逻辑与全局旅居

优先级为：内网 →（满血版 `private-ip`）→ 明确直连（Tello 等）→ 明确的子域/共享入口例外 → 地区银行 → 地区券商/品牌共享 → 香港/美国服务 → 个人业务例外 → 明确海外例外 → Apple CDN → 金融/Crypto/AI/X上游分类 → 可切换广告过滤 → 国内域名 →（轻稳版 `private-ip` + `GEOIP,CN` / 满血版 `cn-ip`）→ 海外默认。

在国内日常使用时，`🌍 海外默认` 手选港/日/新高速稳定出口；飞到日本等海外地区时，**只需把 `🌍 海外默认` 一键切为 `DIRECT`**，当地网络与中国网站即刻全部直连，而银行、券商、AI/X、港美服务依然死锁各自纯净节点。完整设计见 [规则设计](docs/routing-design.md)。

## 客户端配套模块

| 设备 | 采用方案 | 生效方式 |
|---|---|---|
| OpenClash 稳态底盘（推荐） | [mihomo/openclash-stability-overwrite.ini](mihomo/openclash-stability-overwrite.ini) | 补回 `nameserver-policy`、完整 `fake-ip-filter`、`sniffer`、`tcp-concurrent` 与 Tello UDP 500/4500；**100% 兼容 Tailscale** |
| OpenClash 规则集远程更新 | [mihomo/openclash-ruleset-overwrite.ini](mihomo/openclash-ruleset-overwrite.ini) | 33 个规则集远程每天更新（含 Tailscale 导出的配置不要启用此模块）；详见 [OpenClash自动更新](docs/openclash.md) |
| Quantumult X | [qx/filter-remote-snippet.conf](qx/filter-remote-snippet.conf) + [qx/dns-snippet.conf](qx/dns-snippet.conf) | 预编译 `qx/rules/*.list` (`opt-parser=false`) + 原生 `geoip, cn` + `[dns]` 片段；详见 [QX远程规则](docs/qx-remote-rules.md) |
| ClashMac / Mihomo | [dns/mihomo.yaml](dns/mihomo.yaml) + [mihomo/tello-udp.yaml](mihomo/tello-udp.yaml) | 可选合并高级 DNS 与 Tello UDP 兜底 |

[多端差异与全球旅居指南](docs/client-differences.md) · [塔台导入与迁移](docs/tower.md) · [DNS边界](docs/dns.md) · [OpenClash自动更新](docs/openclash.md) · [IPv6路线](docs/ipv6.md) · [透明代理调优](docs/transparent-proxy.md) · [Tailscale与新版导出验收](docs/tailscale.md) · [Tello](docs/tello.md) · [QX远程规则与文件体积](docs/qx-remote-rules.md)

## Quantumult X 工具

- [资源解析器与Invalid response排查](docs/qx-resources.md)
- [节点出口体检与优选方法](docs/node-quality.md)
- [机场候选与现有订阅的分工](docs/provider-options.md)

解析器地址：`https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/qx/resource-parser.js`。

## 验证与来源

GitHub Actions 检查双模板（`tower.yaml` + `tower-qx.yaml`）在华/旅日双场景路由、策略环路、派生文件同步、QX 原生 `.list`、资源解析器及体检脚本。测试不需要私人订阅。

```sh
python -m pip install -r requirements.txt
python scripts/gen_financial_rules.py --check
python scripts/gen_overwrites.py
python scripts/validate.py
node scripts/build_qx_parser.js --check
node scripts/test_qx_parser.js
node scripts/test_exit_check.js
```

公共域名/IP数据统一使用单一上游 [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat)，避免叠加多套数据库引入策略冲突。

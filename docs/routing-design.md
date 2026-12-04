# 通用个人规则：业务分类与出口选择分离

## 三层分别维护

1. **节点层**：机场、自有VPS、节点名称、凭据。只在塔台/客户端保存。
2. **业务层**：地区银行、金融、Crypto、AI/X、国内外以及个人例外。由本仓库维护。
3. **网络层**：DNS、TUN、路由器接管、UDP、证书。由设备和内核决定，不能用一份域名表代替。

节点品牌和国家不再出现在策略依赖中；没有节点必须叫某个名字的要求，也不要求存在“日本节点”或某家机场。当前用户偏好Crypto走日本，是首次手选出口的偏好，不是域名规则能验证的事实。节点出口检查参考[node-quality.md](node-quality.md)。

## 首次选择与稳定性

海外默认、金融、AI/X、Crypto、港美非金融服务及香港/美国/新加坡银行与券商初始均设为 REJECT，用户必须分别手选固定纯净节点；内地银行与 Apple CDN 默认 DIRECT。这样在出国将海外默认一键切为 DIRECT 时，金融、AI/X 与地区组不会跟着退化成当地直连。广告组默认 REJECT，可暂时转海外默认排错。

这是有意的初始行为，不是为地区组放一个占位符。当前Tower会先保留显式候选、再追加动态节点；这样即使没有可用节点，组也不会因变空而被生成器回退成DIRECT。新增节点通过 `include-all` 纳入候选，现有选择仍由客户端保存情况决定。[Tower解析器](https://github.com/pengchujin/tower/blob/main/Tower/Services/RuleSchemeParser.swift#L398)

模板刻意**不提供任何自动切换组**（url-test、fallback、load-balance一律不进模板）：银行、券商、交易所和AI服务对出口IP变化敏感，自动测速换线会抬高风控等级。所有出口由用户手选并长期保持，换出口是一个显式的手动决定；节点体检与测速工具见[node-quality.md](node-quality.md)，测速结果用于手选决策，不用于自动轮换。

没有自动按延迟切换账户出口。删掉原来选中的节点、换机场或重新导出后，应检查实际选中项。节点失效不代表规则失效，域名表也不能保证服务接受某个IP。

## 顺序为什么这样排

| 层级 | 意图 |
|---|---|
| 内网域名/私有IP | 路由器、NAS等保持直连；IP匹配不额外触发解析 |
| 明确直连、地区银行及HSBC China | 大陆银行/Tello等需求在宽泛企业分类之前得到保护 |
| 个人业务例外 → 明确海外例外 | 已知业务子域先匹配；其余域名再由整站海外例外保护 |
| 业务上游集合 | 金融、Crypto、AI/X保留独立出口，且优先于通用广告库 |
| 广告处理 | 默认拦截，可临时放行；不是不可关闭的硬编码拒绝 |
| 国内域名/CN IP | 国内直连的基础覆盖 |
| 最终海外默认 | 未匹配流量交给用户选择的总出口 |

不保证任何公共列表“永不误判”。本方案让个人修正位于通用列表之前，并用测试保护已知场景。

广告放在业务分类之后是明确取舍：降低金融/交易/AI功能被通用广告库误伤的概率，也会放行归入这些业务的一些统计或追踪端点。若你以后希望更严格隐私，再通过明确的独立拦截例外处理，不把所有相关CDN一刀切拒绝。

## 从ACL4SSR借鉴什么

[ACL4SSR在线模板](https://github.com/ACL4SSR/ACL4SSR/blob/master/Clash/config/ACL4SSR_Online.ini)采用局域网、纠错/广告、服务分类、国内、最终兜底的分层，并把业务组指向统一选择组，广告也能切换。适合借鉴这些维护方式。

不直接照搬其默认自动测速出口、Microsoft全站直连、所有国家/服务组，也不把其中国域名表再叠加到现有中国域名表上。其 `.ini` 是订阅转换工具的配置示例，并非任意客户端可直接导入的通用文件。

此外“广告误杀放行”不等于“强制直连”。ACL4SSR的UnBan列表是纠错用途，其中的海外服务不应未经判断全部加入我们DIRECT名单。[UnBan实际内容](https://github.com/ACL4SSR/ACL4SSR/blob/master/Clash/UnBan.list)

继续使用MetaCubeX单一上游域名体系，不是认定它永远最优，而是降低多套库重叠、冲突和定位错误的成本。[数据来源](https://github.com/MetaCubeX/meta-rules-dat)

## 这次移除了什么绑定

- 自有VPS专线组、地区节点组、全部节点中转组：业务组直接看到启用节点。
- News专用组及共享iCloud端点的特殊代理规则：用户已放弃这项尝试；历史资源保留但新方案不引用。
- Microsoft整个企业域名直连：不引入独立的 `microsoft` 或 `microsoft@cn` 规则集；国内微软域名/IP 依赖通用 `cn`/`cn-ip`/`GEOIP,CN` 直连，其余走海外默认，AI 专用域名仍优先进入 `🤖 AI / X`。
- `t-mobile.com`整站强制直连：收窄为Wi-Fi Calling相关的 `wifi.t-mobile.com` 与指定ePDG域名；Tello网站直连保持原偏好。

新增 `rules/proxy.yaml`，为“这个域名明确应该走代理”提供独立位置。它只绑定海外默认，不绑定具体节点。

## 格式兼容与非目标

通用性指**不依赖节点来源**，不代表各内核功能完全一致。Mihomo的逻辑UDP规则仍独立存放；QX不尝试转换它们。Tower对DNS的可映射字段有限；高级DNS留在内核专用片段。QX远程与本地规则的优先级还需按[安装手册](setup-guide.md)处理。

本次只更新公开规则和说明，不修改你的运行配置、不登录银行或交易账户、不更改服务器，不启用News重写/MITM。

## 银行按地区分组

四个银行组优先于共享HSBC和通用中国分类；内地默认DIRECT，香港/美国/新加坡默认REJECT待手选。金融组保留原名，承担券商和共享域名兜底。已核实域名、官方来源及边界见[financial-coverage.md](financial-coverage.md)。

Copilot的明确业务子域现在先于GitHub全站例外；登录路径共用github.com或api.github.com时仍不能按URL路径区分，不把整个GitHub改归AI。端点依据：[GitHub官方允许列表](https://docs.github.com/en/copilot/reference/copilot-allowlist-reference)。

## 2026-10-17 扩展：银行与券商分开

以[金融服务目录](../data/financial-services.yaml)为维护源，覆盖香港主流银行、美国银行与地区券商，生成13份金融列表。总计15个select组，30个规则集。长桥归香港券商、嘉信/thinkorswim归美国券商；富途/Moomoo、Webull、Tiger的地区网站和共享接口各用同一品牌组，默认跟随香港券商，避免同一App多出口。

更具体的地区子域必须先于父域：建行亚洲先于ccb.com；招商永隆内地分行又先于香港cmbwinglungbank.com；共享Velocity入口先于OCBC新加坡父域。来源和完整迁移说明见[financial-coverage.md](financial-coverage.md)。

## 2026-12-04 升级：18组全球通用与一源双模板

- **Apple CDN 精细直连**：引入 `geosite:apple-cn` 至默认 `DIRECT` 的 `🍎 Apple CDN`，解决 Apple 下载/测速走代理问题，同时不碰 `apple.news` 与 `gateway.icloud.com`。
- **全球旅居一键切换**：`🤖 AI / X` 与 `🏦 金融` 改为默认 `REJECT` 独立固定手选，不再默认跟随 `🌍 海外默认`；新增 `🇭🇰 香港服务`（`rules/hk.yaml`）与 `🇺🇸 美国服务`（`rules/us.yaml`）。出国（如赴日）时仅需将 `🌍 海外默认` 改为 `DIRECT`，当地网络与中国站点直连，锁区业务纹丝不动。
- **一源双模板与客户端特性发挥**：`scripts/gen_overwrites.py` 从 `tower.yaml` 派生移动端轻稳版 `tower-qx.yaml`（严格 Non-IP 置顶、`geolocation-cn` + `cn-light-extra` + `GEOIP,CN,DIRECT`），预编译原生 `qx/rules/*.list`（`opt-parser=false`），并生成 Tailscale 兼容的 OpenClash 稳态模块 [openclash-stability.conf](../mihomo/openclash-stability.conf)、[shadowrocket/stability.sgmodule](../shadowrocket/stability.sgmodule) 与 [qx/dns-snippet.conf](../qx/dns-snippet.conf)。详情见 [setup-guide.md](setup-guide.md)。

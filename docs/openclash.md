> **含内置 Tailscale 节点的导出**请使用 Tailscale 兼容的稳态覆写模块 [mihomo/openclash-stability-overwrite.ini](../mihomo/openclash-stability-overwrite.ini)（仅含高级 DNS、Sniffer、并发与 Tello UDP 兜底，不前置 `private`/`private-ip`）。**不要**在含 Tailscale 的配置上启用下方的 `openclash-ruleset-overwrite.ini`：它会前置通用内网直连规则，抢在 Tailscale 专用规则之前。当前 18 组方案也必须先从塔台完整重导，模块不会创建策略组。

# OpenClash 规则自动更新与稳态模块

静态快照维护方式不变：节点和结构仍由塔台导入 `tower.yaml` 导出上传。

1. **稳态调优与 DNS 模块（推荐全员启用，兼容 Tailscale）**：[mihomo/openclash-stability-overwrite.ini](../mihomo/openclash-stability-overwrite.ini) —— 每次塔台重导上传后无需手工重新填 DNS / Fake-IP 例外 / Sniffer / Tello UDP 规则。
2. **规则集远程自动更新模块（仅非 Tailscale 配置）**：[mihomo/openclash-ruleset-overwrite.ini](../mihomo/openclash-ruleset-overwrite.ini) —— 把塔台展开成静态行的 33 个规则集恢复为远程引用，让改 `rules/*.yaml` 或上游数据更新后路由器自己跟上。

## 应用步骤（用户在 OpenClash 中操作）

1. OpenClash「运行状态」页顶部 →「覆写模块」→ 左栏底部「+ 添加新模块」。
2. 粘贴 ini 文件全部内容保存；「匹配配置文件」填 `all`。
3. 打开模块的启用开关，然后重启 OpenClash 插件。仅保存不生效，覆写只在插件启动时解析执行；重启可能短暂断网，选方便的时间做。

重启后在「规则集」页应看到 33 个远程规则集开始下载；全部成功后，「规则」页开头是 33 条 RULE-SET，塔台导出的静态行排在后面（同内容冗余，命中前 33 条即返回，行为一致）。

## 降级与回退（已实测）

- 规则集下载失败时内核照常启动：失败的集合不命中，流量落到后面的静态规则，按间隔自动重试。首次下载成功后本地留有缓存，之后断网重启也用缓存。
- 规则集走 `proxy: 🌍 海外默认` 下载；海外默认未选节点时下载会失败，选中后自动恢复。
- 回退：关闭模块开关并重启插件，即回到纯静态导出，无需改其他设置。

## 与既有维护的边界

- 塔台重导出仍用于：换节点、增减机场、改策略组结构、改基础 DNS、改规则顺序。重导出后覆写模块继续生效，无需重做。
- DNS 覆写（Tello 例外、分域名 DNS）在 `dns/mihomo.yaml` 和 OpenClash DNS 覆写设置里，与本模块互不影响。
- 33 条前置规则把 `cn`、`apple-cn`、`category-ads-all` 等也远程化；若上游某列表误收录域名，个人例外仍在前置规则更前面，修正方式不变。
- 路由器需要约几十 MB 空间放规则集缓存（cn 列表最大，约 7MB YAML）；规则集匹配用域名前缀树，内存与延迟不劣于十几万条静态行。

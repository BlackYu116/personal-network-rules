#!/usr/bin/env python3
"""Regenerate derived rule files from tower.yaml and single-source inputs.

Outputs:
  tower-qx.yaml                         Lightweight Tower template for QX / Shadowrocket
  mihomo/openclash-ruleset.conf         OpenClash overwrite module (auto-updating rule-providers)
  mihomo/openclash-stability.conf       OpenClash stability/DNS/Tello module (Tailscale-safe)
  dns/clashmac-travel.yaml              ClashMac macOS travel-adaptive DNS/sniffer merge fragment
  mihomo/clashmac-travel.yaml           ClashMac 1-link travel-adaptive profile (mount providers)
  shadowrocket/stability.sgmodule       Shadowrocket / Surge native stability & Tello module
  qx/rules/*.list                       Pre-compiled native QX rule lists from rules/*.yaml
  qx/filter-remote-snippet.conf         Quantumult X lightweight [filter_remote] + [filter_local]
  qx/dns-snippet.conf                   Quantumult X [general] exclusions + zero-touch travel [dns]
  qx/profile.conf                       Quantumult X 1-link ready-to-download complete profile
  qx/profile-cn.conf                    Quantumult X 1-link profile using fastly.jsdelivr.net CN CDN mirror

Run after editing tower.yaml, rules/*.yaml, dns/mihomo.yaml, or mihomo/tello-udp.yaml;
use --check to verify all deterministic outputs (and local QX rules) remain synchronized.
"""
import argparse
import copy
from pathlib import Path
import time
import urllib.request
import yaml

ROOT = Path(__file__).resolve().parents[1]
REPO_RAW = 'https://raw.githubusercontent.com/BlackYu116/personal-network-rules/main/'
JSDELIVR_RAW = 'https://fastly.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/'
METACUBEX_RAW = 'https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/'
METACUBEX_JSDELIVR = 'https://fastly.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@meta/'
CN_LIGHT_URL = f'{METACUBEX_RAW}geo/geosite/geolocation-cn.yaml'
KOP_XIAO_PARSER_URL = 'https://fastly.jsdelivr.net/gh/KOP-XIAO/QuantumultX@master/Scripts/resource-parser.js'
PROVIDER_KEYS = ['type', 'behavior', 'format', 'url', 'path', 'interval', 'proxy']

SNIFFER_SKIP_DOMAINS = [
    'Mijia Cloud',
    '+.push.apple.com',
    '+.io.mi.com',
    '+.mijia.tech',
    '+.xiaomi.net',
    '+.ijai.com',
]

CAPTIVE_PORTAL_HOSTS = (
    'captive.apple.com',
    'connectivitycheck.gstatic.com',
    'connectivitycheck.android.com',
    'www.msftconnecttest.com',
    'www.msftncsi.com',
    'detectportal.firefox.com',
)

QX_CARRIER_DNS_EXCLUSIONS = [
    '*.cmpassport.com',
    '*.jegotrip.com.cn',
    '*.icitymobile.mobi',
    'id6.me',
]

# Standard private/LAN IP CIDRs kept at the bottom of QX [filter_remote] (after all domain rules)
# so IP rules never force premature local DNS resolution before domain matching.
# Quantumult X native ip-cidr / ip6-cidr use 3 fields (no ', no-resolve') and lowercase 'direct'.
QX_LOCAL_PRIVATE_CIDRS = [
    'ip-cidr, 10.0.0.0/8, direct',
    'ip-cidr, 100.64.0.0/10, direct',
    'ip-cidr, 127.0.0.0/8, direct',
    'ip-cidr, 169.254.0.0/16, direct',
    'ip-cidr, 172.16.0.0/12, direct',
    'ip-cidr, 192.168.0.0/16, direct',
    'ip-cidr, 224.0.0.0/4, direct',
    'ip6-cidr, ::1/128, direct',
    'ip6-cidr, fc00::/7, direct',
    'ip6-cidr, fe80::/10, direct',
    'ip6-cidr, ff00::/8, direct',
]


def dump_provider(name, body, indent):
    lines = [f'{indent}{name}:']
    for key in PROVIDER_KEYS:
        if key in body:
            value = f'"{body[key]}"' if ':' in str(body[key]) else str(body[key])
            lines.append(f'{indent}  {key}: {value}')
    return lines


def format_tower_yaml(header, data):
    """Serialize a Tower-compatible YAML keeping 4-space indented dns lists."""
    dns_cfg = data['dns']
    core = {k: v for k, v in data.items() if k != 'dns'}
    body = yaml.safe_dump(core, allow_unicode=True, sort_keys=False, width=4096)
    dns_lines = ['dns:', '  default-nameserver:']
    dns_lines.extend(f'    - {x}' for x in dns_cfg['default-nameserver'])
    dns_lines.append('  nameserver:')
    dns_lines.extend(f'    - {x}' for x in dns_cfg['nameserver'])
    return header + body + '\n'.join(dns_lines) + '\n'


def build_tower_qx(c, write=True):
    """Derive lightweight mobile Tower template (QX / Shadowrocket) from tower.yaml."""
    providers = {
        k: dict(v)
        for k, v in c['rule-providers'].items()
        if k not in ('private-ip', 'cn', 'cn-ip')
    }
    ordered_providers = {}
    for k, v in c['rule-providers'].items():
        if k in ('private-ip', 'cn-ip'):
            continue
        if k == 'cn':
            ordered_providers['cn-light'] = {
                'type': 'http',
                'behavior': 'domain',
                'format': 'yaml',
                'url': CN_LIGHT_URL,
                'path': './rule-cache/cn-light.yaml',
                'interval': 86400,
                'proxy': '🌍 海外默认',
            }
            ordered_providers['cn-light-extra'] = {
                'type': 'http',
                'behavior': 'domain',
                'format': 'yaml',
                'url': f'{REPO_RAW}rules/cn-light-extra.yaml',
                'path': './rule-cache/cn-light-extra.yaml',
                'interval': 86400,
                'proxy': '🌍 海外默认',
            }
        else:
            ordered_providers[k] = providers[k]
    ordered_providers['private-ip'] = dict(c['rule-providers']['private-ip'])

    rules = []
    for r in c['rules']:
        if r.startswith('RULE-SET,private-ip,'):
            continue
        if r.startswith('RULE-SET,cn,'):
            rules.append('RULE-SET,cn-light,DIRECT')
            rules.append('RULE-SET,cn-light-extra,DIRECT')
            rules.append('RULE-SET,private-ip,DIRECT,no-resolve')
            rules.append('GEOIP,CN,DIRECT')
            continue
        if r.startswith('RULE-SET,cn-ip,'):
            continue
        rules.append(r)

    qx_cfg = {
        'ipv6': c['ipv6'],
        'rules': rules,
        'proxy-groups': c['proxy-groups'],
        'rule-providers': ordered_providers,
        'profile': c['profile'],
        'dns': c['dns'],
    }
    header = (
        '# 移动端轻量版塔台方案（供 Quantumult X / Shadowrocket 导入）；由 scripts/gen_overwrites.py 从 tower.yaml 派生。\n'
        '# 与 tower.yaml 共用完全相同的 18 个策略组与业务规则，仅做 3 项 iOS 稳定/防 OOM 优化：\n'
        '#   1. 严格 Non-IP 置顶、IP/GEOIP 置底（private-ip 移至域名规则之后，避免提前触发本地 DNS 解析）。\n'
        '#   2. 以 MetaCubeX geolocation-cn (~5,574 条) + cn-light-extra + 原生 GEOIP,CN,DIRECT 替代 11 万条 cn.yaml，将常驻内存压回 15-20MB。\n'
        '#   3. 搭配 qx/profile.conf（一步直连完整配置）或 shadowrocket/stability.sgmodule 可获得最佳稳定性。\n'
    )
    rendered = format_tower_yaml(header, qx_cfg)
    if write:
        (ROOT / 'tower-qx.yaml').write_text(rendered)
    return qx_cfg, rendered


def effective_fake_ip_filter(dns_override, ipv6_probes):
    """Merge dns/mihomo.yaml fake-ip-filter with rules/ipv6-probes.yaml (single source)."""
    merged = []
    for item in list(dns_override['dns']['fake-ip-filter']) + list(ipv6_probes):
        if item not in merged:
            merged.append(item)
    return merged


def quote_nameserver_policy_keys(dumped):
    """Quote YAML keys directly under nameserver-policy for readability and parser parity."""
    fixed_lines = []
    in_policy = False
    for line in dumped.splitlines():
        if line == '  nameserver-policy:':
            in_policy = True
            fixed_lines.append(line)
            continue
        if in_policy:
            if line.startswith('  ') and not line.startswith('    '):
                in_policy = False
            elif line.startswith('    ') and not line.startswith('    -') and line.endswith(':'):
                key = line[4:-1]
                if not (key.startswith("'") or key.startswith('"')):
                    line = f'    "{key}":'
        fixed_lines.append(line)
    return '\n'.join(fixed_lines)


def build_sniffer_config():
    return {
        'enable': True,
        'force-dns-mapping': True,
        'parse-pure-ip': True,
        'override-destination': False,
        'sniff': {
            'HTTP': {'ports': [80, '8080-8880'], 'override-destination': True},
            'TLS': {'ports': [443, 8443]},
            'QUIC': {'ports': [443, 8443]},
        },
        'skip-domain': list(SNIFFER_SKIP_DOMAINS),
    }


def render_openclash_ruleset_overwrite(c):
    rules = [r for r in c['rules'] if not r.startswith('MATCH,')]
    header = """\
# OpenClash 覆写模块（.conf 可直接上传）：把 tower.yaml 的全部规则集恢复为远程引用，规则每天自动更新。
# 内容由 scripts/gen_overwrites.py 从 tower.yaml 生成，不要手改。
#
# 应用步骤：OpenClash「运行状态」→「覆写模块」→ 上传本文件（匹配配置文件填 all）→ 启用 → 重启插件。
# Tailscale 配置不要启用本模块（+rules 会把通用私网直连放到 Tailscale 前面），请改用 mihomo/openclash-stability.conf。
# 本模块不创建策略组：塔台新增组后，必须先完整重导配置再启用。
"""
    ini = [header, '[YAML]', 'rule-providers:']
    for name, body in c['rule-providers'].items():
        ini += dump_provider(name, body, '  ')
    ini.append('+rules:')
    for r in rules:
        ini.append(f'  - "{r}"')
    return '\n'.join(ini) + '\n'


def render_openclash_stability_overwrite(dns_override, tello_udp, ipv6_probes):
    """Generate Tailscale-safe OpenClash stability overwrite (.conf) from dns/mihomo.yaml and mihomo/tello-udp.yaml."""
    dns_cfg = copy.deepcopy(dns_override['dns'])
    dns_cfg['fake-ip-filter'] = effective_fake_ip_filter(dns_override, ipv6_probes)
    stability_yaml = {
        'ipv6': False,
        'tcp-concurrent': True,
        'unified-delay': True,
        'find-process-mode': 'off',
        'sniffer': build_sniffer_config(),
        'dns': dns_cfg,
        '+rules': list(tello_udp['prepend-rules']),
    }
    header = """\
# OpenClash 稳态调优覆写模块（.conf 可直接上传，100% 兼容 Tailscale 前置规则！）：
# 由 scripts/gen_overwrites.py 从 dns/mihomo.yaml 与 mihomo/tello-udp.yaml 生成，不要手改。
#
# 本模块解决什么问题：
#   1. 补回塔台无法透传的 Mihomo 高级 DNS（respect-rules / 国内外分流 DoH / 显式国内及 Apple CDN 兜底，不依赖 GeoSite.dat 或 rule-set:）。
#   2. 使用标准 fake-ip-filter 完整合并默认 LAN/系统例外 + Tello ePDG / Apple Push / captive.apple.com / NTP / STUN / 米家 IoT / 纯 IPv6 探针。
#   3. 开启 tcp-concurrent、unified-delay 与 sniffer 流量嗅探，关闭 find-process-mode 降低软路由负载。
#   4. 仅前置 Tello UDP 500/4500 两条兜底直连规则，绝不含 private/private-ip，因此兼容 Tailscale。
#
# 配套在 OpenClash 界面建议手动确认的 3 个开关（改前可回退）：
#   - 「覆写设置」→「TUN 堆栈类型」：若使用 gVisor 偶发断流，可 A/B 切换为 mixed 并观察 48 小时。
#   - 「模式设置」→「防火墙流量卸载」：保持「无」（避免与 TUN/Fake-IP 策略路由冲突）。
#   - 「插件设置」→「禁用 QUIC」：保持开启（海外 UDP 443 易被 QoS，回落 TCP 更稳）。
#   - 若本模块已包含 Tello/Wi-Fi Calling 例外，自带的 Tello/Wi-Fi Calling 覆写模块可保持关闭避免重复。
#
# 应用步骤：OpenClash「运行状态」→「覆写模块」→「上传模块」本 .conf 文件（匹配配置文件填 all）→ 启用 → 重启插件。
"""
    dumped = yaml.safe_dump(stability_yaml, allow_unicode=True, sort_keys=False, width=4096)
    return f"{header}\n[YAML]\n" + quote_nameserver_policy_keys(dumped) + '\n'


def build_clashmac_travel_dns(dns_override, ipv6_probes):
    """Build macOS ClashMac travel-adaptive DNS config using physical-interface system DNS."""
    dns_cfg = copy.deepcopy(dns_override['dns'])
    dns_cfg['default-nameserver'] = ['system', '223.5.5.5', '1.1.1.1']
    dns_cfg['proxy-server-nameserver'] = ['system', '223.5.5.5', '119.29.29.29']
    dns_cfg['nameserver'] = [
        'https://1.1.1.1/dns-query#🌍 海外默认',
        'https://8.8.8.8/dns-query#🌍 海外默认',
    ]
    dns_cfg['fallback'] = []
    dns_cfg['direct-nameserver-follow-policy'] = True
    dns_cfg['direct-nameserver'] = ['system']
    travel_policy = {}
    for key in dns_override['dns']['nameserver-policy']:
        if key in CAPTIVE_PORTAL_HOSTS:
            travel_policy[key] = ['system']
        else:
            travel_policy[key] = ['system', '223.5.5.5', '119.29.29.29']
    dns_cfg['nameserver-policy'] = travel_policy
    dns_cfg['fake-ip-filter'] = effective_fake_ip_filter(dns_override, ipv6_probes)
    return dns_cfg


def render_clashmac_travel_dns_fragment(dns_override, ipv6_probes):
    """Render macOS ClashMac travel-adaptive DNS & sniffer merge fragment."""
    fragment = {
        'ipv6': False,
        'tcp-concurrent': True,
        'unified-delay': True,
        'sniffer': build_sniffer_config(),
        'dns': build_clashmac_travel_dns(dns_override, ipv6_probes),
    }
    header = """\
# ClashMac（macOS）全球旅居自适应 DNS / Sniffer 合并片段：
# 由 scripts/gen_overwrites.py 从 dns/mihomo.yaml 与 rules/ipv6-probes.yaml 生成，不要手改。
#
# 与软路由 mihomo/openclash-stability.conf 的关键差异：
#   - macOS 不存在 OpenWrt dnsmasq 127.0.0.1 自回环，direct-nameserver 使用 system 读取物理网卡 DHCP DNS；
#   - 出国将 🌍 海外默认 切为 DIRECT 后，当地与海外直连域名直接走当地酒店/运营商 DNS，不会跨墙反向发往 223.5.5.5 触发 UDP 53 抢答污染；
#   - 6 个 Captive Portal 探针强制走 system，未认证酒店/机场 Wi-Fi 秒弹登录页；
#   - 在家连已启用 OpenClash Fake-IP 的旁路由时，请勿同时打开 ClashMac TUN（避免 system DNS 读到上层 198.18.x.x Fake-IP）。
"""
    dumped = yaml.safe_dump(fragment, allow_unicode=True, sort_keys=False, width=4096)
    return header + '\n' + quote_nameserver_policy_keys(dumped) + '\n'


def render_clashmac_travel_profile(c, dns_override, tello_udp, ipv6_probes):
    """Render 1-link ClashMac complete rule profile using jsDelivr CDN (no proxy deadlock)."""
    providers = {}
    for name, body in c['rule-providers'].items():
        updated = copy.deepcopy(body)
        url = updated['url']
        if url.startswith(REPO_RAW):
            updated['url'] = JSDELIVR_RAW + url[len(REPO_RAW):]
        elif url.startswith(METACUBEX_RAW):
            updated['url'] = METACUBEX_JSDELIVR + url[len(METACUBEX_RAW):]
        updated.pop('proxy', None)
        providers[name] = updated

    profile_cfg = {
        'ipv6': False,
        'tcp-concurrent': True,
        'unified-delay': True,
        'sniffer': build_sniffer_config(),
        'profile': {
            'store-selected': True,
            'store-fake-ip': True,
        },
        'dns': build_clashmac_travel_dns(dns_override, ipv6_probes),
        'proxy-groups': copy.deepcopy(c['proxy-groups']),
        'rule-providers': providers,
        'rules': list(tello_udp['prepend-rules']) + list(c['rules']),
    }
    header = """\
# ClashMac（macOS）全球旅居一步直连完整规则配置（搭配「挂载代理提供者…」注入订阅，免塔台）：
# 由 scripts/gen_overwrites.py 从 tower.yaml / dns/mihomo.yaml / mihomo/tello-udp.yaml / rules/ipv6-probes.yaml 生成，不要手改。
#
# 用法：
#   1. 先在 ClashMac「配置文件」页添加你的机场远程订阅。
#   2. 点「导入远程配置」粘贴本文件 fastly.jsdelivr.net 链接并切为当前配置。
#   3. 执行「挂载代理提供者…」勾选你的订阅，节点即自动注入全部 18 个策略组。
#   4. 国内按需手选固定出口；出国（如赴日）只需将 🌍 海外默认 切为 DIRECT，当地与海外直连流量自动走物理网卡 system DNS，绝不跨墙反向回 223.5.5.5。
#
# 防双层代理提醒：在家连接已开启 OpenClash Fake-IP 的旁路由时，无需同时打开 ClashMac TUN；单独使用（主路由/热点/咖啡厅/酒店）时开启。
# 本文件所有 rule-providers 均走 fastly.jsdelivr.net 且不含 proxy 字段，解决冷启动时 🌍 海外默认=REJECT 无法拉取规则集的死锁。
"""
    dumped = yaml.safe_dump(profile_cfg, allow_unicode=True, sort_keys=False, width=4096)
    return header + '\n' + quote_nameserver_policy_keys(dumped) + '\n'


def to_surge_host(pattern):
    """Convert Mihomo +.domain syntax to Surge/Shadowrocket *.domain syntax."""
    if pattern.startswith('+.'):
        return '*.' + pattern[2:]
    return pattern


def render_shadowrocket_module(dns_override, ipv6_probes):
    """Generate Shadowrocket / Surge native .sgmodule from dns/mihomo.yaml and rules/ipv6-probes.yaml."""
    real_ip_hosts = []
    for item in effective_fake_ip_filter(dns_override, ipv6_probes):
        converted = to_surge_host(item)
        if converted not in real_ip_hosts:
            real_ip_hosts.append(converted)
    skip_proxy = [
        '127.0.0.1',
        '192.168.0.0/16',
        '10.0.0.0/8',
        '172.16.0.0/12',
        '100.64.0.0/10',
        'localhost',
        '*.local',
        'captive.apple.com',
        '*.pub.3gppnetwork.org',
        '*.wifi.t-mobile.com',
    ]
    lines = [
        '#!name=Personal Network Stability & Travel',
        '#!desc=Disable IPv6 leak, bypass Captive Portal / LAN, and keep real-IP DNS for Tello Wi-Fi Calling, Apple Push, NTP, and STUN.',
        '# Generated by scripts/gen_overwrites.py from dns/mihomo.yaml and rules/ipv6-probes.yaml; install in Shadowrocket via URL.',
        '',
        '[General]',
        'ipv6 = false',
        'bypass-system = true',
        'skip-proxy = %APPEND% ' + ', '.join(skip_proxy),
        'always-real-ip = %APPEND% ' + ', '.join(real_ip_hosts),
        'dns-server = system, 223.5.5.5, 119.29.29.29',
    ]
    return '\n'.join(lines) + '\n'


def fetch_yaml_payload(url, cache=None, attempts=6):
    """Load YAML payload from local repo when owned, or fetch upstream MetaCubeX YAML with retries."""
    if cache is not None and url in cache:
        return cache[url]
    if url.startswith(REPO_RAW):
        rel = url[len(REPO_RAW):]
        assert rel.startswith('rules/') and '..' not in rel, f'Unexpected local URL: {url}'
        content = yaml.safe_load((ROOT / rel).read_bytes())
        payload = content['payload']
    else:
        assert url.startswith('https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/'), (
            f'Untrusted upstream provider URL: {url}'
        )
        last_err = None
        payload = None
        for idx in range(attempts):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'personal-network-rules-generator'})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read(8 * 1024 * 1024 + 1)
                    expected_len = resp.headers.get('Content-Length')
                    if expected_len and len(data) != int(expected_len):
                        raise IOError(f'Truncated response for {url}: got {len(data)}, expected {expected_len}')
                    content = yaml.safe_load(data)
                    if not isinstance(content, dict) or not isinstance(content.get('payload'), list) or not content['payload']:
                        raise ValueError(f'Invalid YAML payload for {url}')
                    payload = content['payload']
                    break
            except Exception as exc:
                last_err = exc
                if idx + 1 < attempts:
                    time.sleep(0.5 * (idx + 1))
        if payload is None:
            raise last_err
    if cache is not None:
        cache[url] = payload
    return payload


def payload_entry_to_qx_rule(entry, policy):
    """Convert Clash domain payload item into (rule_type, value, policy)."""
    v = entry.strip()
    if v.startswith('+.'):
        return 'host-suffix', v[2:], policy
    if v.startswith('*.'):
        return 'host-wildcard', v, policy
    return 'host', v, policy


def build_qx_lists(qx_cfg):
    """Compile all 34 QX rules (personal + MetaCubeX) into 3 self-hosted native .list files."""
    out_dir = ROOT / 'qx' / 'rules'
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = {}

    routing_rules = []
    routing_seen = set()
    ads_rules = []
    ads_seen = set()
    cn_domain_rules = []
    cn_seen = set()

    for r in qx_cfg['rules']:
        parts = r.split(',')
        if parts[0] == 'MATCH' or parts[0] == 'GEOIP':
            continue
        provider, target = parts[1], normalize_qx_policy_name(parts[2])
        if provider == 'private-ip':
            continue
        url = qx_cfg['rule-providers'][provider]['url']
        payload = fetch_yaml_payload(url, cache=cache)

        if provider == 'category-ads-all':
            for entry in payload:
                rtype, val, pol = payload_entry_to_qx_rule(entry, 'proxy')
                if (rtype, val) not in ads_seen:
                    ads_seen.add((rtype, val))
                    ads_rules.append(f'{rtype}, {val}, {pol}')
        elif provider in ('cn-light', 'cn-light-extra'):
            for entry in payload:
                rtype, val, pol = payload_entry_to_qx_rule(entry, 'direct')
                if (rtype, val) not in cn_seen:
                    cn_seen.add((rtype, val))
                    cn_domain_rules.append(f'{rtype}, {val}, {pol}')
        else:
            for entry in payload:
                rtype, val, pol = payload_entry_to_qx_rule(entry, target)
                if (rtype, val) not in routing_seen:
                    routing_seen.add((rtype, val))
                    routing_rules.append(f'{rtype}, {val}, {pol}')

    outputs = {
        'routing.list': [
            '# Generated by scripts/gen_overwrites.py from tower-qx.yaml + MetaCubeX upstream; do not edit manually.',
            '# Self-hosted native QX routing rules (opt-parser=false), preserving exact tower-qx.yaml rule precedence.',
            *routing_rules,
        ],
        'ads.list': [
            '# Generated by scripts/gen_overwrites.py from MetaCubeX category-ads-all; do not edit manually.',
            *ads_rules,
        ],
        'cn-direct.list': [
            '# Generated by scripts/gen_overwrites.py from MetaCubeX geolocation-cn + cn-light-extra + private CIDRs + geoip-cn; do not edit manually.',
            *cn_domain_rules,
            *QX_LOCAL_PRIVATE_CIDRS,
            'geoip, cn, direct',
        ],
    }

    for fname, lines in outputs.items():
        (out_dir / fname).write_text('\n'.join(lines) + '\n')

    for stale in out_dir.glob('*.list'):
        if stale.name not in outputs:
            stale.unlink()


def is_valid_qx_exclusion_pattern(pattern):
    """QX dns_exclusion_list accepts exact hosts or single leading '*.suffix', never 'stun.*'."""
    if '*' not in pattern:
        return True
    return pattern.startswith('*.') and '*' not in pattern[2:]


def build_qx_dns_exclusion_list(dns_override, ipv6_probes):
    """Build QX [general] dns_exclusion_list from carrier defaults, dns/mihomo.yaml, and rules/ipv6-probes.yaml."""
    items = []
    for entry in (
        list(QX_CARRIER_DNS_EXCLUSIONS)
        + [to_surge_host(x) for x in effective_fake_ip_filter(dns_override, ipv6_probes)]
        + ['*.captive.apple.com']
    ):
        if is_valid_qx_exclusion_pattern(entry) and entry not in items:
            items.append(entry)
    return ', '.join(items)


def build_qx_dns_lines():
    """Return zero-touch global-travel [dns] lines for Quantumult X."""
    return [
        'no-ipv6',
        'server = 223.5.5.5',
        'server = 119.29.29.29',
        'server = /*.cn/223.5.5.5',
        'server = /captive.apple.com/system',
    ]


def normalize_qx_policy_name(name):
    """Normalize built-in Clash DIRECT/REJECT names to Quantumult X lowercase direct/reject."""
    if name == 'DIRECT':
        return 'direct'
    if name == 'REJECT':
        return 'reject'
    return name


def build_qx_filter_remote_lines(qx_cfg, base_url=JSDELIVR_RAW):
    """Return 3 self-hosted native QX [filter_remote] lines and final policy."""
    lines = [
        f'{base_url}qx/rules/routing.list, tag=核心分流, update-interval=86400, opt-parser=false, enabled=true',
        f'{base_url}qx/rules/ads.list, tag=广告过滤, force-policy=🛑 广告过滤, update-interval=86400, opt-parser=false, enabled=true',
        f'{base_url}qx/rules/cn-direct.list, tag=国内直连, force-policy=direct, update-interval=86400, opt-parser=false, enabled=true',
    ]
    final_policy = normalize_qx_policy_name(qx_cfg['rules'][-1].split(',', 1)[1])
    return lines, final_policy


def render_qx_dns_snippet(dns_override, ipv6_probes):
    """Generate QX [general] exclusion list and zero-touch travel [dns] snippet."""
    lines = [
        '# Quantumult X [general] 排除表与全球旅居免改 [dns] 片段（由 scripts/gen_overwrites.py 从 dns/mihomo.yaml 与 rules/ipv6-probes.yaml 生成）。',
        '# 若直接下载完整配置 qx/profile.conf，已内置本段内容，无需单独复制。',
        '',
        '[general]',
        f'dns_exclusion_list = {build_qx_dns_exclusion_list(dns_override, ipv6_probes)}',
        '',
        '[dns]',
        *build_qx_dns_lines(),
    ]
    return '\n'.join(lines) + '\n'


def render_qx_filter_remote_snippet(qx_cfg):
    """Generate lightweight QX [filter_remote] + [filter_local] snippet from tower-qx.yaml."""
    remote_lines, final_policy = build_qx_filter_remote_lines(qx_cfg, base_url=JSDELIVR_RAW)
    qx = [
        '# Quantumult X 自托管原生分流片段：由 scripts/gen_overwrites.py 生成。',
        '# 全部规则已预编译为 3 个原生 qx/rules/*.list（opt-parser=false，零 JS 解析开支、零外部仓库依赖，走 fastly.jsdelivr.net）。',
        '',
        '[general]',
        f'resource_parser_url = {KOP_XIAO_PARSER_URL}',
        '',
        '[filter_remote]',
        *remote_lines,
        '',
        '[filter_local]',
        f'final, {final_policy}',
    ]
    return '\n'.join(qx) + '\n'


def render_qx_profile(c, qx_cfg, dns_override, ipv6_probes, base_url=JSDELIVR_RAW, mirror_note=''):
    """Generate 1-URL complete Quantumult X profile from single-source repo files."""
    remote_lines, final_policy = build_qx_filter_remote_lines(qx_cfg, base_url=base_url)
    # QX forbids mixing explicit candidates with server-tag-regex= on the same line, and requires
    # referenced sub-policies to be declared earlier (topological order).
    # Layer 1: 7 pure regex node-selector groups (provider-agnostic server-tag-regex=.+).
    # Layer 2: 18 pure explicit business groups in strict topological order.
    regex_exit_groups = [
        '🌐 出口-默认',
        '🇭🇰 出口-香港',
        '🇺🇸 出口-美国',
        '🇸🇬 出口-新加坡',
        '🏦 出口-金融',
        '🪙 出口-Crypto',
        '🤖 出口-AI',
    ]
    business_groups = [
        ('🌍 海外默认', ['🌐 出口-默认', 'direct', 'reject']),
        ('🍎 Apple CDN', ['direct', '🌍 海外默认', 'reject']),
        ('🏦 银行-内地', ['direct', '🌍 海外默认', 'reject']),
        ('🏦 银行-香港', ['🇭🇰 出口-香港', '🌍 海外默认', 'direct', 'reject']),
        ('🏦 银行-美国', ['🇺🇸 出口-美国', '🌍 海外默认', 'direct', 'reject']),
        ('🏦 银行-新加坡', ['🇸🇬 出口-新加坡', '🌍 海外默认', 'direct', 'reject']),
        ('🏦 金融', ['🏦 出口-金融', '🇭🇰 出口-香港', '🇺🇸 出口-美国', '🇸🇬 出口-新加坡', '🌍 海外默认', 'direct', 'reject']),
        ('🇭🇰 香港服务', ['🇭🇰 出口-香港', '🏦 银行-香港', '🌍 海外默认', 'direct', 'reject']),
        ('🇺🇸 美国服务', ['🇺🇸 出口-美国', '🏦 银行-美国', '🌍 海外默认', 'direct', 'reject']),
        ('📈 券商-香港', ['🇭🇰 出口-香港', '🏦 银行-香港', '🌍 海外默认', 'direct', 'reject']),
        ('📈 券商-美国', ['🇺🇸 出口-美国', '🏦 银行-美国', '🌍 海外默认', 'direct', 'reject']),
        ('📈 券商-新加坡', ['🇸🇬 出口-新加坡', '🏦 银行-新加坡', '🌍 海外默认', 'direct', 'reject']),
        ('📈 富途/Moomoo', ['📈 券商-香港', '📈 券商-美国', '📈 券商-新加坡', '🏦 金融', 'direct', 'reject']),
        ('📈 Webull', ['📈 券商-香港', '📈 券商-美国', '📈 券商-新加坡', '🏦 金融', 'direct', 'reject']),
        ('📈 Tiger', ['📈 券商-香港', '📈 券商-美国', '📈 券商-新加坡', '🏦 金融', 'direct', 'reject']),
        ('🪙 Crypto', ['🪙 出口-Crypto', '🌍 海外默认', 'direct', 'reject']),
        ('🤖 AI / X', ['🤖 出口-AI', '🌍 海外默认', 'direct', 'reject']),
        ('🛑 广告过滤', ['reject', '🌍 海外默认', 'direct']),
    ]
    assert {g['name'] for g in c['proxy-groups']} == {name for name, _ in business_groups}, (
        'QX business_groups out of sync with tower.yaml proxy-groups'
    )
    policy_lines = [f'static = {name}, server-tag-regex=.+' for name in regex_exit_groups]
    policy_lines.extend(f"static = {name}, {', '.join(candidates)}" for name, candidates in business_groups)

    header_comment = (
        f'# Quantumult X 一键完整配置{mirror_note}：由 scripts/gen_overwrites.py 从 tower.yaml / tower-qx.yaml / dns/mihomo.yaml / rules/ipv6-probes.yaml 自动生成。'
    )
    lines = [
        header_comment,
        '# 用法：QX「设置 -> 配置文件 -> 下载」粘贴本文件 URL 并启用；加完节点后只需在「出口-*」选好对应节点即可，18 个业务组默认就绪，全程零文本编辑。',
        '',
        '[general]',
        'server_check_url = http://www.gstatic.com/generate_204',
        'server_check_timeout = 3000',
        f'resource_parser_url = {KOP_XIAO_PARSER_URL}',
        'fallback_udp_policy = reject',
        f'dns_exclusion_list = {build_qx_dns_exclusion_list(dns_override, ipv6_probes)}',
        'excluded_routes = 192.168.0.0/16, 172.16.0.0/12, 100.64.0.0/10, 10.0.0.0/8',
        'icmp_auto_reply = true',
        '',
        '[dns]',
        *build_qx_dns_lines(),
        '',
        '[policy]',
        *policy_lines,
        '',
        '[server_remote]',
        '; 请直接在 QX 图形界面「节点 -> 引用 -> +」添加你的机场订阅（不要在本文件写入订阅链接或节点凭据）。',
        '; 如机场返回 Clash YAML / Base64 / VLESS / AnyTLS，开启资源解析器（opt-parser=true）会自动解析。',
        '',
        '[filter_remote]',
        *remote_lines,
        '',
        '[rewrite_remote]',
        '; 按需在 QX 图形界面「重写 -> 引用 -> +」添加远程重写',
        '',
        '[server_local]',
        '; 节点建议在「节点 -> 引用」管理，或按需在此添加本地节点',
        '',
        '[filter_local]',
        f'final, {final_policy}',
        '',
        '[rewrite_local]',
        '; 本地重写规则（留空）',
        '',
        '[task_local]',
        f'event-interaction {base_url}qx/exit-check.js, tag=出口体检, img-url=text.magnifyingglass.system, enabled=true',
        '',
        '[http_backend]',
        '; 本地 HTTP Backend（留空）',
        '',
        '[mitm]',
        ';passphrase =',
        ';hostname =',
    ]
    return '\n'.join(lines) + '\n'


def check_local_qx_lists(qx_cfg):
    """Offline check: verify every repo-owned rules/*.yaml entry is reflected in compiled qx/rules/*.list."""
    def parse_list(path):
        mapping = {}
        for line in path.read_text().splitlines():
            s = line.strip()
            if not s or s.startswith(('#', ';')):
                continue
            rt, val, pol = [x.strip() for x in s.split(',')]
            mapping.setdefault((rt, val), pol)
        return mapping

    routing_map = parse_list(ROOT / 'qx' / 'rules' / 'routing.list')
    cn_map = parse_list(ROOT / 'qx' / 'rules' / 'cn-direct.list')
    routing_seen = set()
    cn_seen = set()

    for r in qx_cfg['rules']:
        parts = r.split(',')
        if parts[0] in ('MATCH', 'GEOIP'):
            continue
        provider, target = parts[1], normalize_qx_policy_name(parts[2])
        if provider in ('private-ip', 'category-ads-all'):
            continue
        url = qx_cfg['rule-providers'][provider]['url']
        if not url.startswith(REPO_RAW):
            continue
        payload = fetch_yaml_payload(url)
        if provider == 'cn-light-extra':
            for entry in payload:
                rtype, val, pol = payload_entry_to_qx_rule(entry, 'direct')
                if (rtype, val) in cn_seen:
                    continue
                cn_seen.add((rtype, val))
                got = cn_map.get((rtype, val))
                assert got == pol, (
                    f'qx/rules/cn-direct.list out of sync for {provider} ({rtype}, {val}): '
                    f'expected {pol!r}, got {got!r}. Run python3 scripts/gen_overwrites.py'
                )
        else:
            for entry in payload:
                rtype, val, pol = payload_entry_to_qx_rule(entry, target)
                if (rtype, val) in routing_seen:
                    continue
                routing_seen.add((rtype, val))
                got = routing_map.get((rtype, val))
                assert got == pol, (
                    f'qx/rules/routing.list out of sync for {provider} ({rtype}, {val}): '
                    f'expected {pol!r}, got {got!r}. Run python3 scripts/gen_overwrites.py'
                )


def main():
    parser = argparse.ArgumentParser(description='Generate or check derived network rule outputs.')
    parser.add_argument('--check', action='store_true', help='Verify outputs stay in sync without writing or fetching upstream.')
    args = parser.parse_args()

    c = yaml.safe_load((ROOT / 'tower.yaml').read_text())
    dns_override = yaml.safe_load((ROOT / 'dns' / 'mihomo.yaml').read_text())
    tello_udp = yaml.safe_load((ROOT / 'mihomo' / 'tello-udp.yaml').read_text())
    ipv6_probes = yaml.safe_load((ROOT / 'rules' / 'ipv6-probes.yaml').read_text())['payload']

    qx_cfg, tower_qx_text = build_tower_qx(c, write=False)
    deterministic_outputs = {
        ROOT / 'tower-qx.yaml': tower_qx_text,
        ROOT / 'mihomo' / 'openclash-ruleset.conf': render_openclash_ruleset_overwrite(c),
        ROOT / 'mihomo' / 'openclash-stability.conf': render_openclash_stability_overwrite(dns_override, tello_udp, ipv6_probes),
        ROOT / 'dns' / 'clashmac-travel.yaml': render_clashmac_travel_dns_fragment(dns_override, ipv6_probes),
        ROOT / 'mihomo' / 'clashmac-travel.yaml': render_clashmac_travel_profile(c, dns_override, tello_udp, ipv6_probes),
        ROOT / 'shadowrocket' / 'stability.sgmodule': render_shadowrocket_module(dns_override, ipv6_probes),
        ROOT / 'qx' / 'dns-snippet.conf': render_qx_dns_snippet(dns_override, ipv6_probes),
        ROOT / 'qx' / 'filter-remote-snippet.conf': render_qx_filter_remote_snippet(qx_cfg),
        ROOT / 'qx' / 'profile.conf': render_qx_profile(c, qx_cfg, dns_override, ipv6_probes, base_url=JSDELIVR_RAW),
        ROOT / 'qx' / 'profile-cn.conf': render_qx_profile(
            c,
            qx_cfg,
            dns_override,
            ipv6_probes,
            base_url=JSDELIVR_RAW,
            mirror_note='（兼容别名，与 qx/profile.conf 完全一致）',
        ),
    }

    if args.check:
        for path, expected in deterministic_outputs.items():
            rel = path.relative_to(ROOT)
            assert path.exists(), f'Missing derived output {rel}; run python3 scripts/gen_overwrites.py'
            assert path.read_text() == expected, f'Derived output out of sync: {rel}; run python3 scripts/gen_overwrites.py'
        check_local_qx_lists(qx_cfg)
        print(f'PASS: {len(deterministic_outputs)} deterministic outputs and local QX rule entries are synchronized.')
        return

    for path, content in deterministic_outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    build_qx_lists(qx_cfg)
    print(
        'Regenerated tower-qx.yaml, mihomo/openclash-ruleset.conf, mihomo/openclash-stability.conf, '
        'dns/clashmac-travel.yaml, mihomo/clashmac-travel.yaml, shadowrocket/stability.sgmodule, '
        'qx/rules/*.list, qx/dns-snippet.conf, qx/filter-remote-snippet.conf, qx/profile.conf, and qx/profile-cn.conf.'
    )


if __name__ == '__main__':
    main()

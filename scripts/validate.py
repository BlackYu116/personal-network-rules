#!/usr/bin/env python3
"""Validate provider-independent dual-profile routing with synthetic nodes; never load subscriptions."""
import argparse
import concurrent.futures
import ipaddress
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import yaml
from gen_financial_rules import POLICIES, catalog, outputs
from gen_overwrites import (
    CAPTIVE_PORTAL_HOSTS,
    CN_LIGHT_URL,
    JSDELIVR_RAW,
    KOP_XIAO_PARSER_URL,
    QX_LOCAL_PRIVATE_CIDRS,
    REPO_RAW,
    SNIFFER_SKIP_DOMAINS,
    build_tower_qx,
    effective_fake_ip_filter,
)

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mihomo-bin')
args = p.parse_args()


class UniqueKeyLoader(yaml.SafeLoader):
    pass


def construct_mapping_no_duplicates(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise ValueError(f'Duplicate YAML key: {key!r}')
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    construct_mapping_no_duplicates,
)


def load_yaml_unique(text, label):
    try:
        return yaml.load(text, Loader=UniqueKeyLoader)
    except ValueError as exc:
        raise AssertionError(f'{label}: {exc}') from exc


G, F, C, A, ADS = '🌍 海外默认', '🏦 金融', '🪙 Crypto', '🤖 AI / X', '🛑 广告过滤'
APPLE, HK_SVC, US_SVC = '🍎 Apple CDN', '🇭🇰 香港服务', '🇺🇸 美国服务'
CN, HK, US, SG = '🏦 银行-内地', '🏦 银行-香港', '🏦 银行-美国', '🏦 银行-新加坡'
BK, BU, BS = '📈 券商-香港', '📈 券商-美国', '📈 券商-新加坡'
FT, WB, TG = '📈 富途/Moomoo', '📈 Webull', '📈 Tiger'
EXPECTED_GROUPS = {G, F, C, A, ADS, APPLE, HK_SVC, US_SVC, CN, HK, US, SG, BK, BU, BS, FT, WB, TG}
DEFAULT_DIRECT_GROUPS = {CN, APPLE}

FORBIDDEN_MARKERS = ['vless://', 'ss://', 'token2=', 'PRIVATE KEY', 'password:', 'uuid:', 'private-key:', 'DMIT', 'AmyTelecom', '日本节点', '美国节点']


def check_template_structure(path):
    raw = path.read_text()
    for marker in FORBIDDEN_MARKERS:
        assert marker not in raw, f'Credential or provider/region dependency in {path.name}: {marker}'
    c = load_yaml_unique(raw, path.name)
    assert set(c) == {'ipv6', 'rules', 'proxy-groups', 'rule-providers', 'profile', 'dns'}, f'{path.name} keys mismatch'
    assert c['ipv6'] is False, f'{path.name} must set ipv6: false'
    groups = {g['name']: g for g in c['proxy-groups']}
    assert set(groups) == EXPECTED_GROUPS and len(c['proxy-groups']) == len(EXPECTED_GROUPS), f'{path.name} group set mismatch'
    assert c['profile']['store-selected'] is True
    for name, group in groups.items():
        assert group['type'] == 'select'
        assert group['proxies']
        assert all(x in groups or x in ['DIRECT', 'REJECT'] for x in group['proxies'])
        if name != ADS:
            assert group['include-all'] is True and group['filter'] == '.*'
    # Stable-exit philosophy: no auto-switching group may enter the template.
    assert all(g['type'] == 'select' for g in c['proxy-groups'])
    assert set(c['dns']) == {'default-nameserver', 'nameserver'}
    # Tower line-oriented parser expects 4-space multiline list items under dns:
    dns_block = raw.split('\ndns:\n', 1)[1]
    assert '    - ' in dns_block and '[' not in dns_block, f'{path.name} dns block must keep 4-space list syntax for Tower'

    def check_group_graph(name, seen_path):
        assert name not in seen_path, 'Cycle among selectable policies: ' + name
        for target in groups[name]['proxies']:
            if target in groups:
                check_group_graph(target, seen_path | {name})

    for name in groups:
        check_group_graph(name, set())

    def choices(pool):
        return {n: list(g['proxies']) + ([x for x in pool if re.search(g['filter'], x)] if g.get('include-all') else []) for n, g in groups.items()}

    def leaf(name, pool, selected=None, seen=None):
        selected, seen = selected or {}, seen or set()
        assert name not in seen, 'Group cycle'
        if name not in groups:
            return name
        candidates = choices(pool)[name]
        chosen = selected.get(name, candidates[0])
        assert chosen in candidates, 'Missing node or policy candidate'
        return leaf(chosen, pool, selected, seen | {name})

    for pool in [['node-a', 'node-b'], ['任意来源-甲', '任意来源-乙'], []]:
        for name in groups:
            want = 'DIRECT' if name in DEFAULT_DIRECT_GROUPS else 'REJECT'
            assert leaf(name, pool) == want, f'First import default mismatch for {name} in {path.name}'
        if pool:
            # Independent locked groups must not inherit 🌍 海外默认 when it is DIRECT/unset.
            for isolated in [F, A, C, HK, US, SG, BK, BU, BS, HK_SVC, US_SVC]:
                assert leaf(isolated, pool, {G: pool[0]}) == 'REJECT', f'{isolated} must not follow global exit silently'
                assert leaf(isolated, pool, {G: 'DIRECT', isolated: pool[1]}) == pool[1]
                assert leaf(isolated, pool, {G: pool[0], isolated: pool[1]}) == pool[1]
            assert leaf(ADS, pool, {G: pool[0], ADS: G}) == pool[0]
            assert leaf(CN, pool, {G: pool[0]}) == 'DIRECT'
            assert leaf(APPLE, pool, {G: pool[0]}) == 'DIRECT'
            assert leaf(CN, pool, {CN: pool[1]}) == pool[1]
            assert leaf(APPLE, pool, {APPLE: pool[1]}) == pool[1]
            for brand in [FT, WB, TG]:
                assert leaf(brand, pool, {G: pool[0]}) == 'REJECT'
                assert leaf(brand, pool, {BK: pool[0], BU: pool[1]}) == pool[0]
                assert leaf(brand, pool, {BK: pool[0], BU: pool[1], brand: BU}) == pool[1]

    return c, groups, leaf


c, groups, leaf_full = check_template_structure(ROOT / 'tower.yaml')
cqx, groups_qx, leaf_qx = check_template_structure(ROOT / 'tower-qx.yaml')
assert groups_qx == groups, 'tower-qx.yaml proxy-groups must stay identical to tower.yaml'


def fetch_url_with_retry(url, attempts=6):
    last_err = None
    for idx in range(attempts):
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'personal-network-rules-validator'})
            with urllib.request.urlopen(request, timeout=30) as response:
                data = response.read(8 * 1024 * 1024 + 1)
                expected_len = response.headers.get('Content-Length')
                if expected_len and len(data) != int(expected_len):
                    raise IOError(f'Truncated response for {url}: got {len(data)}, expected {expected_len}')
                content = yaml.safe_load(data)
                if not isinstance(content, dict) or not isinstance(content.get('payload'), list) or not content['payload']:
                    raise ValueError(f'Invalid YAML payload structure for {url}')
                if not all(isinstance(x, str) for x in content['payload']):
                    raise ValueError(f'Non-string payload entry for {url}')
                return data, content['payload']
        except Exception as exc:
            last_err = exc
            if idx + 1 < attempts:
                time.sleep(0.5 * (idx + 1))
    raise last_err


all_provider_items = {}
for k, v in c['rule-providers'].items():
    all_provider_items[k] = v
for k, v in cqx['rule-providers'].items():
    if k in all_provider_items:
        assert all_provider_items[k] == v, f'Provider mismatch between tower.yaml and tower-qx.yaml: {k}'
    else:
        all_provider_items[k] = v


def get(item):
    name, provider = item
    assert provider['interval'] == 86400
    assert provider['behavior'] in ['domain', 'ipcidr'] and provider['format'] == 'yaml'
    assert provider['proxy'] == G
    if provider['url'].startswith(REPO_RAW):
        rel = provider['url'][len(REPO_RAW):]
        assert rel.startswith('rules/') and '..' not in rel
        data = (ROOT / rel).read_bytes()
        content = yaml.safe_load(data)
        assert isinstance(content, dict) and isinstance(content.get('payload'), list) and content['payload']
        assert all(isinstance(x, str) for x in content['payload'])
        payload = content['payload']
    else:
        assert provider['url'].startswith('https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/'), (
            f'Untrusted upstream provider URL: {provider["url"]}'
        )
        data, payload = fetch_url_with_retry(provider['url'])
    assert len(data) <= 8 * 1024 * 1024
    return name, provider, data, payload


with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
    loaded = list(ex.map(get, all_provider_items.items()))

sets = {}
for name, provider, data, payload in loaded:
    if provider['behavior'] == 'domain':
        sets[name] = (set(v for v in payload if not v.startswith('+.')), set(v[2:] for v in payload if v.startswith('+.')))
    else:
        sets[name] = [ipaddress.ip_network(v) for v in payload]

# Ensure lightweight mobile CN list stays compact for iOS 50MB Jetsam budget.
cn_light_count = len(sets['cn-light'][0]) + len(sets['cn-light'][1]) + len(sets['cn-light-extra'][0]) + len(sets['cn-light-extra'][1])
assert 1000 < cn_light_count < 10000, f'Unexpected lightweight CN size: {cn_light_count}'

# Check no duplicate keys across all personal YAML rule files.
for ypath in sorted((ROOT / 'rules').glob('*.yaml')):
    load_yaml_unique(ypath.read_text(), ypath.name)

# Duplicate explicit opposite-policy exceptions need a human decision, not silent precedence.
direct = yaml.safe_load((ROOT / 'rules/direct.yaml').read_text())['payload']
proxy = yaml.safe_load((ROOT / 'rules/proxy.yaml').read_text())['payload']
assert not set(direct) & set(proxy), 'Same entry in direct and proxy exceptions'

# Verify Non-IP rules strictly precede all IP/GEOIP rules in tower-qx.yaml.
seen_ip_rule = False
for row in cqx['rules']:
    z = row.split(',')
    if z[0] == 'MATCH':
        continue
    if z[0] in ('IP-CIDR', 'IP-CIDR6', 'GEOIP'):
        seen_ip_rule = True
    elif z[0] == 'RULE-SET':
        if cqx['rule-providers'][z[1]]['behavior'] == 'ipcidr':
            seen_ip_rule = True
        else:
            assert not seen_ip_rule, f'Non-IP rule {row} appears after IP/GEOIP rule in tower-qx.yaml'


def route(host, cfg, rules=None, extra_targets=(), geoip_cn_ips=()):
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    for row in cfg['rules'] if rules is None else rules:
        z = row.split(',')
        if z[0] == 'MATCH':
            assert z[1] in groups
            return z[1]
        assert z[2] in groups or z[2] in ['DIRECT', 'REJECT'] or z[2] in extra_targets
        if z[0] == 'DOMAIN-SUFFIX':
            match = host == z[1] or host.endswith('.' + z[1])
        elif z[0] == 'IP-CIDR' or z[0] == 'IP-CIDR6':
            match = ip is not None and ip in ipaddress.ip_network(z[1])
        elif z[0] == 'GEOIP' and z[1] == 'CN':
            match = host in geoip_cn_ips or (ip is not None and any(ip in net for net in sets['cn-ip']))
        elif z[0] == 'RULE-SET' and cfg['rule-providers'][z[1]]['behavior'] == 'domain':
            exact, suffix = sets[z[1]]
            parts = host.split('.')
            match = host in exact or any('.'.join(parts[i:]) in suffix for i in range(len(parts)))
        else:
            assert z[0] == 'RULE-SET' and z[1] in sets
            match = ip is not None and any(ip in net for net in sets[z[1]])
        if match:
            return z[2]
    raise AssertionError('Missing final rule')


cases = {h: 'DIRECT' for h in [
    'tello.com', 'epdg.epc.mnc260.mcc310.pub.3gppnetwork.org',
    'epdg.epc.mnc240.mcc310.pub.3gppnetwork.org', 'test.wifi.t-mobile.com', '192.168.2.22',
    'captive.apple.com', 'connectivitycheck.gstatic.com', 'www.msftconnecttest.com', 'detectportal.firefox.com',
    'fc00::1', 'router.lan', 'localhost', 'api.deepseek.com', 'www.bilibili.com',
    'www.baidu.com', 'www.taobao.com', 'www.jd.com', 'www.xiaohongshu.com', 'service.gov.cn',
    'zhihu.com', '36kr.com', 'www.caixin.com', 'uuyc.163.com', 'uu.163.com', 'myip.ipip.net',
]}
ipv6_probes = yaml.safe_load((ROOT / 'rules' / 'ipv6-probes.yaml').read_text())['payload']
for probe in ipv6_probes:
    if probe.startswith('+.'):
        suffix = probe[2:]
        cases[suffix] = 'REJECT'
        cases['probe.' + suffix] = 'REJECT'
    else:
        cases[probe] = 'REJECT'
cases.update({h: 'DIRECT' for h in [
    'www.pingpongx.com', 'fourier.taobao.com', 'retcode.taobao.com',
    'baichuan-sdk.alicdn.com', 'nbsdk-baichuan.alicdn.com', 'nbsdk-baichuan.taobao.com',
    'gia.jd.com', 'dig.bdurl.net', 'sf3-ttcdn-tos.pstatp.com',
    'www.goofish.com', 'sns-webpic-qc.xhscdn.com', 'v26-web.douyinvod.com',
    'pull-flv-l11.douyincdn.com', 'm701.music.126.net', 'mail.126.com',
    'api.io.mi.com', 'jd.hk',
]})
cases.update({h: APPLE for h in [
    'mensura.cdn-apple.com', 'appldnld.g.aaplimg.com', 'a1.mzstatic.com', 'swscan.apple.com',
]})
cases.update({h: HK_SVC for h in [
    'www.viu.tv', 'www.mytvsuper.com', 'www.hktvmall.com', 'www.gov.hk',
]})
cases.update({h: US_SVC for h in [
    'www.hulu.com', 'www.max.com', 'www.peacocktv.com', 'www.paramountplus.com', 'www.usps.com',
]})
cases.update({h: F for h in ['trade.thinkorswim.com', 'www.tdameritrade.com', 'www.ameritrade.com', 'tos.mx', 'tosmediaserver.schwab.com', 'thinkorswim-services.schwab.com', 'papermoney-services.schwab.com', 'test.schwab.tech', 'thinkorswim-services-b.tos-prd.prd.gcp.schwabcloud.com', 'www.schwab.com.hk', 'www.schwab.com.sg', 'www.hsbc.co.uk', 'www.hsbc.com', 'www2.secure.hsbcnet.com', 'www.privatebanking.hsbc.com', 'www.hsbc.com.au', 'www.interactivebrokers.com', 'api.ibkr.com', 'www.schwab.com', 'www.longbridge.com', 'openapi.longportapp.com']})
cases.update({h: CN for h in ['www.hsbc.com.cn', 'www.services.online-banking.hsbc.com.cn', 'www.hsbcqh.com.cn', 'www.hsbcinsurance.com.cn', 'www.cn.secure.hsbcnet.com', 'www.icbc.com.cn', 'www.ccb.com', 'www.boc.cn', 'www.abchina.com', 'www.cmbchina.com', 'www.bankcomm.com']})
cases.update({h: HK for h in ['www.hsbc.com.hk', 'www.services.online-banking.hsbc.com.hk', 'financialplanningpublic.hk.personal-banking.hsbc.com', 'bank.za.group', 'developer.bank.za.group', 'bank-invest.za.group', 'business-internet-banking.za.group', 'cdn.za.group']})
cases.update({h: US for h in [
    'www.us.hsbc.com', 'www.security.us.hsbc.com', 'services.online-banking.us.hsbc.com',
    'investmentsplanning.us.personal-banking.hsbc.com',
    'dashboard.stripe.com', 'connect.stripe.com', 'access.stripe.com', 'auth.stripe.com', 'workbench.stripe.com',
]})
cases.update({h: SG for h in ['www.hsbc.com.sg', 'www.dbs.com.sg', 'internet-banking.dbs.com.sg', 'www.posb.com.sg', 'www.ocbc.com', 'internet.ocbc.com', 'pib.uob.com.sg', 'www.uob.sg', 'www.uobgroup.com.sg', 'www.starryblu.com', 'blog.starryblu.com', 'h2static.wotransfer.com', 'sg.starryblu.com', 'starryblu-public.oss-accelerate.aliyuncs.com']})
cases.update({h: C for h in ['www.binance.com', 'www.okx.com', 'www.tradingview.com', 'zftksc.cdn-settings.appsflyersdk.com']})
cases.update({h: A for h in ['claude.ai', 'x.com', 'api.x.com', 'pbs.twimg.com', 'video.twimg.com', 't.co', 'grok.com', 'x.ai', 'chatgpt.com', 'cdn.oaistatic.com', 'api.anthropic.com', 'gemini.google.com', 'generativelanguage.googleapis.com', 'aistudio.google.com', 'perplexity.ai', 'api.githubcopilot.com', 'cursor.com']})
cases.update({h: G for h in [
    'www.microsoft.com', 'outlook.live.com', 'login.microsoftonline.com', 'apple.news', 'news-client-search.apple.com',
    'gateway.icloud.com', 'www.t-mobile.com', 'raw.githubusercontent.com', 'github.com', '208.54.85.1',
    'unlisted-routing-test-7d95.net', 'hotel-wifi.jp', 'ip.net.coffee',
    'js.stripe.com', 'checkout.stripe.com', 'billing.stripe.com', 'api.stripe.com',
]})
cases['doubleclick.net'] = ADS
cases.update({h: A for h in ['copilot.github.com', 'copilot-proxy.githubusercontent.com', 'copilot-telemetry.githubusercontent.com', 'copilot-telemetry-service.githubusercontent.com']})
cases.update({h: BU for h in ['trade.thinkorswim.com', 'www.tdameritrade.com', 'www.ameritrade.com', 'tos.mx', 'tosmediaserver.schwab.com', 'thinkorswim-services.schwab.com', 'papermoney-services.schwab.com', 'test.schwab.tech', 'thinkorswim-services-b.tos-prd.prd.gcp.schwabcloud.com', 'www.schwab.com.hk', 'www.schwab.com.sg', 'www.schwab.com']})
cases.update({h: BK for h in ['www.longbridge.com', 'openapi.longportapp.com', 'openapi.longbridge.com', 'quote.longbridge.cn', 'assets.lbkrs.com']})
cases.update({h: HK for h in ['www.bochk.com', 'www.icbcasia.com', 'www.hangseng.com', 'www.hkbea.com']})
cases.update({h: US for h in ['app.mercury.com', 'online.eastwestbank.com', 'www.velobank.com', 'secure.bankofamerica.com']})

financial = catalog()
for path, expected in outputs(financial).items():
    assert path.read_text() == expected, 'Financial list out of sync: ' + path.name
for service in financial['services']:
    want = POLICIES[service['policy']]
    hosts = service['exact'] + service.get('test_hosts', [])
    hosts += [host for suffix in service['suffixes'] for host in [suffix, 'routing-fixture.' + suffix]]
    for host in hosts:
        assert host not in cases or cases[host] == want, ('Conflicting financial test case', host, cases.get(host), want)
        cases[host] = want

cases.update({'online.asia.ccb.com': HK, 'www.ccb.com': CN,
              'cn.cmbwinglungbank.com': CN, 'www.cmbwinglungbank.com': HK,
              'internet-banking.hk.dbs.com': HK, 'www.dbs.com.sg': SG,
              'velocity.ocbc.com': F, 'www.ocbc.com': SG,
              'retail.sc.com': F, 'online.citi.com': F,
              'www.americanexpress.com': F, 'www.td.com': F,
              'eastwest.bankonline.com': F, 'hktrade.wbsecurities.com': WB,
              'trade.webullfintech.com': WB, 'passport.futunn.com': FT,
              'q.futunn.com': FT, 'www.futusg.com': FT,
              'www.tigerbrokers.com.sg': TG, 'www.itiger.com': TG})

for cfg, label in [(c, 'tower.yaml'), (cqx, 'tower-qx.yaml')]:
    for host, want in cases.items():
        got = route(host, cfg)
        assert got == want, (label, host, got, want)
    assert route('insure.za.group', cfg) != HK, 'Do not classify every ZA Group business as ZA Bank'
    assert route('www.dbs.com', cfg) != SG, 'Do not guess region from a shared group domain'
    assert route('www.ocbc.com.my', cfg) != SG, 'Do not classify other-country suffixes as Singapore'
    assert route('223.5.5.5', cfg) == 'DIRECT'
    assert route('1.1.1.1', cfg) == G
    # Verify GEOIP,CN / cn-ip fallback for domains resolved to Chinese IPs.
    assert route('unlisted-domestic-cdn.example', cfg, geoip_cn_ips={'unlisted-domestic-cdn.example'}) == 'DIRECT'
    assert cfg['rules'][-1] == 'MATCH,' + G
    assert not any(x.startswith('AND,') for x in cfg['rules'])

# Dual-mode simulation: Mainland China mode vs Overseas Travel mode (e.g. Japan: 🌍 海外默认 -> DIRECT)
pool = ['hk-node', 'us-node', 'jp-node', 'sg-node']
cn_mode = {G: 'hk-node', F: 'us-node', A: 'us-node', C: 'jp-node', HK: 'hk-node', US: 'us-node', SG: 'sg-node', BK: 'hk-node', BU: 'us-node', BS: 'sg-node', HK_SVC: 'hk-node', US_SVC: 'us-node'}
travel_mode = dict(cn_mode, **{G: 'DIRECT'})

for cfg, leaf, label in [(c, leaf_full, 'tower.yaml'), (cqx, leaf_qx, 'tower-qx.yaml')]:
    # Mainland mode checks
    assert leaf(route('mensura.cdn-apple.com', cfg), pool, cn_mode) == 'DIRECT'
    assert leaf(route('captive.apple.com', cfg), pool, cn_mode) == 'DIRECT'
    assert leaf(route('apple.news', cfg), pool, cn_mode) == 'hk-node'
    assert leaf(route('www.baidu.com', cfg), pool, cn_mode) == 'DIRECT'
    assert leaf(route('x.com', cfg), pool, cn_mode) == 'us-node'
    # Travel mode (Japan) checks: local & CN sites go DIRECT, locked exits remain pinned!
    for direct_host in ['www.baidu.com', 'api.deepseek.com', 'www.icbc.com.cn', 'mensura.cdn-apple.com', 'captive.apple.com', 'tello.com', 'epdg.epc.mnc260.mcc310.pub.3gppnetwork.org', 'hotel-wifi.jp', 'github.com']:
        assert leaf(route(direct_host, cfg), pool, travel_mode) == 'DIRECT', (label, 'travel DIRECT failed', direct_host)
    for pinned_host, expected_exit in [
        ('x.com', 'us-node'),
        ('claude.ai', 'us-node'),
        ('www.interactivebrokers.com', 'us-node'),
        ('www.hsbc.com.hk', 'hk-node'),
        ('www.us.hsbc.com', 'us-node'),
        ('www.hulu.com', 'us-node'),
        ('www.viu.tv', 'hk-node'),
        ('www.binance.com', 'jp-node'),
    ]:
        assert leaf(route(pinned_host, cfg), pool, travel_mode) == expected_exit, (label, 'travel pin failed', pinned_host)

# Regional rules must never collide with each other or hk/us non-financial extensions.
regional_entries = {}
for name in list(POLICIES) + ['hk', 'us']:
    entries = yaml.safe_load((ROOT / 'rules' / (name + '.yaml')).read_text())['payload']
    assert len(entries) == len(set(entries)), 'Duplicate regional exception in ' + name
    for entry in entries:
        assert entry not in regional_entries, f'Ambiguous regional exception {entry} in {name} vs {regional_entries[entry]}'
        regional_entries[entry] = name

# Tailscale prefix compatibility test across both templates.
ts = 'fixture-tailscale'
ts_prefix = ['DOMAIN-SUFFIX,fixture-tailnet.example,' + ts,
             'IP-CIDR,100.64.0.0/10,' + ts + ',no-resolve',
             'IP-CIDR6,fd7a:115c:a1e0::/48,' + ts + ',no-resolve']
for cfg in [c, cqx]:
    for host in ['nas.fixture-tailnet.example', '100.64.0.42', 'fd7a:115c:a1e0::1']:
        assert route(host, cfg, ts_prefix + cfg['rules'], (ts,)) == ts
    for host, want in cases.items():
        assert route(host, cfg, ts_prefix + cfg['rules'], (ts,)) == want

# Ensure active configs/lists contain zero forbidden provider/credential markers.
for scan_path in (
    list((ROOT / 'rules').glob('*.yaml'))
    + list((ROOT / 'dns').glob('*.yaml'))
    + list((ROOT / 'mihomo').glob('*'))
    + list((ROOT / 'qx' / 'rules').glob('*.list'))
    + list((ROOT / 'shadowrocket').glob('*'))
    + [
        ROOT / 'qx' / 'filter-remote-snippet.conf',
        ROOT / 'qx' / 'dns-snippet.conf',
        ROOT / 'qx' / 'profile.conf',
        ROOT / 'qx' / 'profile-cn.conf',
        ROOT / 'README.md',
    ]
):
    if scan_path.is_file():
        txt = scan_path.read_text()
        for marker in FORBIDDEN_MARKERS:
            assert marker not in txt, f'Forbidden marker {marker} in {scan_path.name}'

DOC_FORBIDDEN_MARKERS = ['vless://', 'ss://', 'token2=', 'PRIVATE KEY', 'password:', 'uuid:', 'private-key:', 'DMIT', 'AmyTelecom']
doc_scan_targets = [ROOT / 'AGENTS.md', ROOT / 'CLAUDE.md', ROOT / 'CHANGELOG.md'] + sorted((ROOT / 'docs').glob('*.md'))
for doc_path in doc_scan_targets:
    txt = doc_path.read_text()
    for marker in DOC_FORBIDDEN_MARKERS:
        assert marker not in txt, f'Forbidden marker {marker} in {doc_path.name}'

# Ensure all local markdown links in root & docs markdown files resolve.
link_scan_targets = [ROOT / 'README.md', ROOT / 'AGENTS.md', ROOT / 'CLAUDE.md', ROOT / 'CHANGELOG.md'] + sorted((ROOT / 'docs').glob('*.md'))
for md in link_scan_targets:
    txt = md.read_text()
    for m in re.finditer(r'\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)', txt):
        target = m.group(1)
        if target.startswith(('http://', 'https://', 'mailto:')):
            continue
        resolved = (md.parent / target).resolve()
        assert resolved.exists(), f'Broken markdown link in {md.relative_to(ROOT)}: {target}'

# Derived artifacts must stay synchronized.
derived_full_rules = [r for r in c['rules'] if not r.startswith('MATCH,')]
overwrite = load_yaml_unique((ROOT / 'mihomo' / 'openclash-ruleset.conf').read_text().split('[YAML]', 1)[1], 'openclash-ruleset.conf')
assert overwrite['rule-providers'] == c['rule-providers'], 'openclash-ruleset.conf out of sync with tower.yaml'
assert overwrite['+rules'] == derived_full_rules, 'openclash-ruleset.conf +rules out of sync with tower.yaml'

stability = load_yaml_unique((ROOT / 'mihomo' / 'openclash-stability.conf').read_text().split('[YAML]', 1)[1], 'openclash-stability.conf')
dns_override = load_yaml_unique((ROOT / 'dns' / 'mihomo.yaml').read_text(), 'dns/mihomo.yaml')
extra = load_yaml_unique((ROOT / 'mihomo/tello-udp.yaml').read_text(), 'mihomo/tello-udp.yaml')['prepend-rules']
assert '+fake-ip-filter' not in stability['dns'], 'openclash-stability.conf must use standard fake-ip-filter'
expected_stability_dns = dict(dns_override['dns'])
expected_stability_dns['fake-ip-filter'] = effective_fake_ip_filter(dns_override, ipv6_probes)
assert stability['dns'] == expected_stability_dns, 'openclash-stability.conf dns out of sync with dns/mihomo.yaml'
assert stability['+rules'] == extra, 'openclash-stability.conf +rules out of sync with mihomo/tello-udp.yaml'
assert not any('private' in r for r in stability['+rules']), 'Stability module must not prepend private rules before Tailscale'
assert stability['ipv6'] is False, 'openclash-stability.conf must disable top-level ipv6'
assert stability['tcp-concurrent'] is True and stability['unified-delay'] is True and stability['sniffer']['enable'] is True
assert stability['sniffer']['skip-domain'] == SNIFFER_SKIP_DOMAINS

# Verify ClashMac travel-adaptive DNS fragment and 1-link complete profile.
cm_dns = load_yaml_unique((ROOT / 'dns' / 'clashmac-travel.yaml').read_text(), 'dns/clashmac-travel.yaml')
cm_profile = load_yaml_unique((ROOT / 'mihomo' / 'clashmac-travel.yaml').read_text(), 'mihomo/clashmac-travel.yaml')
for cm_cfg, cm_label in [(cm_dns, 'dns/clashmac-travel.yaml'), (cm_profile, 'mihomo/clashmac-travel.yaml')]:
    assert cm_cfg['ipv6'] is False, f'{cm_label} must disable top-level ipv6'
    assert cm_cfg['dns']['direct-nameserver'] == ['system'], f'{cm_label} must use system direct-nameserver for travel'
    assert cm_cfg['dns']['direct-nameserver-follow-policy'] is True
    assert cm_cfg['sniffer']['skip-domain'] == SNIFFER_SKIP_DOMAINS
    for cp_host in CAPTIVE_PORTAL_HOSTS:
        assert cm_cfg['dns']['nameserver-policy'][cp_host] == ['system'], f'{cm_label} captive portal must use system: {cp_host}'
    assert cm_cfg['dns']['fake-ip-filter'] == effective_fake_ip_filter(dns_override, ipv6_probes)
assert cm_profile['proxy-groups'] == c['proxy-groups'], 'mihomo/clashmac-travel.yaml proxy-groups out of sync with tower.yaml'
assert cm_profile['rules'] == extra + c['rules'], 'mihomo/clashmac-travel.yaml rules out of sync with tower.yaml + tello-udp.yaml'
for pname, pbody in cm_profile['rule-providers'].items():
    assert pbody['url'].startswith('https://fastly.jsdelivr.net/gh/'), f'clashmac-travel provider must use jsDelivr: {pname}'
    assert 'proxy' not in pbody, f'clashmac-travel provider must omit proxy to avoid cold-start deadlock: {pname}'

assert len(extra) == 2 and all(x.startswith('AND,') and x.endswith(',DIRECT') for x in extra)
assert dns_override['dns']['ipv6'] is False
for req_filter in [
    '+.pub.3gppnetwork.org', '+.uuyc.163.com', '+.uu.163.com', '+.ipip.net',
    '+.io.mi.com', '+.mijia.tech', '+.xiaomi.net', '+.ijai.com',
    'v6.ipinfo.io', 'ipv6.*.*', 'captive.apple.com', '+.push.apple.com',
] + ipv6_probes:
    assert req_filter in dns_override['dns']['fake-ip-filter'], f'Missing {req_filter} in dns/mihomo.yaml fake-ip-filter'
assert dns_override['dns']['respect-rules'] is True
# Never use 'system' (OpenWrt 127.0.0.1 dnsmasq loop) or DoH in direct-nameserver.
assert 'system' not in dns_override['dns']['direct-nameserver'], 'direct-nameserver must avoid system loop on OpenWrt'
assert not any(str(s).startswith('https://') for s in dns_override['dns']['direct-nameserver']), 'direct-nameserver must use stateless UDP IPs'
assert '223.5.5.5' in dns_override['dns']['direct-nameserver'] and '119.29.29.29' in dns_override['dns']['direct-nameserver']
# Static/Tailscale exports have no rule-providers; DNS policy must never rely on rule-set: or system loop.
assert not any(k.startswith('rule-set:') for k in dns_override['dns']['nameserver-policy']), 'nameserver-policy must not require rule-providers'
assert not any('system' in v for v in dns_override['dns']['nameserver-policy'].values()), 'nameserver-policy must avoid OpenWrt system DNS loop'
for explicit_key in [
    '+.baidu.com', '+.zhihu.com', '+.36kr.com', '+.caixin.com', '+.cdn-apple.com', '+.aaplimg.com',
    '+.cn', '+.pub.3gppnetwork.org', '+.ipip.net', '+.pingpongx.com',
    '+.goofish.com', '+.xhscdn.com', '+.douyinvod.com', '+.mi.com',
    '+.meituan.net', '+.360buyimg.com', '+.126.com',
]:
    assert explicit_key in dns_override['dns']['nameserver-policy'], f'Missing explicit DNS fallback {explicit_key}'

sr_mod = (ROOT / 'shadowrocket' / 'stability.sgmodule').read_text()
for req in [
    '#!name=', 'ipv6 = false', 'skip-proxy = %APPEND%', 'always-real-ip = %APPEND%',
    'captive.apple.com', '*.pub.3gppnetwork.org', '*.uuyc.163.com', '*.uu.163.com', '*.ipip.net',
    '*.io.mi.com', '*.mijia.tech', '*.xiaomi.net', '*.ijai.com',
] + [('*.' + p[2:] if p.startswith('+.') else p) for p in ipv6_probes]:
    assert req in sr_mod, f'Missing {req} in shadowrocket/stability.sgmodule'
assert '+.' not in sr_mod, 'Shadowrocket module must convert +. patterns to *.'

# Verify pre-compiled self-hosted QX native lists and snippet.
qx_rules_dir = ROOT / 'qx' / 'rules'
expected_lists = {'routing.list', 'ads.list', 'cn-direct.list'}
assert {p.name for p in qx_rules_dir.glob('*.list')} == expected_lists, 'qx/rules/*.list must contain only 3 bundled lists'

compiled_qx_lists = {}
for fname in sorted(expected_lists):
    list_path = qx_rules_dir / fname
    entries = []
    seen_list_keys = set()
    seen_ip_in_list = False
    for line_no, raw_line in enumerate(list_path.read_text().splitlines(), 1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith(('#', ';')):
            continue
        fields = [f.strip() for f in stripped.split(',')]
        assert len(fields) == 3, f'{fname}:{line_no} must have 3 fields (no no-resolve): {stripped}'
        rtype, val, pol = fields
        assert rtype in ('host', 'host-suffix', 'host-keyword', 'host-wildcard', 'ip-cidr', 'ip6-cidr', 'geoip'), (
            f'{fname}:{line_no} invalid rule type: {rtype}'
        )
        assert (rtype, val) not in seen_list_keys, f'Duplicate pattern {(rtype, val)} in {fname}:{line_no}'
        seen_list_keys.add((rtype, val))
        if fname == 'routing.list':
            assert rtype in ('host', 'host-suffix', 'host-wildcard'), f'Unexpected non-domain rule in routing.list: {stripped}'
            assert pol in ('direct', 'reject') or pol in EXPECTED_GROUPS, (
                f'routing.list:{line_no} invalid policy {pol!r}'
            )
        elif fname == 'ads.list':
            assert rtype in ('host', 'host-suffix', 'host-wildcard'), f'Unexpected non-domain rule in ads.list: {stripped}'
            assert pol == 'proxy', f'ads.list:{line_no} must use placeholder proxy: {pol}'
        elif fname == 'cn-direct.list':
            if rtype in ('ip-cidr', 'ip6-cidr', 'geoip'):
                seen_ip_in_list = True
            else:
                assert not seen_ip_in_list, f'cn-direct.list:{line_no} domain rule after IP/GEOIP: {stripped}'
            assert pol == 'direct', f'cn-direct.list:{line_no} must use lowercase direct: {pol}'
        entries.append((rtype, val, pol))
    compiled_qx_lists[fname] = entries

cn_lines_raw = (qx_rules_dir / 'cn-direct.list').read_text().splitlines()
assert cn_lines_raw[-1] == 'geoip, cn, direct'
assert cn_lines_raw[-1 - len(QX_LOCAL_PRIVATE_CIDRS):-1] == QX_LOCAL_PRIVATE_CIDRS

qx_lines = (ROOT / 'qx' / 'filter-remote-snippet.conf').read_text().splitlines()
qx_remote = [l for l in qx_lines if l.startswith('https://')]
expected_qx_remote = [
    f'{JSDELIVR_RAW}qx/rules/routing.list, tag=核心分流, update-interval=86400, opt-parser=false, enabled=true',
    f'{JSDELIVR_RAW}qx/rules/ads.list, tag=广告过滤, force-policy=🛑 广告过滤, update-interval=86400, opt-parser=false, enabled=true',
    f'{JSDELIVR_RAW}qx/rules/cn-direct.list, tag=国内直连, force-policy=direct, update-interval=86400, opt-parser=false, enabled=true',
]
assert qx_remote == expected_qx_remote, 'QX filter_remote must contain exact 3 self-hosted opt-parser=false lists'
for line in qx_remote:
    url = line.split(',', 1)[0].strip()
    assert url.startswith(f'{JSDELIVR_RAW}qx/rules/'), f'External filter_remote URL disallowed: {url}'
    assert '!' not in url, f'Special ! character disallowed in QX URL: {url}'
    assert 'opt-parser=false' in line

assert f'resource_parser_url = {KOP_XIAO_PARSER_URL}' in qx_lines
local_section = [l for l in qx_lines[qx_lines.index('[filter_local]') + 1:] if l and not l.startswith('#')]
assert local_section == [f'final, {G}'], 'QX [filter_local] must contain only final fallback'

# Simulate compiled native QX .list routing on all 597 test cases and verify parity with tower-qx.yaml.
qx_compiled_flat = (
    compiled_qx_lists['routing.list']
    + [(rt, val, ADS) for rt, val, _ in compiled_qx_lists['ads.list']]
    + compiled_qx_lists['cn-direct.list']
)


def route_qx_compiled(host, geoip_cn_ips=()):
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    for rtype, val, pol in qx_compiled_flat:
        if rtype == 'host':
            match = host == val
        elif rtype == 'host-suffix':
            match = host == val or host.endswith('.' + val)
        elif rtype == 'host-wildcard':
            pattern = '^' + re.escape(val).replace(r'\*', '.*').replace(r'\?', '.') + '$'
            match = re.match(pattern, host) is not None
        elif rtype in ('ip-cidr', 'ip6-cidr'):
            match = ip is not None and ip in ipaddress.ip_network(val)
        elif rtype == 'geoip' and val == 'cn':
            match = host in geoip_cn_ips or (ip is not None and any(ip in net for net in sets['cn-ip']))
        else:
            raise AssertionError(f'Unexpected rule type {rtype}')
        if match:
            return pol
    return G


for host, want in cases.items():
    want_qx = {'DIRECT': 'direct', 'REJECT': 'reject'}.get(want, want)
    got_qx = route_qx_compiled(host)
    assert got_qx == want_qx, ('QX compiled .list', host, got_qx, want_qx)
assert route_qx_compiled('223.5.5.5') == 'direct'
assert route_qx_compiled('1.1.1.1') == G
assert route_qx_compiled('unlisted-domestic-cdn.example', geoip_cn_ips={'unlisted-domestic-cdn.example'}) == 'direct'


def assert_valid_qx_exclusion_list(excl_str, source_label):
    entries = [e.strip() for e in excl_str.split(',') if e.strip()]
    assert entries, f'Empty dns_exclusion_list in {source_label}'
    for req in [
        '*.cmpassport.com',
        'captive.apple.com',
        '*.captive.apple.com',
        '*.pub.3gppnetwork.org',
        '*.wifi.t-mobile.com',
        '*.push.apple.com',
        '*.uuyc.163.com',
        '*.uu.163.com',
        '*.ipip.net',
        '*.io.mi.com',
        '*.mijia.tech',
        '*.xiaomi.net',
        '*.ijai.com',
    ] + [('*.' + p[2:] if p.startswith('+.') else p) for p in ipv6_probes]:
        assert req in entries, f'Missing {req} in {source_label}'
    for item in entries:
        assert '+.' not in item, f'Clash +. syntax disallowed in {source_label}: {item}'
        if '*' in item:
            assert item.startswith('*.') and '*' not in item[2:], (
                f'Unsupported wildcard pattern in QX dns_exclusion_list ({source_label}): {item}'
            )


qx_dns = (ROOT / 'qx' / 'dns-snippet.conf').read_text()
qx_dns_lines = [l.strip() for l in qx_dns.splitlines() if l.strip() and not l.strip().startswith('#')]
assert '[general]' in qx_dns_lines and '[dns]' in qx_dns_lines
excl_line = next(l for l in qx_dns_lines if l.replace(' ', '').startswith('dns_exclusion_list='))
assert qx_dns_lines.index('[general]') < qx_dns_lines.index(excl_line) < qx_dns_lines.index('[dns]')
assert 'domain-server=' not in qx_dns and 'no-system' not in qx_dns_lines
assert not any(l.startswith('doh-server') for l in qx_dns_lines)
assert_valid_qx_exclusion_list(excl_line.split('=', 1)[1], 'qx/dns-snippet.conf')
for req in ['no-ipv6', 'server = 223.5.5.5', 'server = 119.29.29.29', 'server = /*.cn/223.5.5.5', 'server = /captive.apple.com/system']:
    assert req in qx_dns, f'Missing {req} in qx/dns-snippet.conf'

# Verify 1-link complete QX profile qx/profile.conf stays synchronized.
qx_profile_path = ROOT / 'qx' / 'profile.conf'
assert qx_profile_path.exists(), 'Missing qx/profile.conf'
qx_sections = {}
qx_section_raw_lines = {}
current_section = None
for raw_line in qx_profile_path.read_text().splitlines():
    stripped = raw_line.strip()
    if not stripped:
        continue
    if stripped.startswith('[') and stripped.endswith(']'):
        current_section = stripped[1:-1]
        qx_sections.setdefault(current_section, [])
        qx_section_raw_lines.setdefault(current_section, [])
    else:
        if current_section is None:
            assert stripped.startswith('#'), f'Line outside section in qx/profile.conf: {stripped}'
            continue
        qx_section_raw_lines[current_section].append(stripped)
        if not stripped.startswith(('#', ';')):
            qx_sections[current_section].append(stripped)

expected_qx_sections = [
    'general',
    'dns',
    'policy',
    'server_remote',
    'filter_remote',
    'rewrite_remote',
    'server_local',
    'filter_local',
    'rewrite_local',
    'task_local',
    'http_backend',
    'mitm',
]
assert list(qx_sections.keys()) == expected_qx_sections, (
    f'qx/profile.conf sections mismatch: {list(qx_sections.keys())}'
)
for sec in expected_qx_sections:
    assert qx_section_raw_lines[sec], f'Section [{sec}] in qx/profile.conf must not be completely empty'

gen_kv = {}
for line in qx_sections['general']:
    assert '=' in line, f'Invalid [general] line in qx/profile.conf: {line}'
    k, v = [part.strip() for part in line.split('=', 1)]
    gen_kv[k] = v

assert gen_kv.get('server_check_url') == 'http://www.gstatic.com/generate_204'
assert gen_kv.get('server_check_timeout') == '3000'
assert gen_kv.get('resource_parser_url') == KOP_XIAO_PARSER_URL
assert gen_kv.get('fallback_udp_policy') == 'reject'
assert gen_kv.get('excluded_routes') == '192.168.0.0/16, 172.16.0.0/12, 100.64.0.0/10, 10.0.0.0/8'
assert gen_kv.get('icmp_auto_reply') == 'true'
assert_valid_qx_exclusion_list(gen_kv.get('dns_exclusion_list', ''), 'qx/profile.conf')

dns_sec = qx_sections['dns']
for req in ['no-ipv6', 'server = 223.5.5.5', 'server = 119.29.29.29', 'server = /*.cn/223.5.5.5', 'server = /captive.apple.com/system']:
    assert req in dns_sec, f'Missing {req} in qx/profile.conf [dns]'
assert 'no-system' not in dns_sec
assert not any(l.startswith(('doh-server', 'domain-server')) for l in dns_sec)

policy_sec = qx_sections['policy']
expected_regex_groups = [
    '🌐 出口-默认',
    '🇭🇰 出口-香港',
    '🇺🇸 出口-美国',
    '🇸🇬 出口-新加坡',
    '🏦 出口-金融',
    '🪙 出口-Crypto',
    '🤖 出口-AI',
]
assert len(policy_sec) == len(expected_regex_groups) + len(EXPECTED_GROUPS), (
    f'qx/profile.conf [policy] count mismatch: {len(policy_sec)}'
)
defined_policies = set()
business_defaults = {}
for line in policy_sec:
    assert line.startswith('static = '), f'Expected static = in [policy]: {line}'
    parts = [p.strip() for p in line[len('static = '):].split(',')]
    name, candidates = parts[0], parts[1:]
    assert name not in defined_policies, f'Duplicate QX policy group: {name}'
    if any('server-tag-regex=' in c_item for c_item in candidates):
        # Pure regex node-selector group: must never mix explicit policies with server-tag-regex=.
        assert candidates == ['server-tag-regex=.+'], f'Mixed regex/explicit policy forbidden in QX: {line}'
        assert name in expected_regex_groups, f'Unexpected regex policy group: {name}'
    else:
        assert candidates, f'Empty candidates for QX policy {name}'
        for cand in candidates:
            assert cand in ('direct', 'reject') or cand in defined_policies, (
                f'Forward/unknown policy reference {cand!r} in {name!r} (must be direct/reject or declared earlier)'
            )
        business_defaults[name] = candidates[0]
    defined_policies.add(name)

assert set(business_defaults) == EXPECTED_GROUPS, 'qx/profile.conf business policy set mismatch'
expected_business_first = {
    G: '🌐 出口-默认',
    APPLE: 'direct',
    CN: 'direct',
    HK: '🇭🇰 出口-香港',
    US: '🇺🇸 出口-美国',
    SG: '🇸🇬 出口-新加坡',
    F: '🏦 出口-金融',
    HK_SVC: '🇭🇰 出口-香港',
    US_SVC: '🇺🇸 出口-美国',
    BK: '🇭🇰 出口-香港',
    BU: '🇺🇸 出口-美国',
    BS: '🇸🇬 出口-新加坡',
    FT: BK,
    WB: BK,
    TG: BK,
    C: '🪙 出口-Crypto',
    A: '🤖 出口-AI',
    ADS: 'reject',
}
for name, first in business_defaults.items():
    assert first == expected_business_first[name], f'{name} default mismatch in qx/profile.conf: {first}'
    if name != G:
        assert first != G, f'{name} must never default to {G} (would leak when abroad)'


def qx_leaf(name, override=None):
    override = override or {}
    if name in ('direct', 'reject') or name in expected_regex_groups:
        return name
    nxt = override.get(name, business_defaults[name])
    return qx_leaf(nxt, override)


for isolated in [F, C, A, HK_SVC, US_SVC, HK, US, SG, BK, BU, BS, FT, WB, TG]:
    assert qx_leaf(isolated, {G: 'direct'}).endswith(tuple(expected_regex_groups)), (
        f'{isolated} leaked when {G} switched to direct in travel mode'
    )

expected_qx_profile_remote = list(qx_remote)
assert qx_sections['filter_remote'] == expected_qx_profile_remote, 'qx/profile.conf [filter_remote] out of sync with snippet'
for line in qx_sections['filter_remote']:
    fp_parts = [p.strip()[len('force-policy='):] for p in line.split(',') if p.strip().startswith('force-policy=')]
    for fp in fp_parts:
        assert fp in ('direct', 'reject') or fp in defined_policies, f'Invalid force-policy={fp!r} in qx/profile.conf'
assert qx_sections['filter_local'] == [f'final, {G}'], 'qx/profile.conf [filter_local] must contain only final fallback'
assert any(
    l.startswith(f'event-interaction {JSDELIVR_RAW}qx/exit-check.js') and 'enabled=true' in l
    for l in qx_sections['task_local']
), 'Missing enabled=true exit-check.js in qx/profile.conf [task_local]'

# Verify qx/profile-cn.conf stays 1:1 synchronized as a compatible alias of qx/profile.conf.
qx_cn_path = ROOT / 'qx' / 'profile-cn.conf'
assert qx_cn_path.exists(), 'Missing qx/profile-cn.conf'
profile_body = qx_profile_path.read_text().splitlines()[1:]
profile_cn_body = qx_cn_path.read_text().splitlines()[1:]
assert profile_cn_body == profile_body, (
    'qx/profile-cn.conf out of sync with qx/profile.conf'
)

assert 'microsoft' not in c['rule-providers'] and 'personal-apple-news' not in c['rule-providers']

if args.mihomo_bin:
    with tempfile.TemporaryDirectory(prefix='public-rules-test-') as tmp:
        d = Path(tmp)
        geodata_candidates = []
        if os.environ.get('MIHOMO_GEODATA_DIR'):
            geodata_candidates.append(Path(os.environ['MIHOMO_GEODATA_DIR']))
        geodata_candidates.append(Path.home() / 'Library' / 'Application Support' / 'ClashMac' / 'work')
        for gdir in geodata_candidates:
            if not gdir.is_dir():
                continue
            for gf in ('GeoSite.dat', 'GeoIP.dat', 'Country.mmdb'):
                src = gdir / gf
                dest = d / gf
                if src.is_file() and not dest.exists():
                    shutil.copy2(src, dest)
        for name, provider, data, payload in loaded:
            dest = d / provider['path']
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)

        synthetic_proxies = [
            {'name': n, 'type': 'ss', 'server': '203.0.113.10', 'port': 443, 'cipher': 'aes-128-gcm', 'password': 'validation-only'}
            for n in ['node-a', 'node-b']
        ]

        # 1. tower.yaml
        cfg_tower = dict(c)
        cfg_tower['proxies'] = synthetic_proxies
        cfg_tower['mixed-port'] = 7890
        p1 = d / 'tower.yaml'
        p1.write_text(yaml.safe_dump(cfg_tower, allow_unicode=True, sort_keys=False))
        subprocess.run([args.mihomo_bin, '-t', '-d', tmp, '-f', str(p1)], check=True)

        # 2. tower-qx.yaml
        cfg_qx = dict(cqx)
        cfg_qx['proxies'] = synthetic_proxies
        cfg_qx['mixed-port'] = 7890
        p2 = d / 'tower-qx.yaml'
        p2.write_text(yaml.safe_dump(cfg_qx, allow_unicode=True, sort_keys=False))
        subprocess.run([args.mihomo_bin, '-t', '-d', tmp, '-f', str(p2)], check=True)

        # 3. tower.yaml merged with full openclash-stability.conf [YAML]
        cfg_oc = dict(c)
        cfg_oc['proxies'] = synthetic_proxies
        cfg_oc['mixed-port'] = 7890
        for key, val in stability.items():
            if key == '+rules':
                cfg_oc['rules'] = list(val) + list(cfg_oc['rules'])
            elif key == 'dns':
                merged_dns = dict(cfg_oc['dns'])
                merged_dns.update(val)
                cfg_oc['dns'] = merged_dns
            else:
                cfg_oc[key] = val
        p3 = d / 'openclash-merged.yaml'
        p3.write_text(yaml.safe_dump(cfg_oc, allow_unicode=True, sort_keys=False))
        subprocess.run([args.mihomo_bin, '-t', '-d', tmp, '-f', str(p3)], check=True)

        # 4. mihomo/clashmac-travel.yaml (zero-node raw profile before mounting providers)
        p4 = d / 'clashmac-travel.yaml'
        p4.write_text((ROOT / 'mihomo' / 'clashmac-travel.yaml').read_text())
        subprocess.run([args.mihomo_bin, '-t', '-d', tmp, '-f', str(p4)], check=True)

print(
    f'PASS: {len(groups)} provider-independent groups, {len(loaded)} rule sets '
    f'(full CN={len(sets["cn"][0])+len(sets["cn"][1])}, mobile CN={cn_light_count}), '
    f'{len(cases)} routing cases, mainland & travel modes, QX native lists, synthetic nodes only.'
)

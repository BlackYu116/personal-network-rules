#!/usr/bin/env python3
"""Purge jsDelivr CDN edge caches for @main artifacts after push/sync."""
import argparse
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PURGE_BASE = 'https://purge.jsdelivr.net/gh/BlackYu116/personal-network-rules@main/'

PURGE_PATHS = [
    'tower.yaml',
    'tower-qx.yaml',
    'mihomo/openclash-stability.conf',
    'mihomo/openclash-ruleset.conf',
    'mihomo/clashmac-travel.yaml',
    'mihomo/tello-udp.yaml',
    'dns/mihomo.yaml',
    'dns/clashmac-travel.yaml',
    'shadowrocket/stability.sgmodule',
    'qx/profile.conf',
    'qx/profile-cn.conf',
    'qx/filter-remote-snippet.conf',
    'qx/dns-snippet.conf',
    'qx/exit-check.js',
    'qx/resource-parser.js',
    'qx/rules/routing.list',
    'qx/rules/ads.list',
    'qx/rules/cn-direct.list',
]


def purge_one(rel_path, attempts=3):
    url = PURGE_BASE + rel_path
    last_err = None
    for idx in range(attempts):
        try:
            req = urllib.request.Request(
                url,
                headers={'User-Agent': 'personal-network-rules-purge'},
                method='GET',
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                status = resp.status
                body = resp.read(4096).decode('utf-8', 'ignore').replace('\n', ' ')
                return True, f'{status} {body[:120]}'
        except Exception as exc:
            last_err = exc
            if idx + 1 < attempts:
                time.sleep(0.5 * (idx + 1))
    return False, str(last_err)


def main():
    parser = argparse.ArgumentParser(description='Purge jsDelivr @main CDN caches.')
    parser.add_argument('--dry-run', action='store_true', help='Verify all purge paths exist locally.')
    parser.add_argument('--strict', action='store_true', help='Exit non-zero if any purge request fails.')
    args = parser.parse_args()

    missing = [p for p in PURGE_PATHS if not (ROOT / p).is_file()]
    assert not missing, f'Missing purge target files: {missing}'

    if args.dry_run:
        print(f'PASS: {len(PURGE_PATHS)} jsDelivr purge paths exist locally.')
        return

    failures = []
    for rel_path in PURGE_PATHS:
        ok, detail = purge_one(rel_path)
        if ok:
            print(f'PURGED {rel_path}: {detail}')
        else:
            print(f'::warning::Failed to purge {rel_path}: {detail}')
            failures.append(rel_path)

    if failures and args.strict:
        sys.exit(1)


if __name__ == '__main__':
    main()

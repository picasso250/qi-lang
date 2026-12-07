#!/usr/bin/env python3
"""Validate machine-readable build time and binary size measurements.

Numbers are observations, not pass/fail limits: platform and machine differ.
"""
from __future__ import annotations
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    record = ROOT / 'build' / 'metrics' / 'bootstrap.json'
    data = json.loads(record.read_text('utf8'))
    assert data['schema'] == 4 and data['fixed_point'] in (None, True)
    assert data['phase_count'] == len(data['frozen_stages']) + (3 if data['fixed_point'] else 2) and data['total_seconds'] > 0
    assert data.get('mode') in ('cold', 'reused_frozen_bridge')
    stages = data['stages']
    frozen = data['frozen_stages']
    assert frozen == ['seed', 'stage1', *(f'bridge_{i+1}' for i in range(len(data['bridge_commits'])))]
    expected = set(frozen) | {'stage2_gen1', 'stage2_gen2', 'stage2_final'}
    if data['fixed_point'] is True:
        expected.add('stage2_gen3')
    assert set(stages) == expected
    for key, value in stages.items():
        path = ROOT / value['binary']
        actual = path.read_bytes()
        assert value['bytes'] == len(actual) > 0, key
        assert hashlib.sha256(actual).hexdigest() == value['sha256'], key
        if value.get('cached', False):
            assert key in frozen and value['seconds'] is None, key
        elif key != 'stage2_final':
            assert value['seconds'] > 0 and value['seconds'] <= data['total_seconds'], key
    assert all(stages[k]['cached'] for k in frozen) == data['reused_stage1']
    published = 'stage2_gen2'
    assert stages[published]['sha256'] == stages['stage2_final']['sha256']
    assert stages[published]['bytes'] == stages['stage2_final']['bytes']
    if data['fixed_point'] is True:
        assert stages['stage2_gen2']['sha256'] == stages['stage2_gen3']['sha256']
    # Plain and verified builds publish Gen 2; verification checks Gen 3.
    # Do not report an unverified ordinary build as having passed the fixed point.
    # Cache reuse is the verified default; tampered or mismatched
    # binaries / input fingerprints must never count as cache hits.
    sys.path.insert(0, str(ROOT))
    from build import stage1_cache_key, frozen_stage1_cached
    seed = ROOT / stages['seed']['binary']
    stage1 = ROOT / stages['stage1']['binary']
    snapshots = tuple(ROOT / stages[k]['binary'] for k in frozen[2:])
    key = stage1_cache_key()
    assert frozen_stage1_cached(seed, stage1, key, snapshots)
    assert not frozen_stage1_cached(seed, stage1, key + '-changed', snapshots)
    with tempfile.TemporaryDirectory(dir=ROOT / 'build', prefix='qi-cache-test-',
                                     ignore_cleanup_errors=True) as td:
        modified = Path(td) / 'seed.exe'
        shutil.copyfile(seed, modified)
        with modified.open('ab') as stream:
            stream.write(b'X')
        assert not frozen_stage1_cached(modified, stage1, key, snapshots)
        if snapshots:
            assert not frozen_stage1_cached(seed, stage1, key, (*snapshots[:-1], modified))
    proof = 'fixed point verified' if data['fixed_point'] else 'fixed point not requested'
    print(f'PASS build metrics: real stage sizes/hashes, {proof}; stale or tampered cache refused')


if __name__ == '__main__':
    main()

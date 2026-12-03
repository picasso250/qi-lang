#!/usr/bin/env python3
"""Validate machine-readable build time and binary size measurements.

Numbers are observations, not pass/fail limits: platform and machine differ.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    record = ROOT / 'build' / 'metrics' / 'bootstrap.json'
    data = json.loads(record.read_text('utf8'))
    assert data['schema'] == 1 and data['fixed_point'] is True
    assert data['phase_count'] == 4 and data['total_seconds'] > 0
    stages = data['stages']
    assert set(stages) == {'seed', 'stage1', 'stage2_gen1', 'stage2_gen2', 'stage2_final'}
    for key, value in stages.items():
        path = ROOT / value['binary']
        actual = path.read_bytes()
        assert value['bytes'] == len(actual) > 0, key
        assert hashlib.sha256(actual).hexdigest() == value['sha256'], key
        if key != 'stage2_final':
            assert value['seconds'] > 0 and value['seconds'] <= data['total_seconds'], key
    assert stages['stage2_gen1']['sha256'] == stages['stage2_gen2']['sha256'] == stages['stage2_final']['sha256']
    assert stages['stage2_gen1']['bytes'] == stages['stage2_gen2']['bytes'] == stages['stage2_final']['bytes']
    print('PASS bootstrap metrics: measured time + exact binary size/hash for all stages; verified fixed point')


if __name__ == '__main__':
    main()

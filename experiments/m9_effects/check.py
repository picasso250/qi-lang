#!/usr/bin/env python3
"""Experimental effect-interface inspection and type-match validation.

No changes to Qi import syntax or to the official qi check --error-format=json.
This is a separate prototype command using existing imports and optional
prebuilt interfaces to validate a consumer without reading producer bodies.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from lower import inspect_functions, UnsupportedSyntax
from typed_match import extract_effect_manifest, process_typed_matches, format_issues


def check(source: str, imported: dict | None = None):
    try:
        errors, _ = inspect_functions(source.splitlines())
    except UnsupportedSyntax as exc:
        if 'no top-level !T functions' not in str(exc):
            raise
        errors = {}
    _, issues = process_typed_matches(source, errors, external=imported)
    return errors, issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--module', default='app')
    parser.add_argument('--import-interface', type=Path)
    parser.add_argument('--emit-interface', type=Path)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    source = args.source.read_text(encoding='utf8')
    imported = (json.loads(args.import_interface.read_text(encoding='utf8'))
                if args.import_interface else None)
    try:
        effects, issues = check(source, imported)
    except UnsupportedSyntax as exc:
        print(json.dumps([{'code': 'M9205', 'message': str(exc)}]) if args.json
              else f'error[M9205]: {exc}')
        return 1
    if issues:
        print(format_issues(issues, json_output=args.json))
        return 1
    if args.emit_interface:
        manifest = extract_effect_manifest(args.module, effects, source)
        args.emit_interface.parent.mkdir(parents=True, exist_ok=True)
        args.emit_interface.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10),
            encoding='utf8')
    print('[]' if args.json else 'OK: experimental effect matches exhaustive')
    return 0


if __name__ == '__main__':
    sys.exit(main())

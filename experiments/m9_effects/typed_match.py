"""M9.2 typed error-arm prototype: check and lower exact error matches.

Not Qi grammar! This deliberately recognizes only simple single-line match arms,
with one result-producing direct call or a preceding let assignment. We use
fully qualified stable *error types* in source; generated internal union names
never need to appear in source-level handler patterns.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Mapping

IMPORT = re.compile(r'^\s*import "([^"\n]+)"(?: as ([A-Za-z_]\w*))?\s*$')
LET = re.compile(r'^\s*let ([A-Za-z_]\w*) = ((?:[A-Za-z_]\w*\.)?[A-Za-z_]\w*)\([^\n]*\)\s*$')
MATCH = re.compile(r'^(\s*)match (.+) \{\s*$')
ARM = re.compile(r'^\s*(ok\((\w+|_)\)|err\((\w+): ([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)\))\s*=>\s*(\S.*)\s*$')
ORIGINS = ('Fs', 'Net', 'Local')
TYPES = {'Fs': 'fs.Error', 'Net': 'net.Error', 'Local': 'LocalError'}
# Local `LocalError` belongs to this package; external modules qualify it.


@dataclass(frozen=True)
class Diagnostic:
    code: str
    line: int
    message: str
    function: str
    missing: tuple[str, ...] = ()
    suggested_imports: tuple[str, ...] = ()

    def as_json(self) -> dict:
        return {
            'code': self.code, 'line': self.line,
            'message': self.message, 'function': self.function,
            'missing_error_types': list(self.missing),
            'suggested_imports': list(self.suggested_imports),
        }


class MatchError(ValueError):
    def __init__(self, issues: list[Diagnostic]):
        self.issues = issues
        super().__init__('\n'.join(f'{e.code} line {e.line}: {e.message}' for e in issues))


def aliases_from_source(lines: list[str]) -> dict[str, str]:
    imports = {}
    for line in lines:
        m = IMPORT.fullmatch(line)
        if m:
            path, override = m.groups()
            alias = override or path.rsplit('/', 1)[-1]
            imports[alias] = path
    return imports


def same_module_import(path: str, name: str) -> bool:
    # Prototype-only module identity check. Real code must use resolved package
    # IDs, not a filename-suffix heuristic.
    return path == name or path.endswith('/' + name)


def matching_alias(imports: Mapping[str, str], origin: str) -> str | None:
    for alias, path in imports.items():
        if origin == 'Fs' and path == 'std/fs':
            return alias
        if origin == 'Net' and (path == 'net' or path.endswith('/net')):
            return alias
    return None


def expected_types(origins: set[str], *, module_prefix: str = '',
                   imports: Mapping[str, str] | None = None) -> dict[str, str]:
    imports = imports or {}
    result = {}
    for origin in ORIGINS:
        if origin not in origins:
            continue
        if origin == 'Local':
            name = f'{module_prefix}.LocalError' if module_prefix else 'LocalError'
        else:
            alias = matching_alias(imports, origin) or origin.lower()
            name = f'{alias}.Error'
        result[name] = origin
    return result


def extract_effect_manifest(module: str, errors: Mapping[str, set[str]],
                            source: str) -> dict:
    """Experimental *interface metadata*, not the Qi compiler JSON format."""
    imports = aliases_from_source(source.splitlines())
    return {
        'format': 'qi.m9.effect-prototype.v1',
        'module': module,
        'imports': imports,
        'functions': {
            name: {
                'error_types': [
                    f'{module}.LocalError' if origin == 'Local' else TYPES[origin]
                    for origin in ORIGINS if origin in origins
                ],
                'internal_error_union': f'M9EffectError_{name}',
            }
            for name, origins in sorted(errors.items())
        },
    }


def origin_for_type(type_name: str, error_types: Mapping[str, str]) -> str | None:
    return error_types.get(type_name)


def import_for(type_name: str, manifest: dict | None = None) -> str | None:
    if type_name == 'fs.Error':
        return 'import "std/fs"'
    if type_name == 'net.Error':
        # `std/net` does not exist in the M9.2 branch. A caller must import
        # the actual net source path appropriate to its own location.
        return 'import "<path-to-lib/net>"'
    if manifest and type_name == manifest['module'] + '.LocalError':
        return 'import "' + manifest['module'] + '"'
    return None


def find_matches(lines: list[str]) -> list[tuple[int, int, str, list[tuple[int, re.Match[str]]]]]:
    """Recognize flat result match blocks with single-line arms only.

    Unknown nested blocks containing typed arms fail explicitly rather than
    silently emitting invalid source or inventing a binding.
    """
    result = []
    idx = 0
    while idx < len(lines):
        start = MATCH.fullmatch(lines[idx])
        if not start:
            idx += 1
            continue
        level = len(start.group(1))
        arms = []
        end = idx + 1
        while end < len(lines):
            line = lines[end]
            if line.strip() == '}' and len(line) - len(line.lstrip()) == level:
                break
            match = ARM.fullmatch(line)
            if match and len(line) - len(line.lstrip()) == level + 4:
                arms.append((end, match))
            end += 1
        # Collect simple result-shaped matches even when not a single typed
        # error arm has been written. The caller can then diagnose an omitted
        # handler for a known !T function (rather than silently ignoring it).
        # Ordinary Qi result/option matches outside the effect prototype stay
        # untouched; the caller checks the origin before validating the arms.
        if end < len(lines):
            result.append((idx, end, start.group(2), arms))
            idx = end + 1
        else:
            idx += 1
    return result


def process_typed_matches(source: str, errors: Mapping[str, set[str]],
                          *, external: dict | None = None,
                          lower: bool = False) -> tuple[str, list[Diagnostic]]:
    lines = source.splitlines()
    imports = aliases_from_source(lines)
    edits: list[tuple[int, int, list[str]]] = []
    issues: list[Diagnostic] = []
    try:
        matches = find_matches(lines)
    except MatchError as exc:
        return source, exc.issues
    for start, end, expression, arms in matches:
        # The prototype supports one local function scope per match. Never use
        # a later assignment (or a binding from a previous top-level function).
        fn_begins = [i for i in range(start + 1)
                     if re.match(r'^\s*(?:pub )?fun [A-Za-z_]\w*\(', lines[i])]
        scope_start = fn_begins[-1] if fn_begins else 0
        names: dict[str, str] = {}
        for line in lines[scope_start:start]:
            m = LET.fullmatch(line)
            if m:
                names[m.group(1)] = m.group(2)
        expression = expression.strip()
        called = names.get(expression)
        if not called:
            call = re.fullmatch(r'([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)\([^\n]*\)', expression)
            called = call.group(1) if call else ''
        if not called:
            issues.append(Diagnostic('M9203', start + 1,
                  'cannot identify result-producing function', expression))
            continue
        pkg, _, function = called.rpartition('.')
        has_typed = any(m.group(4) is not None for _, m in arms)
        # No typed arm and no known effect function? This is an ordinary Qi
        # match, and the experiment should not reinterpret its semantics.
        known_local = not pkg and called in errors
        known_external = (bool(pkg) and external is not None
                          and same_module_import(imports.get(pkg, ''), external.get('module', ''))
                          and function in external.get('functions', {}))
        if not has_typed and not (known_local or known_external):
            continue
        if end - start - 1 != len(arms):
            issues.append(Diagnostic('M9205', start + 1,
                'effect result match must contain simple, typed one-line arms', called))
            continue
        if pkg:
            if external is None or not same_module_import(imports.get(pkg, ''), external.get('module', '')):
                issues.append(Diagnostic('M9203', start + 1,
                      f'no imported effect manifest for {called}', called))
                continue
            known = external.get('functions', {}).get(function)
            if not known:
                issues.append(Diagnostic('M9203', start + 1,
                      f'function {called} missing from imported effect manifest', called))
                continue
            recognized = {f"{external['module']}.LocalError", 'fs.Error', 'net.Error'}
            unrecognized = sorted(set(known['error_types']) - recognized)
            if unrecognized:
                issues.append(Diagnostic('M9206', start + 1,
                      'unsupported imported error types: ' + ', '.join(unrecognized),
                      called, missing=tuple(unrecognized)))
                continue
            expected = expected_types({
                origin for typ in known['error_types'] for origin in ORIGINS
                if typ == (f"{external['module']}.LocalError" if origin == 'Local' else TYPES[origin])
            }, module_prefix=pkg, imports=imports)
            internal_union = f'{pkg}.M9EffectError_{function}'
        else:
            if function not in errors and called not in errors:
                issues.append(Diagnostic('M9203', start + 1,
                      f'unknown local effect function {called}', called))
                continue
            local_fn = called if called in errors else function
            expected = expected_types(errors[local_fn], imports=imports)
            internal_union = f'M9EffectError_{local_fn}'
        reverse = {type_name: origin for type_name, origin in expected.items()}
        ok_arm = None
        typed = []
        seen = set()
        for line_no, match in arms:
            if match.group(2) is not None:
                if ok_arm is not None:
                    issues.append(Diagnostic('M9204', line_no + 1,
                         'duplicate ok arm', called))
                ok_arm = lines[line_no].strip()
                continue
            bound, type_name, action = match.group(3), match.group(4), match.group(5)
            if type_name not in reverse:
                issues.append(Diagnostic('M9204', line_no + 1,
                      f'error type {type_name} not returned by {called}', called))
                continue
            if type_name in seen:
                issues.append(Diagnostic('M9204', line_no + 1,
                      f'duplicate handler for {type_name}', called))
                continue
            seen.add(type_name)
            qualifier = type_name.split('.', 1)
            valid_import = True
            if len(qualifier) == 2:
                alias, _ = qualifier
                imported = imports.get(alias, '')
                origin = reverse[type_name]
                if origin == 'Fs':
                    valid_import = imported == 'std/fs'
                elif origin == 'Net':
                    valid_import = imported == 'net' or imported.endswith('/net')
                elif pkg and origin == 'Local':
                    valid_import = same_module_import(imported, external['module'])
            if not valid_import:
                proposal = import_for(TYPES.get(reverse[type_name], type_name), external)
                issues.append(Diagnostic('M9202', line_no + 1,
                      f'type {type_name} requires an import of its declaring package', called,
                      suggested_imports=(proposal,) if proposal else ()))
            typed.append((reverse[type_name], bound, action))
        missing = sorted(set(expected) - seen)
        if missing:
            needed = tuple(import_for(t, external) for t in missing)
            issues.append(Diagnostic('M9201', start + 1,
                  f'non-exhaustive match on {called}: missing {", ".join(missing)}',
                  called, missing=tuple(missing),
                  suggested_imports=tuple(x for x in needed if x)))
        if ok_arm is None:
            issues.append(Diagnostic('M9204', start + 1,
                  'typed result match requires an ok arm', called))
        if not lower:
            continue
        if any(issue.line >= start + 1 and issue.line <= end + 1 for issue in issues):
            continue
        indent = lines[start][:len(lines[start]) - len(lines[start].lstrip())]
        scoped_name = f'__m9_error_{start + 1}'
        new = [lines[start], f'{indent}    {ok_arm}',
               f'{indent}    err({scoped_name}) => {{',
               f'{indent}        match {scoped_name} {{']
        for origin, bound, action in typed:
            new.append(f'{indent}            {internal_union}.{origin}({bound}) => {action}')
        new.extend([f'{indent}        }}', f'{indent}    }}', lines[end]])
        edits.append((start, end, new))
    if issues:
        return source, issues
    for start, end, replacement in reversed(edits):
        lines[start:end + 1] = replacement
    return '\n'.join(lines) + ('\n' if source.endswith('\n') else ''), []


def format_issues(issues: list[Diagnostic], *, json_output: bool = False) -> str:
    if json_output:
        return json.dumps([i.as_json() for i in issues], indent=2, ensure_ascii=False)
    return '\n'.join(f'error[{i.code}] line {i.line}: {i.message}' +
                     (f' (suggest: {", ".join(i.suggested_imports)})' if i.suggested_imports else '')
                     for i in issues)

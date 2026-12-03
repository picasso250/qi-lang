#!/usr/bin/env python3
"""Restricted M9.2 !T elaborator with per-function CLOSED error unions.

This is an external PoC, NOT a Qi syntax/compiler change. It understands just
top-level named functions, let-binding ? on known direct calls and local fail().
It rejects unknown sources and does not claim general Qi AST/type inference.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

# These identities are validated against current real Qi library signatures.
# Discovering arbitrary imported return types is a separate compiler task.
KNOWN_CALLS = {
    "fs.write": ("Fs", "fs.Error"),
    "net.connect": ("Net", "net.Error"),
}
ERROR_TYPES = {name: typ for name, typ in KNOWN_CALLS.values()}
ERROR_TYPES["Local"] = "LocalError"

LOCAL_FAIL = re.compile(r"^(\s*)ret fail\((LocalError\.[A-Za-z_]\w*)\)\s*$")
LET_TRY = re.compile(r"^(\s*)let ([A-Za-z_]\w*) = (.+)\?\s*$")
RET = re.compile(r"^(\s*)ret (.+?)\s*$")
FUN_EFFECT = re.compile(r"^(\s*)fun ([A-Za-z_]\w*)\(([^{}\n]*)\): !([A-Za-z_]\w*) \{\s*$")
CALL = re.compile(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)\s*\(.*\)")


class UnsupportedSyntax(ValueError):
    pass


def get_callee(call: str, line_no: int) -> str:
    match = CALL.fullmatch(call)
    if not match:
        raise UnsupportedSyntax(f"line {line_no}: only direct named calls may use '?'")
    return match.group(1)


def inspect_functions(lines: list[str]) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Infer exact direct effect origins and static dependency edges."""
    names = [m.group(2) for line in lines if (m := FUN_EFFECT.fullmatch(line))]
    if not names:
        raise UnsupportedSyntax("no top-level !T functions found")
    if len(set(names)) != len(names):
        raise UnsupportedSyntax("duplicate !T function name")

    direct = {name: set() for name in names}
    edges = {name: set() for name in names}
    active = ""
    depth = 0
    for line_no, line in enumerate(lines, 1):
        header = FUN_EFFECT.fullmatch(line)
        if header:
            if active:
                raise UnsupportedSyntax("nested !T functions not supported")
            active = header.group(2)
            depth = 1
            continue
        if not active:
            if ": !" in line and line.lstrip().startswith("fun "):
                raise UnsupportedSyntax(f"line {line_no}: unsupported !T declaration")
            continue
        call_try = LET_TRY.fullmatch(line)
        local_fail = LOCAL_FAIL.fullmatch(line)
        ret = RET.fullmatch(line)
        if call_try:
            callee = get_callee(call_try.group(3), line_no)
            if callee in KNOWN_CALLS:
                direct[active].add(KNOWN_CALLS[callee][0])
            elif callee in direct:
                edges[active].add(callee)
            else:
                raise UnsupportedSyntax(f"line {line_no}: unknown effect source {callee!r}")
        elif local_fail:
            direct[active].add("Local")
        elif ret:
            value = ret.group(2)
            if value.startswith(("ok(", "err(", "fail(")) or value.endswith("?"):
                raise UnsupportedSyntax(f"line {line_no}: ambiguous explicit result return")
        elif ("?" in line or "fail(" in line) and not line.lstrip().startswith("#"):
            raise UnsupportedSyntax(f"line {line_no}: unsupported ?/fail position")

        # Deliberately restricted to sources with no braces inside literals.
        depth += line.count("{") - line.count("}")
        if depth < 0:
            raise UnsupportedSyntax(f"line {line_no}: unbalanced closing brace")
        if depth == 0:
            active = ""
    if active:
        raise UnsupportedSyntax("unterminated !T function")

    # Least fixed point on static call graph: each function gets the precise
    # transitive set of error sources reachable from its own body.
    errors = {name: set(origins) for name, origins in direct.items()}
    changed = True
    while changed:
        changed = False
        for caller, children in edges.items():
            old = len(errors[caller])
            for child in children:
                errors[caller].update(errors[child])
            if len(errors[caller]) != old:
                changed = True
    for name, origins in errors.items():
        if not origins:
            raise UnsupportedSyntax(f"{name}: empty inferred error set; use ordinary T")
    return errors, edges


def lower(source: str) -> str:
    lines = source.splitlines()
    errors, edges = inspect_functions(lines)
    union_name = lambda name: f"M9EffectError_{name}"
    ordered = ("Fs", "Net", "Local")
    members = sorted(errors.keys())

    # One closed sum type per function; branches contain only reachable errors.
    declarations: list[str] = []
    for name in members:
        declarations.append(f"enum {union_name(name)} {{")
        declarations += [
            f"    {origin}({ERROR_TYPES[origin]})"
            for origin in ordered if origin in errors[name]
        ]
        declarations.extend(["}", ""])

    # Adapt one function's narrower error union to its caller's union.
    # This is the actual complexity hidden by a convenient !T spelling.
    for caller in members:
        for callee in sorted(edges[caller]):
            adapt = f"m9_widen_{callee}_to_{caller}"
            declarations.append(
                f"fun {adapt}(error: {union_name(callee)}): {union_name(caller)} {{")
            declarations.append("    ret match error {")
            for origin in ordered:
                if origin in errors[callee]:
                    declarations.append(
                        f"        {union_name(callee)}.{origin}(raw) => "
                        f"{union_name(caller)}.{origin}(raw)")
            declarations.extend(["    }", "}", ""])

    generated: list[str] = []
    active = ""
    depth = 0
    for line_no, line in enumerate(lines, 1):
        header = FUN_EFFECT.fullmatch(line)
        if not active:
            if header:
                indent, name, args, value_type = header.groups()
                active = name
                depth = 1
                generated.append(
                    f"{indent}fun {name}({args}): result[{value_type}, {union_name(name)}] {{")
            else:
                generated.append(line)
            continue

        try_call = LET_TRY.fullmatch(line)
        fail = LOCAL_FAIL.fullmatch(line)
        returned = RET.fullmatch(line)
        if try_call:
            indent, variable, call = try_call.groups()
            callee = get_callee(call, line_no)
            if callee in KNOWN_CALLS:
                variant = KNOWN_CALLS[callee][0]
                err_expr = f"{union_name(active)}.{variant}(error_value)"
            else:
                err_expr = f"m9_widen_{callee}_to_{active}(error_value)"
            generated.extend([
                f"{indent}let {variable} = match {call} {{",
                f"{indent}    ok(value) => value",
                f"{indent}    err(error_value) => ret err({err_expr})",
                f"{indent}}}",
            ])
        elif fail:
            indent, expr = fail.groups()
            generated.append(
                f"{indent}ret err({union_name(active)}.Local({expr}))")
        elif returned:
            indent, value = returned.groups()
            generated.append(f"{indent}ret ok({value})")
        else:
            generated.append(line)
        depth += line.count("{") - line.count("}")
        if depth == 0:
            active = ""

    idx = next(i for i, line in enumerate(generated)
               if any(line.startswith(f"fun {name}(") for name in errors))
    generated[idx:idx] = declarations
    from typed_match import process_typed_matches, format_issues
    translated, issues = process_typed_matches(chr(10).join(generated) + chr(10), errors, lower=True)
    if issues:
        raise UnsupportedSyntax(format_issues(issues))
    return "# Generated experiment. !T and typed err arms are NOT native Qi." + chr(10) + translated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--output", required=True, type=Path)
    options = parser.parse_args()
    rendered = lower(options.source.read_text(encoding="utf8"))
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(rendered, encoding="utf8")


if __name__ == "__main__":
    main()

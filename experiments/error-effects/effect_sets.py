"""Abstract prototype of inferred error sets. NOT the Qi compiler, parser or ABI.

It tests the least fixed-point propagation rule on a call graph, plus the
compatibility impact of adding errors. All errors are fully qualified labels.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Fn:
    local: frozenset[str]
    calls: tuple[str, ...] = ()


def infer(program: dict[str, Fn]) -> dict[str, frozenset[str]]:
    effects: dict[str, frozenset[str]] = {name: fn.local for name, fn in program.items()}
    while True:
        newer = {}
        for name, fn in program.items():
            missing = [dep for dep in fn.calls if dep not in program]
            if missing:
                raise ValueError(f"unknown callees in {name}: {missing}")
            expanded = set(fn.local)
            for dep in fn.calls:
                expanded.update(effects[dep])
            newer[name] = frozenset(expanded)
        if newer == effects:
            return newer
        effects = newer


def missing_for_exhaustive_match(errors: frozenset[str], cases: set[str], wildcard: bool) -> frozenset[str]:
    if wildcard:
        return frozenset()
    return errors.difference(cases)


def main() -> None:
    program = {
        "fs.read": Fn(frozenset({"FsError.NotFound", "FsError.PermissionDenied"})),
        "net.connect": Fn(frozenset({"NetError.Refused", "NetError.TimedOut"})),
        "workflow": Fn(frozenset(), ("fs.read", "net.connect")),
        "entry": Fn(frozenset(), ("workflow",)),
        # Recursive call graph: A -> B -> A converges to the smallest fixed point.
        "recursive_a": Fn(frozenset(), ("recursive_b",)),
        "recursive_b": Fn(frozenset({"OsError.SpawnFailed"}), ("recursive_a",)),
    }
    effects = infer(program)
    expected = frozenset({"FsError.NotFound", "FsError.PermissionDenied", "NetError.Refused", "NetError.TimedOut"})
    assert effects["workflow"] == expected
    assert effects["entry"] == expected
    assert effects["recursive_a"] == effects["recursive_b"] == frozenset({"OsError.SpawnFailed"})
    print("PASS inferred effect set:", ", ".join(sorted(effects["workflow"])))
    print("PASS recursive fixed point: OsError.SpawnFailed")

    missing = missing_for_exhaustive_match(expected, {"FsError.NotFound"}, wildcard=False)
    assert len(missing) == 3
    assert not missing_for_exhaustive_match(expected, {"FsError.NotFound"}, wildcard=True)
    print("PASS missing match arms detected:", ", ".join(sorted(missing)))
    print("PASS wildcard match permits fallback/rethrow")

    next_program = dict(program)
    next_program["net.connect"] = Fn(program["net.connect"].local | {"NetError.TlsFailed"})
    newer = infer(next_program)
    delta = newer["workflow"] - effects["workflow"]
    assert delta == frozenset({"NetError.TlsFailed"})
    assert newer["entry"] != effects["entry"]
    print("PASS public inferred error-set change without signature edit:", ", ".join(sorted(delta)))


if __name__ == "__main__":
    main()

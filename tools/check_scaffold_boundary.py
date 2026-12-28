# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Developer-only current boundary checks; never imported by the product.

The accepted anchor, approved plan, fixed module inventory, external event
context, static checks and behavioral tests are separate controls. A candidate
policy cannot authorize additional paths or modules. This checker is not
a proof against an actor who also replaces the checker or trusted CI context.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import stat
import subprocess
import xml.etree.ElementTree as ET
from functools import cache
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

PACKAGE = "source_integrity_toolkit"
PIN_TEXT = """__init__.py 7bea94e138804cbeea4048ef152dcb5726047f1f
api.py 0603b4de9888a51190eeeefc6186b47e2afd88bd
cli.py f48f869385fbeb711458f0189ff55194f73fd050
analysis/__init__.py 39f3b82fbbe9c331b5728e9366d08ad5b6750a0c
analysis/context.py e45bc4485a1c7706c7c706af04c590732aef0f7a
analysis/contribution_profile.py 1380f92bf538148065fb2ee85d637ff4930944b8
analysis/correction_outcomes.py 125710879eafc46df6c1a62837fa4cabc65af56c
analysis/correction_routes.py 601820c1974f054176f4fbb937e05663fc66299a
analysis/evaluator_lineage.py ad8e0d6a447aaa4dd9522a149a7492071ffc2d30
analysis/findings.py cf6fe8419f58428e59c3e825f056d35a416ac160
analysis/human_review.py ee0359eca52f2df943ac8fff36ff71e06a887e69
analysis/inventory.py 0270bc2176369b526900673eb12e41772374bb5a
analysis/origins.py ff717183ec59983be24438a11a0ca8cc519d6108
analysis/presence.py e4d562ba405ab835ea6f18491cee5799cfd11fd8
analysis/process_comparison.py dca02534d562be02ffb43ef6142db7706471f73d
contracts/__init__.py df81f7b32eee0e54a4606b3dd02332407cf53ec1
contracts/bundle.py d26a26bfc00b2598a72a65e4091c6b2b7c0e23e9
contracts/constants.py 3744f9513f12ddd7ea3201142e1597fcd0168594
contracts/evidence.py 96876269604d2a91db04091048dcb3e312642b05
contracts/execution.py 08c594d1d79dc9cb83f2d32317faccb5ed823846
contracts/report.py 7ea8f74a471c2b09086b13d1e504ba0476dc12bf
contracts/results.py 728f573ed6540d943c3b8a40a0456cc482a160d9
graph/__init__.py d5eff5c90ff209f6f3f6b3d53b1a38d292da413e
graph/cycles.py 79148cf330f7e8a0da4bf99ac672308c05633419
graph/projections.py ba97838466377f0db4a6b10bffe924dab0dea106
graph/traversal.py 48a07d5e50f70f0fa9e6e9bcc84d6d83856973bf
graph/witnesses.py d0a47364b84326e74f0cd4e71aec780a4a4ba4d8
io/__init__.py 2714a56fb4d2ed55cf66934c8a336f0d5a51944e
io/input_file.py 594486c13130bcebe18b08aa0e16bab56762c073
io/output_directory.py 9e974acb4ae4afe96a2dfb090dfd459effc8f7cb
io/platform_linux.py 6e7c6196ec22baa91a75ced2aba8de831d03f364
io/platform_windows.py b1023ff2d960f1a7b0374c46b57069957c807e2f
io/publication.py e86a93eedb87b56809977b1c038958c41e70a6a8
reporting/__init__.py f3070404ece65e7eb26d4cfbc1ce11eb7f02d57c
reporting/assemble.py c90193c4aceba2ab971cc960fbf370a775beaa64
reporting/escaping.py a33d2f6e6bc0840f3037f7a6376cabf581251c87
reporting/json_report.py fa7905d6743818af64d7d61b0a5bfcf5be17159a
reporting/markdown_report.py c6c31013559720421645b69c756e7cb137a28c33
runtime/__init__.py 830e640c62a1ce89f5425a17c9f225332d24a751
runtime/boundary.py 486b795aef999abe3c564975cd6628b6ca58b77c
runtime/diagnostics.py d5f1edae68fac8f4fd9b18501349c0eeaf21c7cd
runtime/disclosure.py b543c75e314fc21b09799ed32ca913cf03d33157
runtime/resources.py f3b02b43e9e327ab4a4b041ea95924f946ffce18
validation/__init__.py 775fff4175affb1c95a682423fc9c06317321e8e
validation/limits.py 80bcee9c4ba5966502724c09c3995f8ed59cf4a8
validation/references.py 985ff2ddd8506e1f889f8227d4aeb06f2274b86d
validation/semantics.py c49d712867ead29d92eaef5c4c7a16d715a10ba3
validation/structure.py 7f61b244d272cd2aa1b23c2a9af9bc61b371196d"""
PINS = tuple(tuple(line.split()) for line in PIN_TEXT.splitlines())
EXPECTED_PATHS = frozenset(p for p, _ in PINS)
LAYER_PERMISSIONS = {
    "contracts": frozenset(("contracts",)),
    "validation": frozenset(("validation", "contracts")),
    "graph": frozenset(("graph", "contracts", "validation")),
    "analysis": frozenset(("analysis", "contracts", "validation", "graph")),
    "reporting": frozenset(("reporting", "contracts")),
    "runtime": frozenset(("runtime", "io", "contracts", "validation", "graph", "analysis", "reporting")),
    "io": frozenset(("io", "runtime", "contracts", "validation", "graph", "analysis", "reporting")),
    "composition": frozenset(("contracts", "runtime", "io", "validation", "graph", "analysis", "reporting")),
    "exports": frozenset(("composition", "contracts")),
}
REFUSAL = "Source Integrity Toolkit audit is not implemented in the Phase 1 scaffold."
HELP = """Source Integrity Toolkit: Phase 1 scaffold

Usage:
  sit --help
  sit --version
  sit audit INPUT --output OUTPUT_DIR [--raw-file-digest]

Audit functionality is not implemented. Audit requests exit 1 without reading
input, inspecting paths, or producing a report. This temporary refusal is not
a sit-report/0.1 processing result. The audit grammar is reserved for later work.
"""
API_FORM = f'''from typing import NoReturn

def audit_bundle(bundle: object, *, options: object = None) -> NoReturn:
    raise NotImplementedError({REFUSAL!r})

def audit_file(input_path: object, output_directory: object, *, options: object = None) -> NoReturn:
    raise NotImplementedError({REFUSAL!r})
'''
CLI_FORM = f'''import sys
from .contracts.constants import SCAFFOLD_VERSION
_HELP = {HELP!r}
_REFUSAL = {REFUSAL!r}

def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args in ([], ["--help"], ["-h"], ["audit", "--help"], ["audit", "-h"]):
        print(_HELP, end="")
        return 0
    if args == ["--version"]:
        print(f"source-integrity-toolkit {{SCAFFOLD_VERSION}}")
        return 0
    print(_REFUSAL, file=sys.stderr)
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
'''
SPECIAL_FORMS = {
    "api.py": API_FORM, "cli.py": CLI_FORM,
    "contracts/constants.py": 'SCAFFOLD_VERSION = "0.1.0.dev0"',
    "__init__.py": '''from .api import audit_bundle, audit_file
from .contracts.constants import SCAFFOLD_VERSION as __version__
__all__ = ("audit_bundle", "audit_file", "__version__")''',
}
SAFE_IMPORTS = frozenset(("__future__", "typing", "dataclasses", "enum", "math", "json", "re",
    "decimal", "fractions", "collections", "bisect", "types", "unicodedata", "datetime"))
FORBIDDEN_NAMES = frozenset(("open", "eval", "exec", "compile", "__import__", "globals", "locals",
    "getattr", "setattr", "delattr", "vars", "print", "input", "breakpoint"))
FORBIDDEN_ATTRS = frozenset(("read_text", "read_bytes", "write_text", "write_bytes", "load", "dump",
    "CDLL", "WinDLL", "PyDLL", "dlopen", "connect", "getaddrinfo", "urlopen", "system", "popen"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_policy_key")
        result[key] = value
    return result


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def executable_ast(source):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                node.body.pop(0)
    return tree


def module_name(path):
    parts = path.removesuffix(".py").split("/")
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join((PACKAGE, *parts))


def layer(path):
    return "exports" if path == "__init__.py" else path.split("/", 1)[0] if "/" in path else "composition"


def import_targets(path, tree):
    targets, issues = [], []
    module = module_name(path)
    parent = module if path.endswith("__init__.py") else module.rpartition(".")[0]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if any(alias.name == "*" for alias in node.names):
                issues.append("wildcard_import")
            if node.level:
                parts = parent.split(".")
                if node.level > len(parts):
                    issues.append("relative_import_escape")
                    continue
                target = ".".join(parts[:len(parts) - node.level + 1] + ([node.module] if node.module else []))
            else:
                target = node.module or ""
            targets.append(target)
            if not node.module:
                targets.extend(target + "." + alias.name for alias in node.names)
    return targets, issues


def _phase2_layer_issues(path, source, *, live=False):
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return ["invalid_python"]
    targets, issues = import_targets(path, tree)
    by_name = {module_name(p): p for p in EXPECTED_PATHS}
    for target in targets:
        if target in ("sys", "typing"):
            if live and target == "sys":
                issues.append("unapproved_import")
            continue
        if live and (target in SAFE_IMPORTS or (path == "runtime/resources.py" and target == "time")):
            continue
        if target not in by_name:
            issues.append("unapproved_import")
            continue
        if layer(by_name[target]) not in LAYER_PERMISSIONS[layer(path)]:
            issues.append("layer_violation")
        if live and (by_name[target].startswith(("analysis/", "graph/", "reporting/")) or
                     by_name[target] in ("io/platform_linux.py", "io/platform_windows.py", "io/publication.py", "io/output_directory.py", "api.py", "cli.py")):
            issues.append("phase2_forbidden_dependency")
    return sorted(set(issues))


def form_issues(path, source):
    if path not in EXPECTED_PATHS:
        return ["unexpected_module"]
    try:
        tree, expected = executable_ast(source), executable_ast(SPECIAL_FORMS.get(path, ""))
    except (SyntaxError, ValueError, RecursionError):
        return ["invalid_python"]
    return [] if ast.dump(tree, include_attributes=False) == ast.dump(expected, include_attributes=False) else ["non_scaffold_body"]


# Pre-acceptance stage schedules and identity quotas are archived in Git.
# Current source dependency and effect checks below remain active.


def promotions(root, unit=None):
    """Explicit package probe only; this does not authorize a Git checkout."""
    require(type(unit) is str and re.fullmatch(r"P6-W(?:0[1-9]|10)", unit),
            "current_external_context_required")
    return current_active(int(unit[-2:]))

def phase3_import_targets(path, tree):
    """Resolve real module aliases, including from package import future_slot."""
    targets, issues = import_targets(path, tree)
    known = {module_name(p) for p in EXPECTED_PATHS}
    module = module_name(path)
    parent = module if path.endswith("__init__.py") else module.rpartition(".")[0]
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level:
            parts = parent.split(".")
            if node.level > len(parts):
                continue
            target = ".".join(parts[:len(parts) - node.level + 1] + ([node.module] if node.module else []))
        else:
            target = node.module or ""
        for alias in node.names:
            child = target + "." + alias.name
            if child in known:
                targets.append(child)
    return targets, issues


def _dependency_issues(path, source, active, prefix="", *, stage=1):
    """Current source dependencies; no historical policy or Git test loading."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return ["invalid_python"]
    targets, issues = phase3_import_targets(path, tree)
    return _dependency_target_issues(path, targets, issues, active, prefix, stage=stage)


def _dependency_target_issues(path, targets, import_issues, active, prefix="", *, stage=1):
    """Apply every dependency rule to targets parsed by the current caller."""
    issues = list(import_issues)
    by_name = {module_name(p): p for p in EXPECTED_PATHS}
    for target in targets:
        if (target in SAFE_IMPORTS or (path == "runtime/resources.py" and target == "time")
                or target in _FILE_IMPORTS.get(path, ())):
            continue
        if target not in by_name:
            issues.append("unapproved_import")
            continue
        dependency = by_name[target]
        file_edge = dependency in _FILE_EDGES.get(path, ())
        if layer(dependency) not in LAYER_PERMISSIONS[layer(path)] and not file_edge:
            issues.append("layer_violation")
        if (dependency in ("cli.py", "__init__.py") or (
                dependency in (_LINUX, _WINDOWS, _DIRECTORY, _PUBLISH, "api.py")
                and not (file_edge or path == "__init__.py" and dependency == "api.py"))):
            issues.append(prefix + "forbidden_dependency")
        elif dependency not in active and not dependency.endswith("/__init__.py"):
            issues.append(prefix + "unpromoted_dependency")
    return sorted(set(issues))


def phase3_import_cycle_issues(sources):
    targets_by_path = {}
    for path, source in sources.items():
        try:
            targets, _ = phase3_import_targets(path, ast.parse(source))
        except (SyntaxError, ValueError, RecursionError):
            return ["invalid_python"]
        targets_by_path[path] = targets
    return _import_target_cycle_issues(targets_by_path)


def _import_target_cycle_issues(targets_by_path):
    by_name = {module_name(p): p for p in targets_by_path}
    dependencies = {path: {by_name[t] for t in targets if t in by_name}
                    for path, targets in targets_by_path.items()}
    try:
        tuple(TopologicalSorter(dependencies).static_order())
    except CycleError:
        return ["import_cycle"]
    return []


def _source_effect_issues(path, source):
    """Conservative static effect checks, independent of development stage."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return ["invalid_python"]
    return _source_tree_effect_issues(path, tree)


# These edges are inherited from the accepted Linux implementation. The
# Windows module remains a pinned refusal without a native loader.
_LINUX, _WINDOWS = "io/platform_linux.py", "io/platform_windows.py"
_DIRECTORY, _PUBLISH = "io/output_directory.py", "io/publication.py"
_FILE_EDGES = {
    "runtime/boundary.py": {_LINUX, _DIRECTORY, _PUBLISH},
    _DIRECTORY: {_LINUX},
    _PUBLISH: {_LINUX, _DIRECTORY},
    "cli.py": {"api.py"},
}
_FILE_IMPORTS = {
    _LINUX: {"ctypes", "os", "stat", "sys", "errno"},
    "runtime/boundary.py": {"sys", "hashlib"},
    _DIRECTORY: {"secrets"},
    "cli.py": {"sys"},
}
_LIBRARIES = {"libc": (None, {"renameat2"})}
_CTYPES = frozenset("""
    Structure Union Array POINTER c_void_p c_size_t c_ssize_t c_bool c_char c_wchar
    c_char_p c_wchar_p c_int c_uint c_long c_ulong c_longlong c_ulonglong c_short
    c_ushort c_ubyte c_byte c_int8 c_uint8 c_int16 c_uint16 c_int32 c_uint32 c_int64
    c_uint64 sizeof alignment byref pointer cast create_string_buffer create_unicode_buffer
    get_errno get_last_error set_errno set_last_error
""".split())
_POSIX_READ = frozenset("""
    open close read stat fstat geteuid getuid fstatvfs O_NOFOLLOW O_NONBLOCK O_DIRECTORY
    O_CLOEXEC O_RDONLY O_PATH
""".split())
_POSIX_STAGE = frozenset("""
    write mkdir unlink rmdir fsync listdir urandom O_WRONLY O_EXCL O_CREAT
""".split())


def _file_effects(path, tree, stage):
    """Return the exact allowed loader attributes and any authority violations."""
    allowed_loaders, problems = set(), set()
    if path not in _FILE_IMPORTS and path != _PUBLISH:
        return allowed_loaders, problems
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    libraries = {"libc"} if path == _LINUX else set()
    grants = _FILE_IMPORTS.get(path, {})

    def inside_function(node):
        while node in parents:
            node = parents[node]
            if isinstance(node, ast.FunctionDef):
                return True
        return False

    def binding(node):
        call = parents.get(node)
        assign = parents.get(call)
        if not (isinstance(call, ast.Call) and call.func is node and len(call.args) == 1
                and isinstance(call.args[0], ast.Constant) and isinstance(assign, ast.Assign)
                and len(assign.targets) == 1 and isinstance(assign.targets[0], ast.Name)
                and inside_function(node)):
            return False
        name = assign.targets[0].id
        if name not in libraries or call.args[0].value != _LIBRARIES[name][0]:
            return False
        return (path == _LINUX and node.attr == "CDLL" and len(call.keywords) == 1
                and call.keywords[0].arg == "use_errno"
                and isinstance(call.keywords[0].value, ast.Constant)
                and call.keywords[0].value.value is True)

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in grants and node.level == 0:
            problems.add("forbidden_effect")
        if isinstance(node, ast.Import):
            for item in node.names:
                if item.name in grants and (item.asname or (
                        item.name not in {"sys", "stat", "errno"} and not inside_function(node))):
                    problems.add("forbidden_effect")
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            owner = parents.get(node)
            if node.id in libraries or node.id in grants:
                if not isinstance(owner, ast.Attribute) or owner.value is not node:
                    problems.add("forbidden_effect")
                    continue
                attr = owner.attr
                if node.id in libraries:
                    if attr not in _LIBRARIES[node.id][1] or not inside_function(owner):
                        problems.add("forbidden_effect")
                    use = parents.get(owner)
                    if not ((isinstance(use, ast.Call) and use.func is owner)
                            or (isinstance(use, ast.Attribute) and use.attr in {"argtypes", "restype"}
                                and isinstance(use.ctx, ast.Store))):
                        # A binding is not permission to escape a function pointer,
                        # defer it in an alias or dispatch through a caller.
                        problems.add("forbidden_effect")
                elif node.id == "ctypes" and binding(owner):
                    allowed_loaders.add(owner)
                elif attr not in {
                    "ctypes": _CTYPES, "sys": {"platform", "maxsize", "argv", "stderr", "stdout", "getwindowsversion"},
                    "hashlib": {"sha256"}, "secrets": {"token_hex"}, "stat": {"S_ISREG", "S_ISDIR", "S_IMODE"},
                    "errno": {"EEXIST", "EINTR", "ENOENT", "ENOSYS", "EINVAL", "EOPNOTSUPP"},
                    "os": {"name"} | _POSIX_READ | _POSIX_STAGE,
                }[node.id]:
                    problems.add("forbidden_effect")
    return allowed_loaders, problems


def _source_tree_effect_issues(path, tree, stage=1):
    """Read-only checks on the freshly parsed source tree."""
    loaders, problems = _file_effects(path, tree, stage)
    issues = list(problems)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES and not (
                path == "cli.py" and node.id == "print"):
            issues.append("forbidden_effect")
        if isinstance(node, ast.Attribute) and node not in loaders and (node.attr in FORBIDDEN_ATTRS or node.attr.startswith("__")):
            issues.append("forbidden_effect")
        if isinstance(node, (ast.AsyncFunctionDef, ast.Await)):
            issues.append("async_execution_not_selected")
        if isinstance(node, ast.ClassDef) and node.keywords:
            issues.append("custom_metaclass")
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and any(s in node.value for s in ("tests/golden/", "tests/fixtures/", "schemas/", "scaffold/", "phase2/", "phase3/", "phase4/", "phase5/", "phase6/", "module_manifest.json", "trace_catalog.json", "obligation_catalog.json")):
            issues.append("runtime_catalog_or_oracle_reference")
    for node in tree.body:
        if (path == "cli.py" and isinstance(node, ast.If)
                and ast.dump(node) == ast.dump(ast.parse(
                    'if __name__ == "__main__": raise SystemExit(main())').body[0])):
            continue
        if not isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign, ast.Expr)):
            issues.append("import_time_execution")
        if isinstance(node, ast.Expr) and not (isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
            issues.append("import_time_execution")
    # Only named pure declaration helpers may run at module definition time.
    # This intentionally conservative whitelist does not certify helper semantics.
    definitions = (ast.FunctionDef, ast.AsyncFunctionDef)
    roots = []
    for node in tree.body:
        if isinstance(node, definitions):
            roots.extend(node.decorator_list)
            roots.extend(node.args.defaults)
            roots.extend(d for d in node.args.kw_defaults if d is not None)
            roots.extend(a.annotation for a in node.args.args + node.args.kwonlyargs if a.annotation is not None)
            if node.returns is not None:
                roots.append(node.returns)
        elif isinstance(node, ast.ClassDef):
            roots.extend(node.bases + node.decorator_list)
            roots.extend(n for n in node.body if not isinstance(n, definitions))
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            roots.append(node)
    for root in roots:
        for node in ast.walk(root):
            if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id in
                    {"dataclass", "field", "frozenset", "tuple", "MappingProxyType", "NamedTuple"}):
                issues.append("import_time_execution")
    if path == "contracts/constants.py":
        values = [n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                  and any(isinstance(t, ast.Name) and t.id == "SCAFFOLD_VERSION" for t in n.targets)]
        if values != ["0.1.0.dev0"]:
            issues.append("scaffold_version_changed")
    return sorted(set(issues))


def check_repository(root, *, unit=None):
    """Explicit package-only compatibility; never grants checkout authority."""
    if type(unit) is not str or re.fullmatch(r"P6-W(?:0[1-9]|10)", unit) is None:
        return {"ok": False, "checked_modules": 0,
                "issues": [{"code": "current_external_context_required"}]}
    return current_check_repository(root, int(unit[-2:]))

# Approved ceiling transcribed from the external plan, independent of candidate records.
P6_ACCEPTED_HEAD = "42a7cfe8743afbc95795040384aa93c7a5573207"
P6_ACCEPTED_TREE = "e4df5963c3d55aa679c1b2b501595eab1b055b4d"
P6_ACCEPTED_PARENTS = ('6a7241a27047edd74e66efaaba36c9d2f5d08388', 'c4d33492506c5756f78d463b278b2b234c6c8cac')
P6_PLAN = "PHASE_6_PLAN.md"
P6_PLAN_SHA256 = "58121348020be92746c9d215f1743e67af136ea27778826b4f0616281412043c"
P6_REPOSITORY = "DavidWallstructurallaw/source-integrity-toolkit"
P6_BRANCH = "phase6/h7-delivery"
P6_SUITE_TIMEOUT = 2400
P6_PATH_IDS = {'V01': 'tools/check_scaffold_boundary.py',
 'V02': 'tests/contract/test_verification_boundary.py',
 'V03': 'tests/scaffold/test_ci_contract.py',
 'V04': 'tests/scaffold/test_no_runtime_implementation.py',
 'V05': 'tests/security/test_preparation_inertness.py',
 'V06': 'tests/contract/test_phase3_transition.py',
 'P01': 'src/source_integrity_toolkit/runtime/boundary.py',
 'P02': 'src/source_integrity_toolkit/contracts/bundle.py',
 'P03': 'src/source_integrity_toolkit/validation/structure.py',
 'P04': 'src/source_integrity_toolkit/validation/references.py',
 'P05': 'src/source_integrity_toolkit/validation/semantics.py',
 'P06': 'src/source_integrity_toolkit/contracts/report.py',
 'P07': 'src/source_integrity_toolkit/graph/projections.py',
 'P08': 'src/source_integrity_toolkit/graph/traversal.py',
 'P09': 'src/source_integrity_toolkit/graph/cycles.py',
 'P10': 'src/source_integrity_toolkit/graph/witnesses.py',
 'P11': 'src/source_integrity_toolkit/analysis/origins.py',
 'P12': 'src/source_integrity_toolkit/analysis/contribution_profile.py',
 'P13': 'src/source_integrity_toolkit/analysis/process_comparison.py',
 'P14': 'src/source_integrity_toolkit/analysis/inventory.py',
 'P15': 'src/source_integrity_toolkit/analysis/findings.py',
 'P16': 'src/source_integrity_toolkit/analysis/evaluator_lineage.py',
 'P17': 'src/source_integrity_toolkit/analysis/context.py',
 'P18': 'src/source_integrity_toolkit/analysis/presence.py',
 'P19': 'src/source_integrity_toolkit/analysis/correction_routes.py',
 'P20': 'src/source_integrity_toolkit/analysis/correction_outcomes.py',
 'P21': 'src/source_integrity_toolkit/analysis/human_review.py',
 'P22': 'src/source_integrity_toolkit/runtime/disclosure.py',
 'P23': 'src/source_integrity_toolkit/reporting/assemble.py',
 'P24': 'src/source_integrity_toolkit/reporting/escaping.py',
 'P25': 'src/source_integrity_toolkit/reporting/json_report.py',
 'P26': 'src/source_integrity_toolkit/reporting/markdown_report.py',
 'P27': 'src/source_integrity_toolkit/contracts/evidence.py',
 'T01': 'tests/integration/test_analytical_hero_inputs.py',
 'T02': 'tests/integration/test_public_audit.py',
 'T03': 'tests/contract/test_realization_profile.py',
 'T04': 'tests/security/test_analytical_interruption.py',
 'T05': 'tests/unit/test_context_preservation.py',
 'T06': 'tests/integration/test_analytical_installed_runtime.py',
 'T07': 'tests/security/test_report_resource_limits.py',
 'T08': 'tests/integration/test_public_installed_runtime.py',
 'T09': 'tests/integration/test_file_installed_runtime.py',
 'T10': 'tests/integration/test_file_equivalence.py',
 'T11': 'tests/integration/test_report_determinism.py',
 'T12': 'tests/security/test_resource_profile.py',
 'T13': 'tests/security/test_file_effects.py',
 'N01': 'tests/integration/test_h7_costs.py',
 'N02': 'tests/contract/test_h7_delivery.py',
 'N03': 'tests/security/test_h7_accounting.py',
 'D01': 'PHASE_6_PLAN.md',
 'D02': 'phase6/boundary_review.md',
 'D03': 'phase6/h7_costs.json',
 'D04': 'phase6/coverage.json',
 'D05': 'phase6/implementation_evidence.json',
 'D06': 'README.md',
 'D07': 'phase6/release_readiness.md',
 'D08': 'PHASE_6_COMPLETION.md'}
P6_UNIT_IDS = {1: 'V01 V02 V03 V04 V05 V06 D01 D02 D05 D06',
 2: 'T01 T02 T03 T04 T05 T06 N01 N02 D02 D03 D04 D05',
 3: 'P01 P02 P03 P04 P05 P06 P27 N01 N03 D03 D05',
 4: 'P01 P05 P06 P07 P08 P09 P10 P11 P12 P13 P14 P15 T01 T04 N01 N03 D03 D05',
 5: 'P01 P06 P15 P16 P17 P18 T01 T05 N01 N03 D03 D05',
 6: 'P01 P05 P06 P14 P15 P19 P20 P21 T01 T04 N01 N03 D03 D05',
 7: 'P01 P06 P22 P23 P24 P25 P26 T01 T02 T03 T07 N01 N02 N03 D03 D05',
 8: 'V03 T01 T02 T03 T04 T06 T08 T10 T11 N01 N02 D03 D04 D05 D06',
 9: 'V03 T06 T08 T09 T12 T13 N03 D04 D05',
 10: 'V03 D05 D06 D07 D08'}
P6_PATHS = frozenset(P6_PATH_IDS.values())
P6_UNIT_PATHS = {n: frozenset(P6_PATH_IDS[key] for key in keys.split())
                 for n, keys in P6_UNIT_IDS.items()}
P6_REQUIRED = {'N01': 2, 'N02': 2, 'N03': 3, 'D01': 1, 'D02': 1, 'D03': 2, 'D04': 2, 'D05': 1, 'D07': 10, 'D08': 10}
P6_ACTIVATION = {'runtime/boundary.py': 3,
 'contracts/bundle.py': 3,
 'validation/structure.py': 3,
 'validation/references.py': 3,
 'validation/semantics.py': 3,
 'contracts/report.py': 3,
 'graph/projections.py': 4,
 'graph/traversal.py': 4,
 'graph/cycles.py': 4,
 'graph/witnesses.py': 4,
 'analysis/origins.py': 4,
 'analysis/contribution_profile.py': 4,
 'analysis/process_comparison.py': 4,
 'analysis/inventory.py': 4,
 'analysis/findings.py': 4,
 'analysis/evaluator_lineage.py': 5,
 'analysis/context.py': 5,
 'analysis/presence.py': 5,
 'analysis/correction_routes.py': 6,
 'analysis/correction_outcomes.py': 6,
 'analysis/human_review.py': 6,
 'runtime/disclosure.py': 7,
 'reporting/assemble.py': 7,
 'reporting/escaping.py': 7,
 'reporting/json_report.py': 7,
 'reporting/markdown_report.py': 7,
 'contracts/evidence.py': 3}
P6_MODULE_PINS = {'__init__.py': 'fa3d755be23a226119f77b1a990f2ab4b4fd7949',
 'analysis/__init__.py': '39f3b82fbbe9c331b5728e9366d08ad5b6750a0c',
 'analysis/context.py': 'da5a5cf361ff1c3178510c88605ad9fefd1d11fd',
 'analysis/contribution_profile.py': '2c1db4526b6aea8119c00d0977d347b02db67e0e',
 'analysis/correction_outcomes.py': '03f4f9995a9b8581508c1793f7bcbd83945f2b1d',
 'analysis/correction_routes.py': '7ea8572717bddc8a8f7546a616f3cff0628fbfe3',
 'analysis/evaluator_lineage.py': '07d9e6cb9ce52baf2d10050150392beefd45f532',
 'analysis/findings.py': '90dc0d57d3053a9421b3724dce5759a27049eb27',
 'analysis/human_review.py': 'f4beebf190cff97696a9d718ce8bdb6801a017a6',
 'analysis/inventory.py': '8c163ad8aa48f478ff098451af0485da9002042d',
 'analysis/origins.py': '417e6c3b07447d825a756fc7ac457213b1d3ba48',
 'analysis/presence.py': '7f54a6642279952c7d6f857ff0f4a2417b92d456',
 'analysis/process_comparison.py': '09bd7f47583ee9583cd30501e7f257dbdd21351f',
 'api.py': 'dd3c977ed465c17e19cc10780d0fae3607d0553b',
 'cli.py': '892afc5f440e9cc1c3ae951acd56fa8a512a5087',
 'contracts/__init__.py': 'df81f7b32eee0e54a4606b3dd02332407cf53ec1',
 'contracts/bundle.py': 'efa93ccb6f750a38fe6f426fa409aa52651f78bf',
 'contracts/constants.py': 'be7acf3d76d444fef2e124bd343d89005def33d4',
 'contracts/evidence.py': '8ae7eb2185f22b52cc363d3d814aec65148209bb',
 'contracts/execution.py': '76ba729a8f0fb513b857261cc9ea9e08b104fb82',
 'contracts/report.py': '8286e2603d9800cbb91a2658b1a6a3334324c61e',
 'contracts/results.py': 'd38094d924bf99b00b5b02c613de2945036104c5',
 'graph/__init__.py': 'd5eff5c90ff209f6f3f6b3d53b1a38d292da413e',
 'graph/cycles.py': 'e58dc6662287e43b8700dee8ad6b2e9d6dbecce4',
 'graph/projections.py': 'f8eb89afbd283830f955afa992d100bf3bfd0ae8',
 'graph/traversal.py': '0ab5b622b11ac102d06ec5a4aa46e945d3da76e9',
 'graph/witnesses.py': '7721cc527a8909584585aa468ea43697feebb2bd',
 'io/__init__.py': '2714a56fb4d2ed55cf66934c8a336f0d5a51944e',
 'io/input_file.py': '05714101f621cffda6108cecb67915488d0541f6',
 'io/output_directory.py': 'ff0f003157e2139c54c69413d24c20719a2c1ce7',
 'io/platform_linux.py': '5dc5e48f0c8ad944f038d27a19f7d7b9b68b2a1c',
 'io/platform_windows.py': '3dc0e64d9502f93979720ff1fbb6ffcaaff8bb59',
 'io/publication.py': '20b8103c43875171ef538e1ff7c13f3838e89f1b',
 'reporting/__init__.py': 'f3070404ece65e7eb26d4cfbc1ce11eb7f02d57c',
 'reporting/assemble.py': 'ec95c27e0e2d08982ed9cdf7bbd1bc372ac8ed71',
 'reporting/escaping.py': '89825167f477a5aa040f35cd2627fa19c3bcaaa1',
 'reporting/json_report.py': '23be1f39011b2d2542979466493e0ab83b750365',
 'reporting/markdown_report.py': '865c4b6f92eac90ccd1607937ff9a071f82f37d9',
 'runtime/__init__.py': '830e640c62a1ce89f5425a17c9f225332d24a751',
 'runtime/boundary.py': '6dd15b1208b0bef56f0192dffe105fc6f6534dcd',
 'runtime/diagnostics.py': '4267b260cce9806b698a83da4e257955ccfd20da',
 'runtime/disclosure.py': 'c553c77f9a7051576c4bb697811d60a7815fc7d1',
 'runtime/resources.py': 'a748a1b62a589ff01a68b0f0f75ee3f7d9e13bd8',
 'validation/__init__.py': '775fff4175affb1c95a682423fc9c06317321e8e',
 'validation/limits.py': '8b248185dc7cc0e802c191fdc937d23cbc2beea5',
 'validation/references.py': '25040fe157ec1cc939a0e742c7818d493f8992e7',
 'validation/semantics.py': '45604679943dc456323f6ed046362e5982b4714d',
 'validation/structure.py': '24eb56915d8bd561abdf64d4773d486db9fb18e7'}
# Existing capability and permission to change bytes are independent.
P6_LIVE = frozenset(p for p in EXPECTED_PATHS if not p.endswith("/__init__.py"))
P6_DOCUMENTATION_PATHS = frozenset((P6_PATH_IDS["D05"], P6_PATH_IDS["D08"]))


# Separately approved C3 fixed-profile transition. Old anchor and P6 tables
# remain independent. Every listed predecessor and successor is byte-pinned.
# Do not read authority from candidate artifacts, options or trailers alone.
_C3_PROFILE = {'analysis/human_review.py': ('bcff22f09add6285a2bcd744ab1e77d1d878f2a92eb1effb738564fe3716a3aa',
                              '5f86417368b348e7c2f6cf355555e04c696275179713b4b76f1fa07488bb4d25'),
 'api.py': ('89eb9dcc5681fc3c59ab62cd711c12918db22552ee538a6995272d93e4c48d9a',
            '13f609ed2ef4a657e3aea31399633404b64ed93aa7c0627273225400fe1923ad'),
 'cli.py': ('f94e343dc3345f4a40f3445334b3b909c3993fd9c170b8b0c53a8292299acd10',
            '7f95860cd26e34ed8dfbcefc1798a218795a38b3eac10729c57b115495414b50'),
 'reporting/assemble.py': ('766536534ad48c4fe3437d254d4ed7e67655ae08ef84115fccf2f700c1a3a759',
                           '45e1e20d805eb48e196efff4480a11a34764e2c118947edb0b4881a22d8d3ca9'),
 'runtime/boundary.py': ('c6545de7937d57dafad014426d1bf24332dbba95316aa49ccafeac46f91a6612',
                         '33d87050d77753dc928847b6c3cf9a3c8534678d77c8bdbc0d5f1e750481106e'),
 'runtime/resources.py': ('b7c7fb0d5fba6f13c106d038726b688486b4bf7519f6b7795b574386d5227d46',
                          '4d31696329e5741980a8c5ca8c1f095a45810b0aa22cfe2cc36a0070f819d2b2')}


def _c3_member(relative, row, read_blob, stage):
    if stage < 5 or relative not in _C3_PROFILE:
        return False
    return hashlib.sha256(read_blob(row[1])).hexdigest() == _C3_PROFILE[relative][1]


def _c3_transition(before, after, read_blob, owner, previous):
    # Require a single atomic delta, never a collection of optional pins.
    prefix = "src/" + PACKAGE + "/"
    changed = [p for p in _C3_PROFILE if before[prefix + p] != after[prefix + p]]
    if not changed:
        return False
    if not any(_c3_member(p, after[prefix + p], read_blob, 5) for p in changed):
        for p in changed:
            if p not in P6_ACTIVATION or previous < P6_ACTIVATION[p]:
                require(not _c3_member(p, before[prefix + p], read_blob, 5),
                        "current_frozen_file_changed")
        return False
    require(owner == previous == 5 and len(changed) == len(_C3_PROFILE),
            "current_c3_transition_incomplete")
    for p, pins in _C3_PROFILE.items():
        path = prefix + p
        actual = tuple(hashlib.sha256(read_blob(s[path][1])).hexdigest() for s in (before, after))
        require(actual == pins, "current_c3_bytes_changed")
    return True


def current_active(stage):
    require(type(stage) is int and 1 <= stage <= 10, "current_invalid_stage")
    return P6_LIVE


def _current_unit(message):
    require(type(message) is str, "current_invalid_commit_footer")
    marks = re.findall(r"^[ \t]*SIT-(?:Verification|Phase)-Unit:[^\n]*$", message, re.M)
    require(len(marks) == 1 and re.fullmatch(r"SIT-Phase-Unit: P6-W(?:0[1-9]|10)", marks[0])
            and message.rstrip().endswith(marks[0]), "current_invalid_commit_footer")
    return marks[0].split(": ")[1]


def _current_oid(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def _current_path(value):
    return (type(value) is str and value and not value.startswith("/")
            and "\\" not in value and ":" not in value
            and all(part not in ("", ".", "..") for part in value.split("/"))
            and all(ord(char) >= 32 and ord(char) != 127 for char in value))


def _current_git(root, *args, input_bytes=None):
    # Root and objects are read afresh. No ambient GIT_DIR/index/config/replace
    # override may redirect this invocation to a different authority source.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    try:
        return subprocess.check_output(
            ["git", "--no-replace-objects", "-c", "core.fsmonitor=false", *args],
            cwd=root, env=env, input=input_bytes, stderr=subprocess.PIPE, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("current_git_unavailable_or_incomplete") from exc


def _current_git_state(root):
    root = Path(root).resolve()
    top = _current_git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()
    require(Path(top).resolve() == root, "current_git_root_mismatch")
    require(_current_git(root, "rev-parse", "--is-shallow-repository") == b"false\n",
            "current_shallow_history")
    require(not _current_git(root, "for-each-ref", "--format=%(refname)", "refs/replace"),
            "current_replaced_history")
    graft = _current_git(root, "rev-parse", "--git-path", "info/grafts").decode("utf-8").strip()
    graft_path = root / graft
    require(not graft_path.exists(), "current_grafted_history")


def _current_objects(root, objects, kind):
    """Read hash-verified raw objects, not pretty-printed mutable metadata.

    The size-framed batch must have exactly the requested records in order.
    Hash verification also rejects well-formed, wrong-parent/tree responses.
    """
    require(type(objects) in (list, tuple) and all(_current_oid(x) for x in objects),
            "current_invalid_object_request")
    require(len(set(objects)) == len(objects), "current_duplicate_object_request")
    if not objects:
        return {}
    raw = _current_git(root, "cat-file", "--batch", input_bytes=("\n".join(objects) + "\n").encode("ascii"))
    require(type(raw) is bytes, "current_malformed_object_batch")
    result, offset = {}, 0
    for oid in objects:
        end = raw.find(b"\n", offset)
        require(end >= offset, "current_incomplete_object_batch")
        fields = raw[offset:end].split(b" ")
        require(len(fields) == 3 and fields[0] == oid.encode("ascii")
                and fields[1] == kind.encode("ascii") and re.fullmatch(rb"0|[1-9][0-9]*", fields[2]),
                "current_malformed_object_record")
        size = int(fields[2])
        require(size <= 8 * 1024 * 1024, "current_oversize_git_object")
        start, offset = end + 1, end + 2 + size
        require(offset <= len(raw) and raw[offset - 1:offset] == b"\n", "current_truncated_object")
        body = raw[start:offset - 1]
        actual = hashlib.sha1(kind.encode("ascii") + b" " + str(size).encode("ascii") + b"\0" + body).hexdigest()
        require(actual == oid, "current_git_object_hash_mismatch")
        result[oid] = body
    require(offset == len(raw), "current_extra_object_records")
    return result


def current_commit_metadata(root, commits):
    objects = _current_objects(root, commits, "commit")
    result = {}
    for oid, body in objects.items():
        header, separator, message = body.partition(b"\n\n")
        require(separator, "current_malformed_commit")
        lines = header.decode("utf-8").splitlines()
        require(lines and lines[0].startswith("tree ") and _current_oid(lines[0][5:]),
                "current_invalid_commit_tree")
        parents, rest = [], lines[1:]
        while rest and rest[0].startswith("parent "):
            parent = rest.pop(0)[7:]
            require(_current_oid(parent) and parent != oid and parent not in parents,
                    "current_invalid_commit_parent")
            parents.append(parent)
        require(not any(line.startswith(("tree ", "parent ")) for line in rest),
                "current_malformed_commit_headers")
        result[oid] = {"tree": lines[0][5:], "parents": parents, "message": message.decode("utf-8")}
    return result


def _current_snapshot(root, commit):
    """Parse hash-verified tree objects, never trust a pretty tree listing."""
    require(_current_oid(commit), "current_invalid_commit")
    return _current_snapshots(root, current_commit_metadata(root, [commit]))[commit]


def _current_snapshots(root, metadata):
    """Batch by depth, but expand every path in each verified commit tree."""
    pending = [(commit, "", meta["tree"]) for commit, meta in metadata.items()]
    snapshots = {commit: {} for commit in metadata}
    directories = set()
    while pending:
        objects = _current_objects(root, sorted({oid for _, _, oid in pending}), "tree")
        following = []
        for commit, prefix, oid in pending:
            result = snapshots[commit]
            require((commit, prefix) not in directories, "current_duplicate_tree_path")
            directories.add((commit, prefix))
            raw, offset, names = objects[oid], 0, set()
            require(raw or prefix, "current_empty_or_malformed_tree")
            while offset < len(raw):
                end = raw.find(b"\0", offset)
                require(end >= offset and end + 21 <= len(raw), "current_malformed_tree_entry")
                mode, separator, name_bytes = raw[offset:end].partition(b" ")
                name = name_bytes.decode("utf-8")
                require(separator and _current_path(name) and "/" not in name and name not in names,
                        "current_malformed_tree_path")
                names.add(name)
                child = raw[end + 1:end + 21].hex()
                path = prefix + name
                offset = end + 21
                if mode == b"40000":
                    following.append((commit, path + "/", child))
                else:
                    require(mode in (b"100644", b"100755") and path not in result,
                            "current_non_regular_tree_entry")
                    result[path] = (mode.decode("ascii"), child)
        pending = following
    require(all(snapshots.values()), "current_empty_or_malformed_tree")
    return snapshots


def current_authority(root):
    """The accepted merge and exact approved plan bound current changes."""
    _current_git_state(root)
    metadata = current_commit_metadata(root, [P6_ACCEPTED_HEAD])[P6_ACCEPTED_HEAD]
    require(metadata["tree"] == P6_ACCEPTED_TREE and metadata["parents"] == list(P6_ACCEPTED_PARENTS),
            "current_accepted_anchor_mismatch")
    baseline = _current_snapshot(root, P6_ACCEPTED_HEAD)
    blobs = _current_objects(root, sorted({row[1] for row in baseline.values()}), "blob")
    require(len(baseline) == 256 and len(P6_PATHS - baseline.keys()) == 10
            and len(P6_PATHS & baseline.keys()) == 47, "current_anchor_inventory_changed")
    return baseline, blobs

def current_context(event_name, event_json, review_head, *, root):
    """Bind the trusted event to the hash-verified actual commit and history."""
    require(_current_oid(review_head), "current_invalid_review_head")
    try:
        event = json.loads(event_json, object_pairs_hook=unique)
        require(event["repository"]["full_name"] == P6_REPOSITORY, "current_wrong_repository")
        metadata = current_commit_metadata(root, [review_head])[review_head]
        unit = _current_unit(metadata["message"])
        if event_name == "pull_request":
            pr = event["pull_request"]
            require(pr["head"]["sha"] == review_head, "current_event_head_mismatch")
            require(pr["head"]["ref"] == P6_BRANCH and pr["head"]["repo"]["full_name"] == P6_REPOSITORY,
                    "current_unapproved_branch")
            require(pr["base"]["ref"] == "main" and pr["base"]["repo"]["full_name"] == P6_REPOSITORY,
                    "current_wrong_base_ref")
            base = pr["base"]["sha"]
        else:
            require(event_name == "push" and event["ref"] == "refs/heads/main", "current_unsupported_event")
            require(event["after"] == review_head and event["head_commit"]["id"] == review_head
                    and event.get("deleted", False) is False and event.get("forced", False) is False,
                    "current_event_head_mismatch")
            require(event["head_commit"]["message"].rstrip("\n") == metadata["message"].rstrip("\n"),
                    "current_event_commit_mismatch")
            base = event["before"]
            if len(metadata["parents"]) > 1:
                require(len(metadata["parents"]) == 2 and metadata["parents"][0] == base
                        and unit == "P6-W10", "current_invalid_main_merge")
                candidate = current_commit_metadata(root, [metadata["parents"][1]])[metadata["parents"][1]]
                require(metadata["tree"] == candidate["tree"], "current_merge_candidate_tree_mismatch")
        require(_current_oid(base) and base != "0" * 40 and base != review_head, "current_invalid_base")
        require(base == P6_ACCEPTED_HEAD, "current_accepted_base_mismatch")
        if event_name == "push":
            require(len(metadata["parents"]) == 2, "current_invalid_main_merge")
        history = current_history(root, base, review_head)
        if event_name == "push":
            require(any(row["commit"] == metadata["parents"][1] and row["activation_stage"] == 10
                        for row in history), "current_unfinished_candidate")
        return {"unit": unit, "activation_stage": history[-1]["activation_stage"],
                "base": base, "head": review_head, "event": event_name}
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as exc:
        raise ValueError("current_malformed_event") from exc

# The enclosing declarations, order, signatures, decorators and constants
# remain fixed. Each comparison is relative to the actual parent, so a repair
# cannot borrow edits already activated by another unit.
_JOB_UNITS = (4, 5, 6)
_P6_SECTIONS = {
    "P01": {
        (3,): "_admit _assemble_observability _ordered_text _plan_context _structural_scope "
              "_raw_stage_anchor _plan_compare _plan_analysis",
        _JOB_UNITS: "_planned_nonresults _payload _matching_witnesses _detached_payload "
                    "_detach_witnesses _detach_findings _commit_job _execute_job",
        (6,): "_provenance_selection",
        (7,): "_assemble_analysis _complete_report _stopped_report",
    },
    "P05": {
        (3,): "_observed_value _evidence_tag _source_selector _observe_record _id_membership "
              "_is_member _direct_subject_selector _observe_inquiry_bindings _observe_evidence_input "
              "_analysis_lookup _analysis_ids _analysis_contains _analysis_subset",
        (4,): "_analysis_address _analysis_unique_addresses _analysis_codes _time_parts _compare_times "
              "_time_applicability _analysis_scope _analysis_temporal _analysis_native _analysis_attributor "
              "_analysis_current _qualify_basis _qualify_conflicts _qualify_identity _qualify_coverage",
        (6,): "_profile_selection _profile_context _profile_providers _profile_scope _profile_population "
              "_profile_disclosure _profile_partition _profile_result _provenance_profile",
    },
    "P06": {
        (3,): "_ObservabilityPreparation",
        _JOB_UNITS: "_charge_scope _charge_input_ref _charge_anchor _charge_frozen _charge_link "
                    "_same_links _scope_check _completion_check",
        (7,): "_delivery_parts _paid_tuple _key_charge _key_sort _semantic_key _slot_key "
              "_coalesce_results _selector_value _input_index _resolve_input _walk_links _dedup_links "
              "_state_links _assemble_analysis _copy_report_value _report_key _report_equal "
              "_report_fields _report_distinct_strings _report_unique _freeze_report_document "
              "_report_same_members _report_join _copy_selected_report_value _report_lookup "
              "_report_schema_has_links _walk_report_references _report_union_fields _report_equal_refs "
              "_validate_report_references",
    },
    "P15": {
        _JOB_UNITS: "_compatible _refs _unique_links _scope _emit _result _localized _premises "
                    "_reason_findings _claim_compatible _native_findings",
        (4,): "_origin_findings _origin_support _comparison_findings",
        (5,): "_evaluator_findings _presence_findings _context_findings _path_qualified "
              "_graph_findings _generation_findings",
        (6,): "_route_findings _outcome_findings _human_findings _channel_overlap",
    },
}
_P6_TEST_EDITS = {
    "V05": "test_whole_package_guard_rejects_forbidden_implementation_in_temporary_copy",
    "T01": "_hero_analysis test_original_hero_actual_analysis_preserves_fixed_limits_and_atomic_oracle",
    "T02": "_observe_original_hero test_original_hero_public_stop_preserves_atomic_inventory_and_first_cause",
    "T03": "test_original_octets",
    "T04": "test_full_original_h7_keeps_fixed_quotas_and_only_completed_atomic_inventory",
    "T05": "test_two_real_h7_stage_requests_stop_atomically_at_original_job_budget",
    "T06": "test_clean_installed_analysis_original_heroes_and_completed_finite_case",
    "T08": "additional_installed_public_witnesses",
    "T09": "witness",
}
_P6_MIXED = {P6_PATH_IDS[k]: k for k in P6_PATH_IDS
             if k.startswith("T") or k in _P6_TEST_EDITS or k in _P6_SECTIONS}


def _family_branches(function, owner):
    # Preserve dispatch and every other family's suite, including graph requests.
    allowed = {4: {1, 2, 3, 4, 5, 6, 7}, 5: {8, 9, 10, 14}, 6: {11, 12, 13, 15}}[owner]
    for node in ast.walk(function):
        if not isinstance(node, ast.If):
            continue
        families = {int(c.value[-3:]) for c in ast.walk(node.test)
                    if isinstance(c, ast.Constant) and isinstance(c.value, str)
                    and re.fullmatch(r"SIT-M[0-9]{3}", c.value)}
        if families and families <= allowed:
            node.body = []


def _current_retained_parts(path, raw, owner):
    key = _P6_MIXED[path]
    tree = ast.parse(raw.decode("utf-8"))
    editable = set(_P6_TEST_EDITS.get(key, "").split())
    for units, names in _P6_SECTIONS.get(key, {}).items():
        if owner in units:
            editable.update(names.split())
    keep, names = [], set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            require(node.name not in names, "current_duplicate_definition")
            names.add(node.name)
            if key.startswith("T") and node.name.startswith(("test_p6_", "_p6_")):
                continue
            if node.name in editable:
                if key == "P01" and node.name == "_execute_job":
                    _family_branches(node, owner)
                elif key == "P06" and node.name == "_ObservabilityPreparation":
                    # W03 may append only private raw-index fields.
                    node.body = [n for n in node.body if not (
                        isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)
                        and n.target.id.startswith("_raw_index_") and n.value is None)]
                else:
                    node.body = []
        keep.append(ast.dump(node))
    return keep


def _check_parts(path, before, after, read_blob, owner, retained):
    if path in _P6_MIXED and before != after:
        require(retained(path, read_blob(before[1]), owner) == retained(path, read_blob(after[1]), owner),
                "current_mixed_semantics_changed")


def current_deliverables(root, stage):
    """Required new files at a verification checkpoint, not every partial commit."""
    current_active(stage)
    for key, first in P6_REQUIRED.items():
        if first <= stage:
            path = Path(root) / P6_PATH_IDS[key]
            require(path.is_file() and path.read_bytes().strip(), "current_missing_deliverable:" + key)


# Owner-approved P6-W08 exception. Preserve the original plan, its 57 slots,
# and every pre-existing unit check. The dedicated workflow is not a slot.
H7_PARENT = "28312c812eeff7dfa2620272e5977795f3d4a132"
H7_WORKFLOW = ".github/workflows/phase6-h7-batches.yml"
H7_DIGEST = "d0117d0c3cc2911fdbdc59c62f2b5ea0f82f63e812f312db7ccf3a1fc2b556ef"
H7_CONTROLS = frozenset((P6_PATH_IDS["V01"], P6_PATH_IDS["V02"]))
_H7_BEFORE = {"V01": "2f97e54c8dc312246c7d6dceb9f9c18a02926275",
              "V02": "64b10f806117942d02a95040f0ed6cf944bc04ab"}
_H7_TEST_SHA256 = "b5bdefc66461bfc6b8c8a22547ff063db8a931d13f0326d685746c2467696d0e"
_H7_GUARD_SHA256 = "f7a544af85242491c5f4725942ca81df3266b8e91176160efe51b7e5e3fbfe13"


def h7_workflow(raw):
    require(hashlib.sha256(raw).hexdigest() == H7_DIGEST, "h7_workflow_changed")


def _h7_controls(snapshot, read_blob):
    # Normalize only the single self-digest, never a candidate-selected span.
    raw = read_blob(snapshot[P6_PATH_IDS["V01"]][1])
    literal = b'\n_H7_GUARD_SHA256 = "' + _H7_GUARD_SHA256.encode("ascii") + b'"\n'
    require(raw.count(literal) == 1, "h7_guard_identity")
    normalized = raw.replace(literal, b'\n_H7_GUARD_SHA256 = "' + b'0' * 64 + b'"\n')
    require(hashlib.sha256(normalized).hexdigest() == _H7_GUARD_SHA256 and
            hashlib.sha256(read_blob(snapshot[P6_PATH_IDS["V02"]][1])).hexdigest() == _H7_TEST_SHA256,
            "h7_controls_changed")


def _h7_edge(parent, before, after, changed, read_blob, owner, previous, parents):
    """One activation edge. Withdrawal never permits removing another file."""
    if H7_WORKFLOW not in changed:
        return frozenset()
    require(len(parents) == 1 and owner == previous == 8, "h7_wrong_transition")
    if H7_WORKFLOW not in after:
        require(set(changed) == {H7_WORKFLOW}, "h7_wrong_withdrawal")
        h7_workflow(read_blob(before[H7_WORKFLOW][1]))
        return frozenset((H7_WORKFLOW,))
    require(parent == H7_PARENT and H7_WORKFLOW not in before and
            all(before[P6_PATH_IDS[k]] == ("100644", oid) for k, oid in _H7_BEFORE.items()) and
            H7_CONTROLS <= set(changed), "h7_wrong_transition")
    _h7_controls(after, read_blob)
    return H7_CONTROLS | {H7_WORKFLOW}


def current_scope(baseline, actual, read_blob, stage=1):
    """Cumulative path/byte ceiling; per-commit ownership is checked separately."""
    _check_scope(baseline, actual, read_blob, stage, current_live_issues)


def _check_scope(baseline, actual, read_blob, stage, live_issues):
    current_active(stage)
    allowed = frozenset().union(*(P6_UNIT_PATHS[n] for n in range(1, stage + 1)))
    require(all(_current_path(p) for p in actual), "current_path_alias")
    extra = set(actual) - set(baseline)
    if H7_WORKFLOW in extra:
        require(stage >= 8, "h7_wrong_transition")
        h7_workflow(read_blob(actual[H7_WORKFLOW][1]))
        _h7_controls(actual, read_blob)
        extra.remove(H7_WORKFLOW)
        allowed = allowed | {H7_WORKFLOW}
    require(extra <= P6_PATHS, "current_unlisted_path")
    require(not set(baseline) - set(actual), "current_forbidden_deletion")
    require(P6_PLAN in actual, "current_approved_plan_missing")
    if stage >= 5:
        pinned = [name for name in _C3_PROFILE if name not in P6_ACTIVATION
                  or stage < P6_ACTIVATION[name]]
        matched = [_c3_member(name, actual["src/" + PACKAGE + "/" + name], read_blob, stage)
                   for name in pinned]
        require(not any(matched) or all(matched), "current_c3_transition_incomplete")
    for path, row in actual.items():
        require(row[0] == (baseline[path][0] if path in baseline else "100644"), "current_file_mode_changed")
        if row != baseline.get(path):
            relative = path.removeprefix("src/" + PACKAGE + "/")
            if _c3_member(relative, row, read_blob, stage):
                raw = read_blob(row[1])
                require(len(raw) <= 262144 and not live_issues(relative, raw.decode("utf-8"), stage),
                        "current_product_boundary_failed")
                continue
            if relative in P6_ACTIVATION:
                require(stage >= P6_ACTIVATION[relative], "current_premature_activation")
            require(path in allowed, "current_frozen_file_changed" if path in baseline else "current_unit_path_not_allowed")
    # Allowed paths do not permit intermediate forbidden effects that are later
    # restored. Inspect changed active source without requiring future features
    # to have been implemented in history-only synthetic permission fixtures.
    for relative, first in P6_ACTIVATION.items():
        path = "src/" + PACKAGE + "/" + relative
        if actual[path] != baseline[path]:
            raw = read_blob(actual[path][1])
            require(len(raw) <= 262144 and not live_issues(relative, raw.decode("utf-8"), stage),
                    "current_product_boundary_failed")
    require(hashlib.sha256(read_blob(actual[P6_PLAN][1])).hexdigest() == P6_PLAN_SHA256,
            "current_approved_plan_changed")

def current_history(root, base, head, authority=None):
    """Validate each original commit and every parent edge after acceptance.

    Owner unit determines new bytes. Activation is the maximum verified ancestor
    progress and never decreases on repairs. Inherited merge bytes retain their
    original validated ownership; a novel resolution needs this commit's scope.
    This is history permission evidence, not proof of completed product behavior.
    """
    require(_current_oid(base) and _current_oid(head), "current_invalid_history_range")
    baseline, known_blobs = current_authority(root) if authority is None else authority
    _current_git(root, "merge-base", "--is-ancestor", P6_ACCEPTED_HEAD, base)
    _current_git(root, "merge-base", "--is-ancestor", base, head)
    raw = _current_git(root, "rev-list", "--reverse", "--topo-order", P6_ACCEPTED_HEAD + ".." + head)
    commits = raw.decode("ascii").splitlines()
    require(bool(commits) and all(_current_oid(c) for c in commits) and len(set(commits)) == len(commits),
            "current_empty_or_malformed_history")
    metadata = current_commit_metadata(root, commits)
    snapshots = _current_snapshots(root, metadata)
    missing = {oid for tree in snapshots.values() for _, oid in tree.values()} - set(known_blobs)
    known_blobs.update(_current_objects(root, sorted(missing), "blob"))
    snapshots[P6_ACCEPTED_HEAD] = baseline
    stages, rows = {P6_ACCEPTED_HEAD: 0}, []
    # Only pure source analyses keyed by path, exact content and stage are
    # shared inside this history walk. No checkout or edge verdict is cached.
    live_issues, retained_parts = cache(current_live_issues), cache(_current_retained_parts)
    for commit in commits:
        meta = metadata[commit]
        parents = meta["parents"]
        require(parents and all(p in stages for p in parents), "current_unanchored_parent")
        unit = _current_unit(meta["message"])
        owner = int(unit[-2:])
        previous = max(stages[p] for p in parents)
        require(owner <= previous + 1, "current_unit_out_of_order")
        stage = max(previous, owner)
        actual = snapshots[commit]
        _check_scope(baseline, actual, known_blobs.__getitem__, stage, live_issues)
        edges = []
        for parent in parents:
            before = snapshots[parent]
            changed = sorted(p for p in set(before) | set(actual) if before.get(p) != actual.get(p))
            inherited = []
            # A main merge can inherit the verified workflow from its second
            # parent. A merge can never introduce, edit or remove it itself.
            carried = (len(parents) == 2 and parents[0] == P6_ACCEPTED_HEAD and
                       owner == previous == 10 and H7_WORKFLOW in actual and
                       actual == snapshots[parents[1]])
            special = frozenset() if carried else _h7_edge(
                parent, before, actual, changed, known_blobs.__getitem__, owner, previous, parents)
            require(not (set(before) - set(actual) - special), "current_forbidden_deletion")
            transition = len(parents) == 1 and _c3_transition(
                before, actual, known_blobs.__getitem__, owner, previous)
            for path in changed:
                if path in special:
                    continue
                if transition and path.removeprefix("src/" + PACKAGE + "/") in _C3_PROFILE:
                    continue
                if any(actual.get(path) == snapshots[other].get(path) for other in parents if other != parent):
                    inherited.append(path)
                else:
                    require(path in P6_UNIT_PATHS[owner],
                            "current_unit_path_not_allowed")
                    _check_parts(path, before.get(path), actual[path], known_blobs.__getitem__,
                                 owner, retained_parts)
            edges.append({"parent": parent, "changed_paths": changed, "inherited_paths": inherited})
        stages[commit] = stage
        rows.append({"commit": commit, **meta, "unit": unit, "owner_unit": unit, "activation_stage": stage,
                     "parent_changes": edges,
                     "changed_from_anchor": sorted(p for p in set(actual) | set(baseline)
                                                   if actual.get(p) != baseline.get(p))})
    require(head in stages and base in stages, "current_missing_range_endpoint")
    return rows

def current_risk(root, base, head, authority=None):
    """Classify the complete reviewed range after validating its authority.

    A final tree diff cannot reveal restored changes or everything introduced
    by a merge. Derive the range from the verified parent graph, then compare
    each included commit with every parent. The result records both that union
    and the net endpoint diff; caller-declared scope never selects a profile.
    """
    require(_current_oid(base) and _current_oid(head), "current_invalid_history_range")
    authority = current_authority(root) if authority is None else authority
    if base == head == P6_ACCEPTED_HEAD:
        rows = []
    else:
        rows = current_history(root, base, head, authority)
    metadata = {row["commit"]: row for row in rows}

    def ancestors(commit):
        found, pending = set(), [commit]
        while pending:
            item = pending.pop()
            if item in found:
                continue
            found.add(item)
            if item == P6_ACCEPTED_HEAD:
                continue
            require(item in metadata, "current_incomplete_risk_history")
            pending.extend(metadata[item]["parents"])
        return found

    head_ancestors, base_ancestors = ancestors(head), ancestors(base)
    require(base in head_ancestors, "current_risk_base_not_ancestor")
    included = head_ancestors - base_ancestors
    def snapshot(commit):
        return authority[0] if commit == P6_ACCEPTED_HEAD else _current_snapshot(root, commit)

    def changed(left, right):
        return sorted(path for path in set(left) | set(right)
                      if left.get(path) != right.get(path))

    net = changed(snapshot(base), snapshot(head))
    all_paths, changes = set(), []
    for row in rows:
        if row["commit"] not in included:
            continue
        parents = []
        for edge in row["parent_changes"]:
            paths = edge["changed_paths"]
            all_paths.update(paths)
            parents.append({"parent": edge["parent"], "changed_paths": paths})
        changes.append({"commit": row["commit"], "tree": row["tree"], "parents": parents})
    require(set(net) <= all_paths, "current_incomplete_risk_changes")
    if all_paths - P6_DOCUMENTATION_PATHS:
        profile, reason = "full", "non_documentation_paths"
    elif not all_paths or not net:
        profile, reason = "full", "empty_change_set"
    elif not rows or rows[-1]["activation_stage"] < 10:
        profile, reason = "full", "early_stage_requires_full"
    elif base == P6_ACCEPTED_HEAD or len(rows[-1]["parents"]) > 1:
        profile, reason = "full", "candidate_requires_full"
    else:
        profile, reason = "documentation", "documentation_paths_only"
    return {"profile": profile, "reason": reason, "base": base, "head": head,
            "changed_paths": sorted(all_paths), "net_changed_paths": net,
            "commit_changes": changes}


def current_checkout(root, head, authority=None, *, require_clean=True, stage=None):
    """Read index and worktree separately; do not trust assume-unchanged flags."""
    checkout, _ = _checkout_with_history(root, head, authority, require_clean=require_clean, stage=stage)
    return checkout


def _checkout_with_history(root, head, authority, *, require_clean, stage=None):
    """Keep the verified rows with the checkout that derived its stage from them."""
    baseline, blobs = current_authority(root) if authority is None else authority
    require(_current_git(root, "rev-parse", "HEAD").decode("ascii").strip() == head,
            "current_checkout_head_mismatch")
    history = current_history(root, P6_ACCEPTED_HEAD, head, (baseline, blobs))
    verified_stage = history[-1]["activation_stage"]
    require(stage is None or (type(stage) is int and stage == verified_stage), "current_stage_mismatch")
    stage = verified_stage
    owner = int(history[-1]["unit"][-2:])
    committed = _current_snapshot(root, head)
    index = {}
    for row in _current_git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if not row:
            continue
        info, tab, name = row.partition(b"\t")
        fields, path = info.decode("ascii").split(" "), name.decode("utf-8")
        require(tab and len(fields) == 3 and fields[2] == "0" and _current_path(path)
                and path not in index and _current_oid(fields[1]), "current_unmerged_or_malformed_index")
        index[path] = (fields[0], fields[1])
    missing = sorted({row[1] for row in index.values()} - set(blobs))
    blobs.update(_current_objects(root, missing, "blob"))
    def read_blob(oid):
        if oid not in blobs:
            blobs.update(_current_objects(root, [oid], "blob"))
        return blobs[oid]
    current_scope(baseline, index, read_blob, stage)
    unknown = _current_git(root, "ls-files", "--others", "--exclude-standard", "-z")
    paths = set(index) | {p.decode("utf-8") for p in unknown.split(b"\0") if p}
    actual, work_blobs = {}, dict(blobs)
    for path in sorted(paths):
        require(_current_path(path), "current_path_alias")
        target = Path(root) / path
        require(not any(p.is_symlink() for p in [target, *target.parents] if p != Path(root).parent),
                "current_linked_checkout_path")
        if not target.exists():
            continue
        info = target.stat()
        require(stat.S_ISREG(info.st_mode), "current_non_regular_checkout_path")
        require(info.st_size <= 8 * 1024 * 1024, "current_oversize_checkout_file")
        data = target.read_bytes()
        oid = git_blob(data)
        mode = ("100755" if info.st_mode & 0o111 else "100644") if os.name != "nt" else index.get(path, ("100644",))[0]
        actual[path], work_blobs[oid] = (mode, oid), data
    current_scope(baseline, actual, work_blobs.__getitem__, stage)
    for snapshot in (index, actual):
        for path in _P6_MIXED:
            _check_parts(path, committed[path], snapshot[path], work_blobs.__getitem__,
                         owner, _current_retained_parts)
        if not require_clean:
            require(all(path in P6_UNIT_PATHS[owner] for path in set(snapshot) | set(committed)
                        if snapshot.get(path) != committed.get(path)), "current_unit_path_not_allowed")
    if require_clean:
        require(index == committed and actual == committed, "current_dirty_checkout")
    return {"tracked_files": len(index), "worktree_files": len(actual),
            "clean": index == committed == actual, "frozen_files": len(set(baseline) - P6_PATHS),
            "refrozen_files": []}, history


def current_live_issues(path, source, stage=1):
    active = current_active(stage)
    if path not in active:
        return ["unapproved_live_module"]
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return ["invalid_python"]
    targets, import_issues = phase3_import_targets(path, tree)
    return sorted(set(_dependency_target_issues(path, targets, import_issues, active, stage=stage)
                      + _source_tree_effect_issues(path, tree, stage)))

def current_layer_issues(path, source, stage=1):
    active = current_active(stage)
    return (_dependency_issues(path, source, active, stage=stage) if path in active
            else _phase2_layer_issues(path, source))

def _module_analysis(path, source, stage):
    """Return immutable import targets and diagnostics for one exact source."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return None, ("invalid_python",)
    targets, import_issues = phase3_import_targets(path, tree)
    active = current_active(stage)
    if path in active:
        codes = (_dependency_target_issues(path, targets, import_issues, active, stage=stage)
                 + _source_tree_effect_issues(path, tree, stage))
    else:
        # Scaffold comparison removes docstrings from its own parse.
        codes = _phase2_layer_issues(path, source) + form_issues(path, source)
    return tuple(targets), tuple(codes)


def current_module_issues(sources, stage=1):
    """Always parse a standalone package check afresh."""
    return _module_issues(sources, stage, _module_analysis)


def _module_variant_issues(variants, stage):
    """Share only identical source analyses within one set of independent probes."""
    analyze = cache(_module_analysis)
    return [_module_issues(sources, stage, analyze) for sources in variants]


def _module_issues(sources, stage, analyze):
    """Recheck each package's inventory, pins, public surface and import graph."""
    active = current_active(stage)
    issues, decoded, targets_by_path = [], {}, {}
    invalid_cycle_source = False
    for path in sorted(set(sources) | set(EXPECTED_PATHS)):
        if path not in EXPECTED_PATHS:
            issues.append((path, "unexpected_module")); continue
        if path not in sources:
            issues.append((path, "missing_module")); continue
        raw = sources[path]
        if len(raw) > (262144 if path in active else 16384):
            issues.append((path, "oversize_module")); continue
        if path not in P6_ACTIVATION or stage < P6_ACTIVATION[path]:
            pin = P6_MODULE_PINS[path]
            if stage >= 5 and path in _C3_PROFILE:
                if hashlib.sha256(raw).hexdigest() != _C3_PROFILE[path][1]:
                    issues.append((path, "accepted_blob_changed"))
            elif git_blob(raw) != pin:
                issues.append((path, "accepted_blob_changed"))
        try:
            source = raw.decode("utf-8")
        except UnicodeDecodeError:
            issues.append((path, "invalid_utf8")); continue
        decoded[path] = source
        targets, codes = analyze(path, source, stage)
        if targets is None:
            invalid_cycle_source = True
        else:
            targets_by_path[path] = targets
        issues.extend((path, code) for code in codes)
    if "__init__.py" in decoded:
        try:
            tree = ast.parse(decoded["__init__.py"])
            exports = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                       and any(isinstance(target, ast.Name) and target.id == "__all__" for target in node.targets)]
            names = ("audit_bundle", "audit_file", "__version__", "AuditReport",
                     "AuditAbort", "AuditCancelled", "AuditUsageError")
            names += ("AuditReportSummary",)
            if exports != [names]:
                issues.append(("__init__.py", "current_public_exports_mismatch"))
        except (SyntaxError, ValueError, TypeError):
            issues.append(("__init__.py", "current_public_exports_mismatch"))
    cycle_issues = (["invalid_python"] if invalid_cycle_source
                    else _import_target_cycle_issues(targets_by_path))
    issues.extend(("src/" + PACKAGE, code) for code in cycle_issues)
    return sorted(set(issues))


def _current_module_sources(root, stage=1):
    """Inspect the actual source tree, including ignored files and links."""
    active = current_active(stage)
    source_root, package = Path(root) / "src", Path(root) / "src" / PACKAGE
    require(not source_root.is_symlink() and not package.is_symlink() and package.is_dir(),
            "current_missing_or_linked_package")
    directories = {p.split("/")[0] for p in EXPECTED_PATHS if "/" in p}
    sources = {}
    for directory, dirs, files in os.walk(package, followlinks=False):
        current = Path(directory)
        for name in list(dirs):
            child = current / name
            require(not child.is_symlink(), "current_linked_source_directory")
            if name == "__pycache__":
                require(all(p.is_file() and not p.is_symlink() and p.suffix == ".pyc" for p in child.iterdir()),
                        "current_unexpected_cache_entry")
                dirs.remove(name)
            else:
                require(child.relative_to(package).as_posix() in directories, "current_unexpected_source_directory")
        for name in files:
            path = current / name
            relative = path.relative_to(package).as_posix()
            require(not path.is_symlink() and path.is_file(), "current_non_regular_source_file")
            require(relative in EXPECTED_PATHS, "current_unexpected_source_file")
            with path.open("rb") as stream:
                sources[relative] = stream.read((262144 if relative in active else 16384) + 1)
    for child in source_root.iterdir():
        require(child.name == PACKAGE or (child.name == "source_integrity_toolkit.egg-info"
                and child.is_dir() and not child.is_symlink()), "current_unexpected_source_entry")
    return sources


def current_modules(root, stage=1):
    sources = _current_module_sources(root, stage)
    require(not current_module_issues(sources, stage), "current_module_boundary_failed")
    return len(sources)

def current_check_repository(root, stage=1):
    """Package inspection only; explicit stage never grants checkout authority."""
    try:
        active = current_active(stage)
        sources = _current_module_sources(root, stage)
        issues = [{"path": path, "code": code} for path, code in current_module_issues(sources, stage)]
    except (ValueError, OSError) as exc:
        return {"ok": False, "checked_modules": 0,
                "issues": [{"path": "src/" + PACKAGE, "code": str(exc)}]}
    return {"ok": not issues, "checked_modules": len(sources), "issues": issues,
            "activation_stage": stage, "promoted_modules": sorted(active),
            "protected_modules": len(EXPECTED_PATHS - active),
            "entry_byte_protected_modules": sum(p not in P6_ACTIVATION or stage < P6_ACTIVATION[p]
                                                  for p in EXPECTED_PATHS),
            "scope": "current package inspection only; no checkout authorization or analytical conformance claim"}

def current_collection(nodes, expected_files):
    require(type(nodes) in (list, tuple) and nodes and all(type(n) is str for n in nodes),
            "current_empty_or_invalid_collection")
    require(len(set(nodes)) == len(nodes), "current_duplicate_collection")
    require(all("::" in n and _current_path(n.split("::", 1)[0]) and
                re.fullmatch(r"tests/(?:contract|integration|scaffold|security|unit)/.+\.py", n.split("::", 1)[0])
                for n in nodes), "current_invalid_test_identity")
    require({n.split("::", 1)[0] for n in nodes} == set(expected_files), "current_test_file_omitted")


def current_junit(xml_bytes, nodes, successful_subtests):
    """Exact top-level identities; separately reconcile observed subtest events."""
    current_collection(nodes, {n.split("::", 1)[0] for n in nodes})
    expected = []
    for node in nodes:
        # Parameter text can itself contain '::'; only split the structural part.
        stem, bracket, parameter = node.partition("[")
        parts = stem.split("::")
        expected.append((".".join([parts[0][:-3].replace("/", "."), *parts[1:-1]]),
                         parts[-1] + bracket + parameter))
    require(len(set(expected)) == len(expected), "current_ambiguous_junit_identity")
    try:
        root = ET.fromstring(xml_bytes)
        require(root.tag == "testsuites" and len(root) > 0 and all(s.tag == "testsuite" for s in root),
                "current_invalid_junit_root")
        totals = {k: sum(int(s.attrib[k]) for s in root) for k in ("tests", "failures", "errors", "skipped")}
        require(all(re.fullmatch(r"0|[1-9][0-9]*", s.attrib[k]) for s in root for k in totals),
                "current_invalid_junit_count")
        cases = list(root.iter("testcase"))
        actual = [(case.get("classname"), case.get("name")) for case in cases]
        require(len(actual) == len(expected) and len(set(actual)) == len(actual) and set(actual) == set(expected),
                "current_junit_identity_mismatch")
        observed = {k: sum(len(list(root.iter(tag))) for tag in tags) for k, tags in (
            ("failures", ("failure",)), ("errors", ("error",)), ("skipped", ("skipped",)))}
        require(type(successful_subtests) is int and successful_subtests >= 0 and
                totals["tests"] == len(nodes) + successful_subtests, "current_subtest_count_mismatch")
        require(all(totals[k] == 0 and observed[k] == 0 for k in observed), "current_unsuccessful_test_evidence")
        return {"tests": len(nodes), "subtest_events": successful_subtests, "identities_match": True}
    except (ET.ParseError, KeyError, TypeError) as exc:
        raise ValueError("current_malformed_junit") from exc


def current_workflow(value):
    """Direct current CI security policy; no reverse Phase 1 transformation.

    Labels are descriptive. Security-bearing keys, stages and arguments are
    closed. The current driver resolves and records its risk profile itself.
    """
    try:
        require(set(value) == {"name", "on", "permissions", "concurrency", "jobs"}, "current_workflow_keys")
        require(value["on"] == {"pull_request": {"branches": ["main"],
            "types": ["opened", "synchronize", "reopened", "ready_for_review"]},
            "push": {"branches": ["main"]}}, "current_workflow_triggers")
        require(value["permissions"] == {"contents": "read"}, "current_workflow_permissions")
        require(value["concurrency"] == {"group": "phase3-${{ github.event.pull_request.number || github.ref }}",
                                        "cancel-in-progress": True}, "current_workflow_concurrency")
        require(set(value["jobs"]) == {"scaffold"}, "current_workflow_jobs")
        job = value["jobs"]["scaffold"]
        require(set(job) == {"name", "runs-on", "timeout-minutes", "strategy", "env", "defaults", "steps"},
                "current_workflow_job_keys")
        require(job["runs-on"] == "${{ matrix.os }}" and type(job["timeout-minutes"]) is int
                and job["timeout-minutes"] == 50, "current_workflow_budget")
        require(job["strategy"] == {"fail-fast": False, "matrix": {
            "os": ["ubuntu-24.04", "windows-2025"], "python": ["3.11", "3.13"]}}, "current_workflow_matrix")
        require(job["defaults"] == {"run": {"shell": "bash"}}, "current_workflow_shell")
        head = "${{ github.event.pull_request.head.sha || github.sha }}"
        require(job["env"] == {"PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INPUT": "1", "PYTHONUTF8": "1",
            "SIT_REVIEW_HEAD": head, "SIT_MATRIX_OS": "${{ matrix.os }}",
            "SIT_MATRIX_PYTHON": "${{ matrix.python }}"}, "current_workflow_environment")
        steps = job["steps"]
        require(type(steps) is list and len(steps) == 7, "current_workflow_steps")
        for step in steps:
            require(type(step.get("name")) is str and step["name"], "current_workflow_step_name")
        actual = [{k: v for k, v in s.items() if k != "name"} for s in steps]
        require(actual[0] == {"uses": "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
            "with": {"ref": head, "fetch-depth": 0, "persist-credentials": False, "submodules": False, "lfs": False}},
            "current_workflow_checkout")
        require(actual[1] == {"uses": "actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97",
            "with": {"python-version": "${{ matrix.python }}", "architecture": "x64", "check-latest": False,
                     "allow-prereleases": False}}, "current_workflow_python")
        driver = "python -B tests/scaffold/test_ci_contract.py --ci-stage "
        for i, stage in enumerate(("preflight", "prepare", "test"), 2):
            require(actual[i] == {"run": driver + stage}, "current_workflow_stage")
        require(actual[5] == {"if": "${{ always() }}", "run": driver + "evidence"}, "current_workflow_evidence")
        require(actual[6] == {"if": "${{ always() }}",
            "uses": "actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a",
            "with": {"name": "phase3-${{ matrix.os }}-py${{ matrix.python }}-${{ github.run_id }}-${{ github.run_attempt }}",
                "path": "${{ runner.temp }}/sit-p3/evidence/*.json\n${{ runner.temp }}/sit-p3/evidence/*.xml\n${{ runner.temp }}/sit-p3/evidence/*.log",
                "if-no-files-found": "error", "include-hidden-files": False, "overwrite": False, "retention-days": 14}},
            "current_workflow_upload")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("current_malformed_workflow") from exc


def current_local_state(root):
    """Read actual local commit provenance, allowing only its owned worktree edits."""
    head = _current_git(root, "rev-parse", "HEAD").decode("ascii").strip()
    authority = current_authority(root)
    checkout, rows = _checkout_with_history(root, head, authority, require_clean=False)
    current_deliverables(root, rows[-1]["activation_stage"])
    return {"clean": checkout["clean"], "unit": rows[-1]["unit"], "activation_stage": rows[-1]["activation_stage"],
            "head": head, "base": P6_ACCEPTED_HEAD}


def current_verify(root, event_name, event_json, review_head):
    """Explicit current entrypoint; no source records or environment grant scope."""
    context = current_context(event_name, event_json, review_head, root=root)
    authority = current_authority(root)
    history = current_history(root, context["base"], review_head, authority)
    stage = context["activation_stage"]
    checkout = current_checkout(root, review_head, authority, stage=stage)
    current_deliverables(root, stage)
    modules = current_modules(root, stage)
    current_workflow(json.loads((Path(root) / ".github/workflows/phase1-ci.yml").read_bytes(), object_pairs_hook=unique))
    return {"ok": True, **context, **checkout, "checked_modules": modules, "history": history}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--unit", choices=["P6-W%02d" % n for n in range(1, 11)])
    parser.add_argument("--stage", type=int, choices=range(1, 11))
    parser.add_argument("--event-name", choices=("pull_request", "push"))
    parser.add_argument("--event-file", type=Path)
    parser.add_argument("--head")
    parser.add_argument("--modules-only", action="store_true",
                        help="Inspect explicit-stage package bytes/effects without checkout authorization")
    args = parser.parse_args(argv)
    try:
        if args.modules_only:
            require(not any((args.event_name, args.event_file, args.head)), "current_external_context_required")
            stage = args.stage if args.stage is not None else int(args.unit[-2:]) if args.unit else 1
            require(args.unit is None or int(args.unit[-2:]) == stage, "current_stage_mismatch")
            result = current_check_repository(args.root, stage)
        else:
            require(args.stage is None and args.event_name and args.event_file and args.head,
                    "current_external_context_required")
            result = current_verify(args.root, args.event_name, args.event_file.read_bytes(), args.head)
            require(args.unit is None or args.unit == result["unit"], "current_unit_mismatch")
    except (ValueError, OSError, UnicodeError, SyntaxError) as exc:
        result = {"ok": False, "issues": [{"code": str(exc)}]}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())

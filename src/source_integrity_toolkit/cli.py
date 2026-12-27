# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Fixed local file command. Owner: RUNTIME_BOUNDARY."""
import sys

from .api import audit_file
from .contracts.constants import SCAFFOLD_VERSION
from .contracts.execution import AuditAbort, AuditCancelled, AuditUsageError

_HELP = """Source Integrity Toolkit

Usage:
  sit --help
  sit --version
  sit audit INPUT --output OUTPUT_DIR [--raw-file-digest] [--large-audit]

Audit a local JSON dossier on supported Linux systems. Use absolute paths.
OUTPUT_DIR must be new, with a private existing parent. A published directory
contains report.json and report.md. The optional SHA-256 covers the input bytes.
--large-audit explicitly selects the higher, fixed offline resource ceilings.
"""
_STATUS = {0: "Audit completed.", 2: "Input rejected.", 3: "Audit interrupted.",
           4: "Audit failed.", 64: "Invalid audit invocation.", 130: "Audit cancelled."}


def _audit(args):
    if len(args) < 4 or args[0] != "audit" or args[2] != "--output":
        return 64
    flags = args[4:]
    if flags not in ([], ["--raw-file-digest"], ["--large-audit"],
                     ["--raw-file-digest", "--large-audit"], ["--large-audit", "--raw-file-digest"]):
        return 64
    options = {"raw_file_digest": "--raw-file-digest" in flags}
    if "--large-audit" in flags:
        options["large_audit"] = True
    result = audit_file(args[1], args[3], options=options)
    return result.exit_code


def main(argv: list[str] | None = None) -> int:
    """One invocation and one constant response; never echo user values."""
    try:
        args = sys.argv[1:] if argv is None else argv
        if type(args) is not list or len(args) > 6 or any(type(a) is not str for a in args):
            code = 64
        elif args in ([], ["--help"], ["-h"], ["audit", "--help"], ["audit", "-h"]):
            print(_HELP, end="", flush=True)
            return 0
        elif args == ["--version"]:
            print(f"source-integrity-toolkit {SCAFFOLD_VERSION}", flush=True)
            return 0
        else:
            try:
                code = _audit(args)
            except AuditUsageError:
                code = 64
            except AuditAbort as error:
                code = 3 if error.reason_code == "resource_limit_reached" else 4
            except (AuditCancelled, KeyboardInterrupt):
                code = 130
            except Exception:
                code = 4
        print(_STATUS[code], file=sys.stderr if code else sys.stdout, flush=True)
        return code
    except KeyboardInterrupt:
        return 130
    except Exception:
        return 4


if __name__ == "__main__":
    raise SystemExit(main())

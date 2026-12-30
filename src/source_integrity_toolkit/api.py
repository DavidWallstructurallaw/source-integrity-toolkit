# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Public in-memory and Linux file audit composition.

Owner: RUNTIME_BOUNDARY. Trusted invocation options are checked before the
dossier reaches the existing bounded runtime.
"""

from dataclasses import InitVar, dataclass

from .contracts.execution import AuditUsageError, AuditAbort, AuditCancelled, _FileTransport
from .contracts.report import AuditReport
from .runtime.boundary import _audit_value, _file_transaction


def audit_bundle(bundle: object, *, options: object = None) -> AuditReport:
    """Audit an in-memory dossier and return its complete immutable report.

    The optional exact dict accepts large_audit (bool) and raw_file_digest
    (False only). No caller-supplied limits or callbacks. The fixed larger
    profile applies only after successful admission and planning.
    """
    large = False
    if options is not None:
        if type(options) is not dict or len(options) > 2:
            raise AuditUsageError() from None
        # Do not look up untrusted keys, even for a two-option request.
        for key, value in options.items():
            if type(key) is not str or type(value) is not bool:
                raise AuditUsageError() from None
            if key == "large_audit":
                large = value
            elif key != "raw_file_digest" or value:
                raise AuditUsageError() from None
    if large:
        return _audit_value(bundle, large_audit=True)
    return _audit_value(bundle)


class _SummarySeal:
    __slots__ = ()


@dataclass(frozen=True, slots=True, eq=False, repr=False)
class AuditReportSummary:
    """Immutable delivery outcome. Publication is separate from analysis."""
    document: AuditReport
    publication_state: str
    exit_code: int
    _seal: InitVar[object] = None

    def __post_init__(self, _seal):
        if type(_seal) is not _SummarySeal or type(self.document) is not AuditReport:
            raise TypeError("AuditReportSummary is delivered only by audit_file.")

    def __init_subclass__(cls, **kwargs):
        raise TypeError("AuditReportSummary cannot be subclassed.")

    def __repr__(self):
        return "AuditReportSummary()"


def audit_file(
    input_path: object, output_directory: object, *, options: object = None
) -> AuditReportSummary:
    """Audit an absolute Linux path and commit a new private report directory.

    Pass exact strings and optionally {"raw_file_digest": True}. The target
    must not exist. Invalid invocations raise AuditUsageError. AuditAbort and
    AuditCancelled carry the known input and publication states.
    """
    try:
        result = _file_transaction(input_path, output_directory, options)
    except (AuditAbort, AuditCancelled) as exc:
        error = (AuditCancelled(exc.input_validation_state, exc.publication_state, _origin=_FileTransport)
                 if type(exc) is AuditCancelled else AuditAbort(
                     exc.processing_state, exc.input_validation_state, exc.reason_code,
                     exc.publication_state, _origin=_FileTransport))
    else:
        return AuditReportSummary(*result, _seal=_SummarySeal())
    raise error from None

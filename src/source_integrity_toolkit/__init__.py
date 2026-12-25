# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Source Integrity Toolkit: in-memory and Linux file auditing.

audit_bundle delivers an immutable report with completed JSON and Markdown
encodings. File audits can publish a private pair under a new directory.
Importing this package does not start an audit.
"""

from .api import audit_bundle, audit_file, AuditReportSummary
from .contracts.constants import SCAFFOLD_VERSION as __version__
from .contracts.execution import AuditAbort, AuditCancelled, AuditUsageError
from .contracts.report import AuditReport

__all__ = ("audit_bundle", "audit_file", "__version__", "AuditReport", "AuditAbort", "AuditCancelled", "AuditUsageError", "AuditReportSummary")

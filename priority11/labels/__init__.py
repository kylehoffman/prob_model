"""Independent pure-Python future-path labeler for Priority 11B."""

from .coverage import Coverage, coverage_record, fake_path, fake_segment, verify_coverage
from .labeler import (
    LabelConflictError,
    label,
    label_batch,
    label_with_diagnostics,
)

__all__ = [
    "Coverage", "coverage_record", "fake_path", "fake_segment", "verify_coverage",
    "LabelConflictError",
    "label",
    "label_batch",
    "label_with_diagnostics",
]

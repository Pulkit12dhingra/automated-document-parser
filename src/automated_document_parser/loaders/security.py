"""Configurable resource limits for untrusted document files."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FileResourceLimits:
    """Resource caps applied before parsing local files.

    Defaults cap input files at 100 MiB and DOCX archives at 10,000 members,
    512 MiB total uncompressed size, and a 1,000:1 compression ratio. Set an
    individual field to ``None`` to disable that cap, or pass ``None`` as the
    ``resource_limits`` argument to ``FileLoader`` to disable all preflight
    limits. Applications should tune these values to their document workload.
    """

    max_file_size_bytes: int | None = 100 * 1024 * 1024
    max_docx_uncompressed_bytes: int | None = 512 * 1024 * 1024
    max_docx_members: int | None = 10_000
    max_docx_compression_ratio: float | None = 1_000.0

    def __post_init__(self) -> None:
        for name in (
            "max_file_size_bytes",
            "max_docx_uncompressed_bytes",
            "max_docx_members",
        ):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 1
            ):
                raise ValueError(f"{name} must be a positive integer or None")
        ratio = self.max_docx_compression_ratio
        if ratio is not None and (
            isinstance(ratio, bool)
            or not isinstance(ratio, (int, float))
            or not math.isfinite(ratio)
            or ratio <= 0
        ):
            raise ValueError(
                "max_docx_compression_ratio must be positive and finite or None"
            )


DEFAULT_FILE_RESOURCE_LIMITS = FileResourceLimits()

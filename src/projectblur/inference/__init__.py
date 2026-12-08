"""Shared inference runtime for ProjectBlur (DEC-010).

Standardizes on ONNX Runtime with a selectable execution provider. The public
surface is intentionally small and fail-safe: resolving a provider preference
never raises and always yields a runnable list ending in CPU.
"""

from .execution_providers import (
    CPU_PROVIDER,
    ExecutionPreference,
    available_providers,
    create_session,
    describe,
    resolve_providers,
)

__all__ = [
    "CPU_PROVIDER",
    "ExecutionPreference",
    "available_providers",
    "create_session",
    "describe",
    "resolve_providers",
]

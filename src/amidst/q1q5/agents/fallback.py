"""Map a service failure to a reason understood by the workbench."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from amidst.q1q5 import agent_service as ag


def fallback_code(record: ag.DecisionRecord) -> str:
    """agent_service fallback reason -> the contract's closed ``fallback_reason`` list (§8)."""
    reason = record.fallback_reason or ''
    if reason == 'NO_TRANSPORT':
        return 'MODE_NOT_AUTHORIZED'
    if reason.startswith('INVALID_RESPONSE'):
        return 'INVALID_RESPONSE'
    err = (record.error or '').upper()
    if reason in ('TRANSPORT:TimeoutError', 'TRANSPORT:timeout') or err == 'TIMEOUT':
        return 'PROVIDER_TIMEOUT'
    if reason == 'TRANSPORT:PermissionError' or err in ('GUARD_NOT_APPROVED', 'NO_API_KEY', 'MODEL_NOT_ENABLED', 'DENIED') \
            or err.startswith('GUARD_DENIED') or err.startswith('BUDGET') or err.startswith('DAILY') or err.startswith('MAX_'):
        return 'MODE_NOT_AUTHORIZED'
    return 'PROVIDER_UNAVAILABLE'

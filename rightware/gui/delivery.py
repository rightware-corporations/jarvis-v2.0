"""Delivery launcher guard for the existing P1 single-operator task controller.

The GUI task controller, pending approval and last outcome are process-global.
Until that state is owner-scoped, only one synthetic operator is admitted.
No change to the existing access-window or tool authorization policy.
"""
import re


def validate_trial_scope(owners: str, static_owner: str | None, public_origin: str | None) -> None:
    # No public/private tunnel task activation in this delivery increment.
    # Local loopback only, using one explicitly declared synthetic owner.
    if public_origin is not None:
        raise ValueError("P1 presentation trial is loopback-only; private task access not approved")
    if static_owner is not None or not isinstance(owners, str):
        raise ValueError("P1 requires a single declared synthetic operator (--donos)")
    if re.fullmatch(r"[a-z][a-z0-9_-]{0,31}=lab:[a-zA-Z0-9_.-]{1,48}", owners) is None:
        raise ValueError("P1 requires exactly one synthetic operator, e.g. --donos operador=lab:operador")

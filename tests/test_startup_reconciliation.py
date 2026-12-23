"""Startup reconciliation: a setpoint changed on the device while HA was down.

At startup the core restores its own setpoint and, right after refreshing its
managers, pushes it to the equipments. The policy uses that refresh to adopt a
setpoint the device reports and that differs from what the core had sent before
the shutdown, so a manual change made while Home Assistant was offline is not
overwritten.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest

from custom_components.vtherm_follow_device_changes import manager as manager_module
from custom_components.vtherm_follow_device_changes.const import (
    DEMAND_ORIGIN,
    VERDICT_IGNORED,
    VERDICT_OUT_OF_BOUNDS,
)

from test_policy import policy  # noqa: F401  pylint: disable=unused-import


@dataclass
class Diagnostic:
    """The facts of one equipment, as ``UnderlyingDiagnosticState`` states them."""

    entity_id: str = "climate.device"
    observed_target_temperature: float | None = 8.0
    observed_hvac_mode: str | None = "heat"
    target_temperature_step: float | None = 0.5
    is_initialized: bool = True
    is_available: bool = True


@dataclass
class StoredState:
    """The thermostat state Home Assistant dumped at shutdown."""

    state: str = "heat"
    attributes: dict[str, Any] = field(
        default_factory=lambda: {"temperature": 22.0, "regulated_target_temperature": 22.0}
    )


@pytest.fixture
def stored(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Control what the restore-state cache returns for the thermostat."""
    holder: dict[str, Any] = {"state": StoredState()}
    monkeypatch.setattr(
        manager_module, "_last_stored_state", lambda hass, entity_id: holder["state"]
    )
    return holder


def _prepare(policy: Any, *diagnostics: Diagnostic) -> tuple[Any, Any]:  # noqa: F811
    manager, thermostat = policy()
    thermostat.underlying_diagnostics = diagnostics or (Diagnostic(),)
    thermostat.min_temp = 5.0
    thermostat.max_temp = 30.0
    return manager, thermostat


async def test_a_setpoint_changed_while_offline_is_adopted(policy: Any, stored: Any) -> None:  # noqa: F811
    manager, thermostat = _prepare(policy)

    assert await manager.refresh_state() is False

    assert len(thermostat.demands) == 1
    demand = thermostat.demands[0]
    assert demand.origin == DEMAND_ORIGIN
    assert demand.target_temperature == 8.0
    assert demand.as_manual_gesture is True
    assert demand.echo_of_device_state is True
    assert demand.expected_revision == thermostat.intention_revision


async def test_the_reconciliation_runs_only_once(policy: Any, stored: Any) -> None:  # noqa: F811
    manager, thermostat = _prepare(policy)

    await manager.refresh_state()
    await manager.refresh_state()

    assert len(thermostat.demands) == 1


async def test_a_device_still_holding_the_sent_setpoint_is_not_adopted(policy: Any, stored: Any) -> None:  # noqa: F811
    manager, thermostat = _prepare(policy, Diagnostic(observed_target_temperature=22.0))

    await manager.refresh_state()

    assert thermostat.demands == []


async def test_the_regulated_setpoint_is_the_reference(policy: Any, stored: Any) -> None:  # noqa: F811
    # With self-regulation the device received 23.5, not the 22 target: holding
    # 23.5 is not a change.
    stored["state"] = StoredState(
        attributes={"temperature": 22.0, "regulated_target_temperature": 23.5}
    )
    manager, thermostat = _prepare(policy, Diagnostic(observed_target_temperature=23.5))

    await manager.refresh_state()

    assert thermostat.demands == []


async def test_a_change_within_the_ambiguity_tolerance_is_not_adopted(policy: Any, stored: Any) -> None:  # noqa: F811
    manager, thermostat = _prepare(policy, Diagnostic(observed_target_temperature=22.5))

    await manager.refresh_state()

    assert thermostat.demands == []


@pytest.mark.parametrize(
    "case",
    [
        "switch_off",
        "no_stored_state",
        "stored_off",
        "requested_off",
        "device_off",
        "not_initialized",
        "unavailable",
        "not_accepting",
        "budget_exhausted",
    ],
)
async def test_nothing_is_adopted_when_a_guard_fails(policy: Any, stored: Any, case: str) -> None:  # noqa: F811
    diagnostic = Diagnostic()
    manager, thermostat = _prepare(policy, diagnostic)
    if case == "switch_off":
        manager._gate_entity().is_on = False  # pylint: disable=protected-access
    elif case == "no_stored_state":
        stored["state"] = None
    elif case == "stored_off":
        stored["state"] = StoredState(state="off")
    elif case == "requested_off":
        thermostat.requested_hvac_mode = "off"
    elif case == "device_off":
        diagnostic.observed_hvac_mode = "off"
    elif case == "not_initialized":
        diagnostic.is_initialized = False
    elif case == "unavailable":
        diagnostic.is_available = False
    elif case == "not_accepting":
        thermostat.accepts_external_demands = False
    elif case == "budget_exhausted":
        manager.budget.maximum = 0

    await manager.refresh_state()

    assert thermostat.demands == []


async def test_equipments_disagreeing_offline_are_not_adopted(policy: Any, stored: Any) -> None:  # noqa: F811
    manager, thermostat = _prepare(
        policy,
        Diagnostic("climate.a", observed_target_temperature=8.0),
        Diagnostic("climate.b", observed_target_temperature=18.0),
    )

    await manager.refresh_state()

    assert thermostat.demands == []
    assert manager.last_decision["verdict"] == VERDICT_IGNORED


async def test_one_moved_equipment_among_several_is_adopted(policy: Any, stored: Any) -> None:  # noqa: F811
    manager, thermostat = _prepare(
        policy,
        Diagnostic("climate.a", observed_target_temperature=8.0),
        Diagnostic("climate.b", observed_target_temperature=22.0),
    )

    await manager.refresh_state()

    assert [d.target_temperature for d in thermostat.demands] == [8.0]


async def test_an_out_of_bounds_value_is_refused(policy: Any, stored: Any) -> None:  # noqa: F811
    manager, thermostat = _prepare(policy, Diagnostic(observed_target_temperature=3.0))

    await manager.refresh_state()

    assert thermostat.demands == []
    assert manager.last_decision["verdict"] == VERDICT_OUT_OF_BOUNDS


async def test_a_failure_never_reaches_the_thermostat(policy: Any, stored: Any) -> None:  # noqa: F811
    manager, thermostat = _prepare(policy)
    thermostat.raise_on_demand = RuntimeError("boom")

    assert await manager.refresh_state() is False

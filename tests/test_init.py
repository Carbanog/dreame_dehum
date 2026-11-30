"""Setup, entities and commands against a fake cloud."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, issue_registry as ir
import pytest

from custom_components.dreame_dehum.api import AuthFailed, CannotConnect, RateLimited
from custom_components.dreame_dehum.const import DOMAIN, MAX_FAILED_POLLS, MAX_MISSED_POLLS
from custom_components.dreame_dehum.device import NotAllowed
from custom_components.dreame_dehum.diagnostics import async_get_config_entry_diagnostics

from .conftest import FakeCloud, device_record, make_entry

HUMIDITY_SENSOR = "sensor.test_dehumidifier_humidity"


async def _setup(hass: HomeAssistant, entry=None):
    entry = entry or make_entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_setup_retains_sensors_and_loads_dd20_controls(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert cloud.addresses_read == {
        (2, 1),
        (2, 3),
        (2, 4),
        (2, 5),
        (2, 6),
        (2, 10),
        (3, 2),
        (4, 1),
        (5, 1),
        (7, 1),
        (7, 2),
        (7, 6),
        (7, 7),
    }

    registered = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(registered) == 25
    assert {entity.entity_id.partition(".")[0] for entity in registered} == {
        "sensor",
        "binary_sensor",
        "switch",
        "select",
        "number",
    }
    assert hass.states.get(HUMIDITY_SENSOR).state == "70"
    assert hass.states.get("sensor.test_dehumidifier_target_humidity").state == "55"
    assert hass.states.get("sensor.test_dehumidifier_mode").state == "custom"
    assert hass.states.get("sensor.test_dehumidifier_fan_speed").state == "low"
    assert hass.states.get("binary_sensor.test_dehumidifier_plasma").state == "on"
    assert not cloud.writes


async def test_refresh_updates_the_mode_and_timer(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass)
    cloud.values.update({(2, 3): 1, (7, 1): 1, (7, 2): 1})
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.test_dehumidifier_mode").state == "sleep"
    assert hass.states.get("binary_sensor.test_dehumidifier_timer_active").state == "on"
    assert hass.states.get("sensor.test_dehumidifier_timer_duration").state == "1"
    assert not cloud.writes


async def test_power_sensors_report_preheating_and_keep_unknown_distinct(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass)
    power = "binary_sensor.test_dehumidifier_power"
    power_state = "sensor.test_dehumidifier_power_state"

    for code, binary_state, enum_state in (
        (2, "off", "off"),
        (3, "on", "preheating"),
        (1, "on", "on"),
        (0, "unknown", "unknown"),
        (True, "unknown", "unknown"),
    ):
        cloud.values[(2, 1)] = code
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(power).state == binary_state
        assert hass.states.get(power_state).state == enum_state

    assert not cloud.writes


@pytest.mark.parametrize(
    ("domain", "service", "name", "data", "command"),
    [
        ("switch", "turn_off", "power_control", {}, (2, 1, 2)),
        ("switch", "turn_on", "power_control", {}, (2, 1, 1)),
        ("select", "select_option", "set_mode", {"option": "sleep"}, (2, 3, 1)),
        ("select", "select_option", "set_fan_speed", {"option": "high"}, (2, 4, 1)),
        ("number", "set_value", "set_target_humidity", {"value": 65}, (2, 5, 65)),
        ("number", "set_value", "set_timer", {"value": 4}, (7, 2, 4)),
        ("number", "set_value", "set_timer", {"value": 0}, (7, 1, 0)),
        ("switch", "turn_on", "automatic_drying_control", {}, (2, 6, 1)),
        ("switch", "turn_on", "air_drying_control", {}, (2, 10, 1)),
        ("switch", "turn_off", "key_tone_control", {}, (4, 1, 0)),
        ("switch", "turn_on", "child_lock_control", {}, (5, 1, 1)),
        ("switch", "turn_off", "plasma_control", {}, (7, 6, 0)),
        ("switch", "turn_off", "swing_control", {}, (7, 7, 0)),
    ],
)
async def test_dd20_controls_send_only_the_selected_setting(
    hass: HomeAssistant,
    cloud: FakeCloud,
    domain: str,
    service: str,
    name: str,
    data: dict,
    command: tuple[int, int, int],
) -> None:
    entry = await _setup(hass)
    entity_id = f"{domain}.test_dehumidifier_{name}"
    before = hass.states.get(entity_id)
    assert before is not None
    assert not cloud.writes

    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)
    assert cloud.writes == [("set", *command)]
    assert ("get", (command[:2],)) in cloud.calls
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert cloud.writes == [("set", *command)]


async def test_manual_controls_follow_confirmed_mode(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass)
    coordinator = entry.runtime_data
    fan = "select.test_dehumidifier_set_fan_speed"
    target = "number.test_dehumidifier_set_target_humidity"
    for mode in (0, 1, 2, None, 3):
        cloud.values[(2, 3)] = mode
        await coordinator.async_refresh()
        assert (hass.states.get(fan).state != STATE_UNAVAILABLE) is (mode == 3)
        assert (hass.states.get(target).state != STATE_UNAVAILABLE) is (mode == 3)
        assert hass.states.get("sensor.test_dehumidifier_fan_speed").state == "low"
        assert hass.states.get("sensor.test_dehumidifier_target_humidity").state == "55"
        if mode != 3:
            with pytest.raises(NotAllowed, match="Custom mode"):
                await coordinator.device.set_fan_speed(coordinator.data, 1)
            with pytest.raises(NotAllowed, match="Custom mode"):
                await coordinator.device.set_target_humidity(coordinator.data, 65)
    assert not cloud.writes


async def test_rapid_switch_commands_are_spaced_without_replays(hass: HomeAssistant, cloud: FakeCloud) -> None:
    await _setup(hass)
    entity_id = "switch.test_dehumidifier_swing_control"
    with (
        patch("custom_components.dreame_dehum.device.MIN_WRITE_INTERVAL", 3),
        patch("custom_components.dreame_dehum.device.monotonic", side_effect=[100, 100, 101, 103]),
        patch("custom_components.dreame_dehum.device.sleep", new_callable=AsyncMock) as wait,
    ):
        await hass.services.async_call("switch", "turn_off", {"entity_id": entity_id}, blocking=True)
        wait.assert_not_awaited()
        await hass.services.async_call("switch", "turn_on", {"entity_id": entity_id}, blocking=True)
        wait.assert_awaited_once_with(2)
    assert cloud.writes == [("set", 7, 7, 0), ("set", 7, 7, 1)]
    assert hass.states.get(entity_id).state == "on"


async def test_air_drying_requires_a_running_unit(hass: HomeAssistant, cloud: FakeCloud) -> None:
    cloud.values[(2, 1)] = 2
    await _setup(hass)
    with pytest.raises(HomeAssistantError, match="can only be started"):
        await hass.services.async_call(
            "switch", "turn_on", {"entity_id": "switch.test_dehumidifier_air_drying_control"}, blocking=True
        )
    assert not cloud.writes


async def test_location_property_is_never_read(hass: HomeAssistant, cloud: FakeCloud) -> None:
    await _setup(hass)
    # 7/3 holds the place name set in the app.
    assert (7, 3) not in cloud.addresses_read


async def test_private_properties_are_not_polled_or_exported(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass)
    registry = er.async_get(hass)
    assert not any(e.unique_id.endswith(("unknown_6_4", "unknown_7_5")) for e in registry.entities.values())
    assert not ({(1, 5), (6, 4), (7, 3), (7, 5)} & cloud.addresses_read)
    assert await async_get_config_entry_diagnostics(hass, entry) == {
        "profile": {"model": "dreame.dehum.u2512", "status": "mapped"}
    }


async def test_device_info(hass: HomeAssistant, cloud: FakeCloud) -> None:
    from homeassistant.helpers import device_registry as dr

    entry = await _setup(hass)
    # The lookup by entry works on every supported Home Assistant version.
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert (DOMAIN, "123456789") in device.identifiers
    assert device.model == "DD20"
    assert device.model_id == "dreame.dehum.u2512"
    assert device.sw_version == "1.0.0_0001"
    assert device.serial_number is None
    assert not device.connections


async def test_initial_offline_device_loads_and_recovers(hass: HomeAssistant, cloud: FakeCloud) -> None:
    cloud.read_error = CannotConnect("down")
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(HUMIDITY_SENSOR).state == STATE_UNAVAILABLE
    assert hass.states.get("number.test_dehumidifier_set_timer").state == STATE_UNAVAILABLE

    cloud.read_error = None
    await entry.runtime_data.async_refresh()
    assert hass.states.get(HUMIDITY_SENSOR).state == "70"
    assert float(hass.states.get("number.test_dehumidifier_set_timer").state) == 0


async def test_partial_read_keeps_other_entities_current_and_recovers_grace(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    entry = await _setup(hass)
    coordinator = entry.runtime_data
    swing = "switch.test_dehumidifier_swing_control"
    cloud.values[(3, 2)] = 66
    cloud.read_errors[(7, 7)] = CannotConnect("batch failed")
    for _ in range(MAX_MISSED_POLLS):
        await coordinator.async_refresh()
        assert hass.states.get(swing).state == "on"
    await coordinator.async_refresh()
    assert hass.states.get(HUMIDITY_SENSOR).state == "66"
    assert hass.states.get(swing).state == STATE_UNAVAILABLE

    cloud.read_errors.clear()
    await coordinator.async_refresh()
    cloud.read_errors[(7, 7)] = CannotConnect("batch failed again")
    await coordinator.async_refresh()
    assert hass.states.get(swing).state == "on"


async def test_poll_stops_after_rate_limit(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass)
    cloud.calls.clear()
    cloud.read_errors[(2, 1)] = RateLimited("HTTP 429")
    await entry.runtime_data.async_refresh()
    assert len(cloud.calls) == 1
    assert hass.states.get(HUMIDITY_SENSOR).state == "70"


async def test_write_reports_confirmed_child_lock_and_ignores_stale_swing(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    entry = await _setup(hass)
    child_lock = "switch.test_dehumidifier_child_lock_control"
    swing = "switch.test_dehumidifier_swing_control"
    await hass.services.async_call("switch", "turn_on", {"entity_id": child_lock}, blocking=True)
    assert hass.states.get(child_lock).state == "on"

    read = cloud.get_properties

    async def read_with_stale_swing(did, host, addresses):
        if addresses == [(7, 7)]:
            return {(7, 7): 1}
        return await read(did, host, addresses)

    with patch.object(cloud, "get_properties", side_effect=read_with_stale_swing):
        await hass.services.async_call("switch", "turn_off", {"entity_id": swing}, blocking=True)
    assert hass.states.get(swing).state == "on"
    await entry.runtime_data.async_refresh()
    assert hass.states.get(swing).state == "off"
    assert cloud.writes == [("set", 5, 1, 1), ("set", 7, 7, 0)]


async def test_other_dreame_devices_do_not_affect_dd20(hass: HomeAssistant, cloud: FakeCloud) -> None:
    cloud.devices.insert(0, device_record(model="dreame.airp.test", did="987654321", name="Test Purifier"))
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(HUMIDITY_SENSOR).state == "70"
    assert not cloud.writes


async def test_short_cloud_outage_keeps_last_values(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass)
    coordinator = entry.runtime_data
    cloud.read_error = CannotConnect("down")
    for _ in range(MAX_FAILED_POLLS):
        await coordinator.async_refresh()
        assert hass.states.get(HUMIDITY_SENSOR).state != STATE_UNAVAILABLE
    await coordinator.async_refresh()
    assert hass.states.get(HUMIDITY_SENSOR).state == STATE_UNAVAILABLE
    cloud.read_error = None
    await coordinator.async_refresh()
    assert hass.states.get(HUMIDITY_SENSOR).state != STATE_UNAVAILABLE


async def test_rejected_account_starts_reauth(hass: HomeAssistant, cloud: FakeCloud) -> None:
    cloud.read_error = AuthFailed("bad")
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_unsupported_model_raises_issue(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass, make_entry(model="dreame.dehum.unknown"))
    assert entry.state is ConfigEntryState.LOADED
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"unsupported_model_{entry.entry_id}")
    assert not cloud.calls
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_unload(hass: HomeAssistant, cloud: FakeCloud) -> None:
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED

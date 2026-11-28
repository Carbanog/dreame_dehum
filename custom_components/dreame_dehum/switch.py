"""Optional DD20 power switch for hardware validation."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DreameDehumConfigEntry
from .entity import DreameDehumEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DreameDehumConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the switch only when the exact profile allows power writes."""
    coordinator = entry.runtime_data
    power = coordinator.device.profile.prop("power")
    if power and power.writable:
        async_add_entities([DreameDehumSwitch(coordinator, power.key)])


class DreameDehumSwitch(DreameDehumEntity, SwitchEntity):
    """The DD20 power control."""


    @property
    def is_on(self) -> bool | None:
        value = self.raw_value
        power = self.profile.prop("power")
        if type(value) is int and power and power.options and (state := power.options.get(value)) is not None:
            return state != "off"
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_command(self.device.set_power(True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_command(self.device.set_power(False))

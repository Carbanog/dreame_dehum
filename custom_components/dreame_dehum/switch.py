"""DD20 on/off controls."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DreameDehumConfigEntry, DreameDehumCoordinator
from .entity import DreameDehumEntity
from .profiles import Kind, Prop

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DreameDehumConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Expose two-way binary controls declared by the exact profile."""
    coordinator = entry.runtime_data
    async_add_entities(
        DreameDehumSwitch(coordinator, prop)
        for prop in coordinator.device.profile.of_kind(Kind.BINARY_SENSOR)
        if prop.values is not None and len(prop.values) == 2
    )


class DreameDehumSwitch(DreameDehumEntity, SwitchEntity):
    """The power switch or a reversible DD20 setting."""

    def __init__(self, coordinator: DreameDehumCoordinator, prop: Prop) -> None:
        super().__init__(coordinator, prop.key)
        self._power_states = prop.options if prop.key == "power" else None

    @property
    def is_on(self) -> bool | None:
        value = self.raw_value
        if self._power_states is not None:
            state = self._power_states.get(value) if type(value) is int else None
            return state != "off" if state is not None else None
        return bool(value) if isinstance(value, (int, bool)) and value in (0, 1) else None

    async def _async_set_switch(self, on: bool) -> None:
        if self._key == "power":
            await self.coordinator.async_command(lambda: self.device.set_power(on))
        elif self._key == "air_drying":
            await self.coordinator.async_command(lambda: self.device.set_air_drying(self.data, on))
        else:
            await self.coordinator.async_write(self._key, int(on))

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_set_switch(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_set_switch(False)

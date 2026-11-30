"""Operating mode and fan speed controls."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DreameDehumConfigEntry, DreameDehumCoordinator
from .entity import DreameDehumEntity
from .profiles import Kind

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DreameDehumConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add a select for each writable property with named options."""
    coordinator = entry.runtime_data
    async_add_entities(
        DreameDehumSelect(coordinator, prop.key)
        for prop in coordinator.device.profile.props
        if prop.kind in (Kind.MODE, Kind.SELECT) and prop.writable and prop.options
    )


class DreameDehumSelect(DreameDehumEntity, SelectEntity):
    """One setting with named options."""

    def __init__(self, coordinator: DreameDehumCoordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._values = dict(coordinator.device.profile.prop(key).options or {})  # type: ignore[union-attr]
        self._attr_options = list(self._values.values())

    @property
    def available(self) -> bool:
        return super().available and (self._key != "fan_speed" or self.device.is_manual_mode(self.data))

    @property
    def current_option(self) -> str | None:
        value = self.raw_value
        return self._values.get(value) if type(value) is int else None

    async def async_select_option(self, option: str) -> None:
        value = next(v for v, name in self._values.items() if name == option)
        if self._key == "fan_speed":
            # The user selects Custom mode explicitly before adjusting the fan.
            await self.coordinator.async_command(lambda: self.device.set_fan_speed(self.data, value))
        else:
            await self.coordinator.async_write(self._key, value)

"""Target humidity and timer controls."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DreameDehumConfigEntry, DreameDehumCoordinator
from .entity import DreameDehumEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DreameDehumConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add controls for the humidity target and the timer."""
    coordinator = entry.runtime_data
    prop = coordinator.device.profile.prop("timer_hours")
    if prop and prop.writable:
        async_add_entities([DreameDehumTimer(coordinator)])
    target = coordinator.device.profile.prop("target_humidity")
    if target and target.values:
        async_add_entities([DreameDehumHumidityTarget(coordinator, target.values)])


class DreameDehumTimer(DreameDehumEntity, NumberEntity):
    """Hours until the dehumidifier switches itself off; 0 means no timer."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: DreameDehumCoordinator) -> None:
        super().__init__(coordinator, "timer_hours")
        values = coordinator.device.profile.prop("timer_hours").values  # type: ignore[union-attr]
        self._attr_native_min_value = 0
        self._attr_native_max_value = max(values)  # type: ignore[arg-type]

    @property
    def available(self) -> bool:
        # The unit may leave the hours out while no timer runs; that means 0.
        return self.coordinator.last_update_success and ("timer_on" in self.data or "timer_hours" in self.data)

    @property
    def native_value(self) -> float | None:
        if self.data.get("timer_on") == 0:
            return 0
        value = self.raw_value
        return value if type(value) is int and 1 <= value <= self.native_max_value else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_command(lambda: self.device.set_timer(int(value)))


class DreameDehumHumidityTarget(DreameDehumEntity, NumberEntity):
    """The DD20 humidity setting in Custom mode."""

    _attr_device_class = NumberDeviceClass.HUMIDITY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: DreameDehumCoordinator, values: frozenset[int]) -> None:
        super().__init__(coordinator, "target_humidity")
        self._attr_native_min_value = min(values)
        self._attr_native_max_value = max(values)
        self._attr_native_step = self.profile.humidity_step

    @property
    def available(self) -> bool:
        return super().available and self.device.is_manual_mode(self.data)

    @property
    def native_value(self) -> float | None:
        value = self.raw_value
        return value if type(value) is int and self.native_min_value <= value <= self.native_max_value else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_command(lambda: self.device.set_target_humidity(self.data, value))

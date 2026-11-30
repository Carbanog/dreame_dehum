"""One dehumidifier, seen through its profile.

Every read and write goes through here, and anything the profile doesn't
declare is refused before it reaches the cloud. Entities never talk to
DreameCloud directly.
"""

from __future__ import annotations

from asyncio import sleep
from time import monotonic
from typing import Any

from .api import AuthFailed, DreameCloud, DreameError, RateLimited
from .const import MIN_WRITE_INTERVAL, READ_BATCH_SIZE
from .profiles import Kind, Profile


class NotAllowed(Exception):
    """The profile doesn't allow this command."""


class DreameDevice:
    """Guarded access to one device."""

    def __init__(self, cloud: DreameCloud, profile: Profile, did: str, host: str | None) -> None:
        self.cloud = cloud
        self.profile = profile
        self.did = did
        self.host = host
        self._next_write_at = 0.0

    async def read_all(self) -> dict[str, Any]:
        """Read every property in the profile, keyed by property key."""
        props = self.profile.props
        raw: dict[tuple[int, int], Any] = {}
        last_error: DreameError | None = None
        for start in range(0, len(props), READ_BATCH_SIZE):
            batch = [p.address for p in props[start : start + READ_BATCH_SIZE]]
            try:
                raw.update(await self.cloud.get_properties(self.did, self.host, batch))
            except AuthFailed:
                raise
            except RateLimited as err:
                last_error = err
                break
            except DreameError as err:
                last_error = err
        if not raw and last_error:
            raise last_error
        return {p.key: raw[p.address] for p in props if p.address in raw}

    async def confirm_write(self, key: str, expected: int) -> int | None:
        """Read the changed setting and only confirm a matching observation."""
        prop = self.profile.prop(key)
        if prop is None:
            return None
        values = await self.cloud.get_properties(self.did, self.host, [prop.address])
        observed = values.get(prop.address)
        if type(observed) is bool and prop.kind is Kind.BINARY_SENSOR and key != "power":
            observed = int(observed)
        if type(observed) is not int:
            return None
        if observed == expected:
            return observed
        if (
            key == "power"
            and expected == self.profile.power_on
            and prop.options
            and prop.options.get(observed) == "preheating"
        ):
            return observed
        return None

    async def write(self, key: str, value: int) -> tuple[str, int]:
        """Write a property, if the profile allows that value."""
        prop = self.profile.prop(key)
        if prop is None or prop.values is None:
            raise NotAllowed(f"{self.profile.name}: {key} can't be written")
        if type(value) is not int or value not in prop.values:
            raise NotAllowed(f"{self.profile.name}: {value} isn't an allowed value for {key}")
        remaining = self._next_write_at - monotonic()
        if remaining > 0:
            await sleep(remaining)
        try:
            await self.cloud.set_property(self.did, self.host, prop.siid, prop.piid, value)
        finally:
            self._next_write_at = monotonic() + MIN_WRITE_INTERVAL
        return key, value

    # --- dehumidifier operations -------------------------------------------

    def is_on(self, data: dict[str, Any]) -> bool:
        value = data.get("power")
        return type(value) is int and value == self.profile.power_on

    async def set_power(self, on: bool) -> tuple[str, int]:
        """Request power and let the next poll report the actual phase."""
        value = self.profile.power_on if on else self.profile.power_off
        return await self.write("power", value)

    def is_manual_mode(self, data: dict[str, Any]) -> bool:
        """Return whether the last confirmed mode permits manual adjustments."""
        value = data.get("mode")
        return type(value) is int and value == self.profile.manual_mode

    async def set_fan_speed(self, data: dict[str, Any], speed: int) -> tuple[str, int]:
        """Adjust the fan while the DD20 is in Custom mode."""
        if not self.is_manual_mode(data):
            raise NotAllowed("Select Custom mode before changing the fan speed")
        return await self.write("fan_speed", speed)

    async def set_target_humidity(self, data: dict[str, Any], value: float) -> tuple[str, int]:
        """Adjust the humidity target while the DD20 is in Custom mode."""
        if not self.is_manual_mode(data):
            raise NotAllowed("Select Custom mode before changing the humidity target")
        return await self.write("target_humidity", self.snap_humidity(value))

    async def set_air_drying(self, data: dict[str, Any], on: bool) -> tuple[str, int]:
        """Start or stop the self-drying cycle."""
        if on and not self.is_on(data):
            raise NotAllowed("Air drying can only be started while the dehumidifier is on")
        return await self.write("air_drying", int(on))

    async def set_timer(self, hours: int) -> tuple[str, int]:
        """Set the timer to a number of hours, or cancel it with 0."""
        if hours == 0:
            return await self.write("timer_on", 0)
        return await self.write("timer_hours", hours)

    def snap_humidity(self, humidity: float) -> int:
        """Round a target humidity to the nearest value the model accepts."""
        values = sorted(self.profile.prop("target_humidity").values or ())  # type: ignore[union-attr]
        return min(values, key=lambda v: abs(v - humidity))

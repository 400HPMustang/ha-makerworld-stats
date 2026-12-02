"""Button platform for MakerWorld Stats."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import MakerWorldDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up MakerWorld button entities."""
    coordinator: MakerWorldDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([MakerWorldRefreshButton(coordinator, entry)])


class MakerWorldRefreshButton(CoordinatorEntity[MakerWorldDataUpdateCoordinator], ButtonEntity):
    """Button to manually trigger a MakerWorld stats refresh."""

    _attr_name = "MakerWorld Refresh Stats"
    _attr_icon = "mdi:refresh"

    def __init__(
        self,
        coordinator: MakerWorldDataUpdateCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the refresh button."""
        super().__init__(coordinator)
        uid = (coordinator.data or {}).get("uid", entry.entry_id)
        self._attr_unique_id = f"makerworld_{uid}_refresh"

    @property
    def device_info(self) -> DeviceInfo:
        """Attach button to the MakerWorld Profile device."""
        uid = (self.coordinator.data or {}).get("uid", "unknown")
        user_name = (self.coordinator.data or {}).get("user_name", "MakerWorld Profile")
        return DeviceInfo(
            identifiers={(DOMAIN, uid)},
            name=f"MakerWorld ({user_name})",
            manufacturer="Bambu Lab / MakerWorld",
            model="Creator Profile",
            configuration_url="https://makerworld.com/en/my/points",
        )

    async def async_press(self) -> None:
        """Handle button press by refreshing coordinator data."""
        await self.coordinator.async_request_refresh()

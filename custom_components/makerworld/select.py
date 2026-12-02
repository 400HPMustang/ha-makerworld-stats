"""Select platform for MakerWorld Stats currency selection."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    CONF_CURRENCY,
    DEFAULT_CURRENCY,
    CURRENCY_OPTIONS,
)
from .coordinator import MakerWorldDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up MakerWorld select entities."""
    coordinator: MakerWorldDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([MakerWorldCurrencySelect(coordinator, entry)])


class MakerWorldCurrencySelect(CoordinatorEntity[MakerWorldDataUpdateCoordinator], SelectEntity):
    """Regional currency selector for MakerWorld gift cards."""

    _attr_name = "MakerWorld Currency"
    _attr_icon = "mdi:currency-usd"
    _attr_options = CURRENCY_OPTIONS
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: MakerWorldDataUpdateCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        uid = (coordinator.data or {}).get("uid", entry.entry_id)
        self._attr_unique_id = f"makerworld_{uid}_currency"

    @property
    def current_option(self) -> str:
        return str(
            (self.coordinator.data or {}).get("currency", DEFAULT_CURRENCY)
        )

    @property
    def device_info(self) -> DeviceInfo:
        uid = (self.coordinator.data or {}).get("uid", "unknown")
        user_name = (self.coordinator.data or {}).get("user_name", "MakerWorld Profile")
        return DeviceInfo(
            identifiers={(DOMAIN, uid)},
            name=f"MakerWorld ({user_name})",
            manufacturer="Bambu Lab / MakerWorld",
            model="Creator Profile",
            configuration_url="https://makerworld.com/en/my/points",
        )

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set_reward_setting(CONF_CURRENCY, option)

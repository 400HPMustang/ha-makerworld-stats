"""Number platform for MakerWorld Stats reward settings."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    CONF_GIFT_CARD_TARGET,
    CONF_GIFT_CARD_VALUE,
    DEFAULT_GIFT_CARD_TARGET,
    DEFAULT_GIFT_CARD_VALUE,
)
from .coordinator import MakerWorldDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up MakerWorld number entities."""
    coordinator: MakerWorldDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            MakerWorldGiftCardPointsNumber(coordinator, entry),
            MakerWorldGiftCardValueNumber(coordinator, entry),
        ]
    )


class _MakerWorldBaseNumber(CoordinatorEntity[MakerWorldDataUpdateCoordinator], NumberEntity):
    """Base number entity for MakerWorld reward settings."""

    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_step = 1.0

    def __init__(
        self,
        coordinator: MakerWorldDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
    ) -> None:
        super().__init__(coordinator)
        uid = (coordinator.data or {}).get("uid", entry.entry_id)
        self._attr_unique_id = f"makerworld_{uid}_{key}"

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


class MakerWorldGiftCardPointsNumber(_MakerWorldBaseNumber):
    """Points required per gift card."""

    _attr_name = "MakerWorld Gift Card Points"
    _attr_icon = "mdi:target"
    _attr_native_min_value = 50.0
    _attr_native_max_value = 10000.0
    _attr_native_unit_of_measurement = "pts"

    def __init__(
        self, coordinator: MakerWorldDataUpdateCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "gift_card_points")

    @property
    def native_value(self) -> float:
        return float(
            (self.coordinator.data or {}).get(
                "gift_card_target", DEFAULT_GIFT_CARD_TARGET
            )
        )

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_reward_setting(CONF_GIFT_CARD_TARGET, int(value))


class MakerWorldGiftCardValueNumber(_MakerWorldBaseNumber):
    """Currency value of each gift card."""

    _attr_name = "MakerWorld Gift Card Value"
    _attr_icon = "mdi:cash"
    _attr_native_min_value = 1.0
    _attr_native_max_value = 100000.0

    def __init__(
        self, coordinator: MakerWorldDataUpdateCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "gift_card_value")

    @property
    def native_value(self) -> float:
        return float(
            (self.coordinator.data or {}).get(
                "gift_card_value", DEFAULT_GIFT_CARD_VALUE
            )
        )

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_reward_setting(CONF_GIFT_CARD_VALUE, int(value))

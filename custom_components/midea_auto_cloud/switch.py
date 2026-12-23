import asyncio

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import Platform
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .core.logger import MideaLogger
from .midea_entity import MideaEntity
from .platform_setup import async_setup_platform_entities


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up switch entities for Midea devices."""
    await async_setup_platform_entities(
        hass,
        config_entry,
        async_add_entities,
        Platform.SWITCH,
        lambda coordinator, device, manufacturer, rationale, entity_key, ecfg: MideaSwitchEntity(
            coordinator, device, manufacturer, rationale, entity_key, ecfg
        ),
    )


class MideaSwitchEntity(MideaEntity, SwitchEntity):
    """Midea switch entity."""

    def __init__(self, coordinator, device, manufacturer, rationale, entity_key, config):
        # 自动判断是否为中央空调设备（T0x21）
        self._is_central_ac = device.device_type == 0x21
        self._include_current = config.get("include_current") or []

        super().__init__(
            coordinator,
            device.device_id,
            device.device_name,
            f"T0x{device.device_type:02X}",
            device.sn,
            device.sn8,
            device.model,
            entity_key,
            device=device,
            manufacturer=manufacturer,
            rationale=rationale,
            config=config,
        )

    @property
    def is_on(self) -> bool:
        """Return if the switch is on."""
        # Prefer an explicit read-only state attribute (e.g.
        # ``screen_display_now``) when the device reports it; some devices
        # never report it, so fall back to the write attribute / entity_key.
        attribute = self._config.get("attribute", self._entity_key)
        state_attribute = self._config.get("state_attribute")
        if state_attribute and self._get_nested_value(state_attribute) is not None:
            attribute = state_attribute
        return self._get_status_on_off(attribute)

    async def async_turn_on(self):
        """Turn the switch on."""
        attribute = self._config.get("attribute", self._entity_key)
        if self._is_central_ac:
            await self._async_set_central_ac_switch_status(True)
        else:
            await self._async_set_switch_status(attribute, True)

    async def async_turn_off(self):
        """Turn the switch off."""
        attribute = self._config.get("attribute", self._entity_key)
        if self._is_central_ac:
            await self._async_set_central_ac_switch_status(False)
        else:
            await self._async_set_switch_status(attribute, False)

    async def _async_set_switch_status(self, attribute: str | None, turn_on: bool):
        """Set switch status, merging fixed command parameters if configured."""
        if attribute is None:
            return
        if turn_on:
            for required in self._config.get("require_positive") or []:
                value = self._get_nested_value(required)
                try:
                    valid = value is not None and float(value) > 0
                except (TypeError, ValueError):
                    valid = False
                if not valid:
                    raise HomeAssistantError(
                        f"Switch '{self._entity_key}' requires "
                        f"'{required}' to be greater than 0"
                    )
        # Snapshot companion values before the optional pre-command wait;
        # polling can otherwise replace them with stale device values while
        # we are powering the unit on, which previously sent a 0 delay.
        include_current = {
            attr: self._get_nested_value(attr) for attr in self._include_current
        }
        captured = {"program": self._get_nested_value("program")}
        pre_commands_on = self._config.get("pre_commands_on") or []
        if turn_on and pre_commands_on:
            for pre_command in pre_commands_on:
                if not isinstance(pre_command, dict) or not pre_command:
                    continue
                await self.async_set_attributes(
                    self._resolve_command_templates(pre_command, captured)
                )
                await asyncio.sleep(
                    float(self._config.get("pre_command_wait", 1.0))
                )
        else:
            await self._async_send_pre_command()
        merge_attributes = self._config.get("merge_attributes")
        if merge_attributes:
            merged_command = {attribute: self._on_off_wire_value(turn_on, attribute)}
            for attr in merge_attributes:
                value = self._get_nested_value(attr)
                merged_command[attr] = value if value is not None else self._rationale[0]
            await self.async_set_attributes(merged_command)
            return
        # Allow direction-specific companion fields while keeping the plain
        # "command" fallback for every existing mapping.
        command = self._config.get("command_on" if turn_on else "command_off")
        if command is None:
            command = self._config.get("command")
        if callable(command):
            command = command(self.device_attributes, turn_on)
        # Companion attrs that should receive the same on/off wire value
        # (e.g. T0xDB Turbo flips speedy + old_speedy + fast_clean_wash together).
        also_set = self._config.get("also_set") or []
        merged_command = {}
        if command and isinstance(command, dict):
            merged_command.update(self._resolve_command_templates(command))
        wire_value = self._on_off_wire_value(turn_on, attribute)
        merged_command[attribute] = wire_value
        for attr in also_set:
            merged_command[attr] = wire_value
        for attr, current_value in include_current.items():
            if current_value is not None:
                merged_command[attr] = current_value
        if command or self._include_current or also_set:
            await self.async_set_attributes(merged_command)
        else:
            await self._async_set_status_on_off(attribute, turn_on)

    async def _async_set_central_ac_switch_status(self, is_on: bool):
        """设置中央空调开关设备的状态"""
        # 从entity_key中提取endpoint ID
        # entity_key格式: endpoint_1_OnOff -> 提取出 1
        endpoint_id = 1  # 默认值
        if self._entity_key.startswith("endpoint_"):
            try:
                # 提取endpoint_后面的数字
                parts = self._entity_key.split("_")
                if len(parts) >= 2:
                    endpoint_id = int(parts[1])
            except (ValueError, IndexError):
                MideaLogger.warning(f"Failed to extract endpoint ID from {self._entity_key}, using default 1")
        
        # 构建控制命令
        control = {
            "run_mode": "1" if is_on else "0",
            "endpoint": endpoint_id
        }
        await self.coordinator.async_send_switch_control(control)

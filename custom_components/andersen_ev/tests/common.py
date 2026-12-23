"""Shared helpers for Andersen EV tests."""

from typing import Any

from homeassistant.helpers.device_registry import ChildDeviceInfo, DeviceInfo


def device_info_dict(device_info: DeviceInfo | ChildDeviceInfo | None) -> dict[str, Any]:
    """Return the fields set on a device info."""
    assert device_info is not None
    # DeviceInfo is a TypedDict, without as_dict(), before Home Assistant 2026.11
    return device_info if isinstance(device_info, dict) else device_info.as_dict()

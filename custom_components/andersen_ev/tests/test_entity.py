"""Tests for the shared AndersenEvDeviceInfoMixin."""

from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.util import dt as dt_util

from andersen_ev.entity import AndersenEvDeviceInfoMixin, live_status_available
from andersen_ev.tests.common import device_info_dict


class _StubEntity(AndersenEvDeviceInfoMixin):
    """Minimal stand-in exercising the mixin without a real CoordinatorEntity."""

    def __init__(self, device) -> None:
        self._device = device
        self._attr_device_info = DeviceInfo(serial_number="test_device_123")


def _make_device(live_status=None):
    device = MagicMock()
    device.live_status = live_status or {}
    return device


class TestUpdateDeviceInfoFromStatus:
    """Tests for AndersenEvDeviceInfoMixin._update_device_info_from_status()."""

    def test_known_product_id_maps_to_the_marketed_model_name(self):
        """The API's own product name is internal, so a confirmed id wins over it."""
        entity = _StubEntity(_make_device(live_status={"sysProductName": "Thurlestone", "sysProductId": 30}))

        entity._update_device_info_from_status()

        assert device_info_dict(entity._attr_device_info)["model"] == "A2"
        assert device_info_dict(entity._attr_device_info)["model_id"] == "30"

    def test_unknown_product_id_falls_back_to_the_product_name(self):
        """A charger we have never seen still gets a readable model, not a bare number."""
        entity = _StubEntity(_make_device(live_status={"sysProductName": "Newquay", "sysProductId": 99}))

        entity._update_device_info_from_status()

        assert device_info_dict(entity._attr_device_info)["model"] == "Newquay"
        assert device_info_dict(entity._attr_device_info)["model_id"] == "99"

    def test_product_name_without_a_product_id_leaves_model_id_unset(self):
        entity = _StubEntity(_make_device(live_status={"sysProductName": "Newquay"}))

        entity._update_device_info_from_status()

        assert device_info_dict(entity._attr_device_info)["model"] == "Newquay"
        assert "model_id" not in device_info_dict(entity._attr_device_info)

    def test_integer_product_id_rendered_as_string(self):
        entity = _StubEntity(_make_device(live_status={"sysProductId": 99}))

        entity._update_device_info_from_status()

        assert device_info_dict(entity._attr_device_info)["model"] == "99"
        assert device_info_dict(entity._attr_device_info)["model_id"] == "99"

    def test_hw_fw_and_serial_populated(self):
        entity = _StubEntity(
            _make_device(
                live_status={
                    "sysHwVersion": "4",
                    "sysFwVersion": "314",
                    "konnectSerial": "1234567890",
                }
            )
        )

        entity._update_device_info_from_status()

        assert device_info_dict(entity._attr_device_info)["hw_version"] == "4"
        assert device_info_dict(entity._attr_device_info)["sw_version"] == "314"
        assert device_info_dict(entity._attr_device_info)["serial_number"] == "1234567890"

    def test_null_fields_are_ignored(self):
        """Nullable GraphQL fields arrive as present-but-null, which must not become "None"."""
        entity = _StubEntity(
            _make_device(
                live_status={
                    "sysProductName": None,
                    "sysProductId": 99,
                    "sysHwVersion": None,
                    "sysFwVersion": None,
                    "konnectSerial": None,
                }
            )
        )

        entity._update_device_info_from_status()

        # A null product name must fall through to the product id rather than block it.
        assert device_info_dict(entity._attr_device_info)["model"] == "99"
        assert "hw_version" not in device_info_dict(entity._attr_device_info)
        assert "sw_version" not in device_info_dict(entity._attr_device_info)
        assert device_info_dict(entity._attr_device_info)["serial_number"] == "test_device_123"

    def test_blank_fields_are_ignored(self):
        entity = _StubEntity(
            _make_device(live_status={"sysProductName": "", "sysProductId": "", "konnectSerial": "   "})
        )

        entity._update_device_info_from_status()

        assert "model" not in device_info_dict(entity._attr_device_info)
        assert "model_id" not in device_info_dict(entity._attr_device_info)
        assert device_info_dict(entity._attr_device_info)["serial_number"] == "test_device_123"

    def test_missing_status_leaves_device_info_unchanged(self):
        entity = _StubEntity(_make_device(live_status=None))

        entity._update_device_info_from_status()

        assert device_info_dict(entity._attr_device_info) == {"serial_number": "test_device_123"}

    def test_empty_status_leaves_device_info_unchanged(self):
        entity = _StubEntity(_make_device(live_status={}))

        entity._update_device_info_from_status()

        assert device_info_dict(entity._attr_device_info) == {"serial_number": "test_device_123"}


@pytest.mark.parametrize(
    ("disconnected_for", "available"),
    [
        pytest.param(None, True, id="connected"),
        pytest.param(timedelta(minutes=4, seconds=59), True, id="just_under_five_minutes"),
        pytest.param(timedelta(minutes=5), False, id="five_minutes"),
    ],
)
def test_live_status_available(disconnected_for: timedelta | None, available: bool) -> None:
    """Live entities go unavailable once the subscription has been down for five minutes."""
    device = MagicMock()
    device.subscription_disconnected_since = None if disconnected_for is None else dt_util.utcnow() - disconnected_for

    assert live_status_available(device) is available

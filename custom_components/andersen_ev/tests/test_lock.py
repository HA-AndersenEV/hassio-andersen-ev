"""Tests for the Andersen EV lock platform."""

import logging
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from andersen_ev.lock import COMMAND_CONFIRM_TIMEOUT, AndersenEvLock, async_setup_entry
from andersen_ev.tests.common import device_info_dict

# Disconnected for longer than LIVE_STATUS_TIMEOUT, so live entities are unavailable.
DISCONNECTED_LONG_AGO = dt_util.utcnow() - timedelta(minutes=6)


def _make_device(
    device_id="device_1",
    friendly_name="Device",
    user_lock=False,
    status_available=True,
    live_status=None,
):
    """Build a mock KonnectDevice."""
    device = MagicMock()
    device.device_id = device_id
    device.friendly_name = friendly_name
    device.user_lock = user_lock
    device.subscription_disconnected_since = None if status_available else DISCONNECTED_LONG_AGO
    device.live_status = live_status or {}
    device.disable = AsyncMock(return_value=True)
    device.enable = AsyncMock(return_value=True)
    return device


def _make_coordinator(devices=None, last_update_success=True):
    """Build a mock AndersenEvCoordinator."""
    coordinator = MagicMock()
    coordinator.data = devices or []
    coordinator.last_update_success = last_update_success
    coordinator.async_request_refresh = AsyncMock()
    return coordinator


class TestAsyncSetupEntry:
    """Tests for async_setup_entry()."""

    @pytest.mark.asyncio
    async def test_creates_lock_entity_per_device(self):
        device_a = _make_device(device_id="device_1")
        device_b = _make_device(device_id="device_2")
        coordinator = _make_coordinator([device_a, device_b])
        entry = MagicMock()
        entry.runtime_data = coordinator
        async_add_entities = MagicMock()

        await async_setup_entry(MagicMock(), entry, async_add_entities)

        async_add_entities.assert_called_once()
        entities = async_add_entities.call_args.args[0]
        assert len(entities) == 2
        assert all(isinstance(entity, AndersenEvLock) for entity in entities)

    @pytest.mark.asyncio
    async def test_no_devices_creates_no_entities(self):
        coordinator = _make_coordinator([])
        entry = MagicMock()
        entry.runtime_data = coordinator
        async_add_entities = MagicMock()

        await async_setup_entry(MagicMock(), entry, async_add_entities)

        entities = async_add_entities.call_args.args[0]
        assert entities == []


class TestDynamicDevices:
    """Tests for the dynamic-devices coordinator listener registered in async_setup_entry()."""

    @pytest.mark.asyncio
    async def test_new_device_added_without_reload(self):
        device_a = _make_device(device_id="device_1")
        coordinator = _make_coordinator([device_a])
        entry = MagicMock()
        entry.runtime_data = coordinator
        async_add_entities = MagicMock()

        await async_setup_entry(MagicMock(), entry, async_add_entities)

        assert async_add_entities.call_count == 1
        entry.async_on_unload.assert_called_once()
        listener = coordinator.async_add_listener.call_args.args[0]

        device_b = _make_device(device_id="device_2")
        coordinator.data = [device_a, device_b]
        listener()

        assert async_add_entities.call_count == 2
        new_entities = async_add_entities.call_args.args[0]
        assert len(new_entities) == 1
        assert new_entities[0]._device.device_id == "device_2"

    @pytest.mark.asyncio
    async def test_no_new_devices_does_not_call_add_entities_again(self):
        device_a = _make_device(device_id="device_1")
        coordinator = _make_coordinator([device_a])
        entry = MagicMock()
        entry.runtime_data = coordinator
        async_add_entities = MagicMock()

        await async_setup_entry(MagicMock(), entry, async_add_entities)
        listener = coordinator.async_add_listener.call_args.args[0]

        listener()

        assert async_add_entities.call_count == 1

    @pytest.mark.asyncio
    async def test_device_readded_after_disappearing_gets_new_entity(self):
        """A device_id that drops out and reappears must not be treated as already known."""
        device_a = _make_device(device_id="device_1")
        coordinator = _make_coordinator([device_a])
        entry = MagicMock()
        entry.runtime_data = coordinator
        async_add_entities = MagicMock()

        await async_setup_entry(MagicMock(), entry, async_add_entities)
        listener = coordinator.async_add_listener.call_args.args[0]

        # device_a drops out of the coordinator's data for a cycle.
        coordinator.data = []
        listener()
        assert async_add_entities.call_count == 1

        # ...then reappears with the same device_id.
        coordinator.data = [device_a]
        listener()

        assert async_add_entities.call_count == 2
        new_entities = async_add_entities.call_args.args[0]
        assert len(new_entities) == 1
        assert new_entities[0]._device.device_id == "device_1"


class TestInit:
    """Tests for AndersenEvLock.__init__()."""

    def test_sets_unique_id_name_and_device_info(self):
        device = _make_device(device_id="device_1", friendly_name="My Charger")
        coordinator = _make_coordinator([device])

        lock = AndersenEvLock(coordinator, device)

        assert lock._attr_unique_id == "device_1_lock"
        assert lock._attr_translation_key == "lock"
        assert lock._attr_has_entity_name is True
        assert device_info_dict(lock._attr_device_info)["name"] == "My Charger"
        assert device_info_dict(lock._attr_device_info)["manufacturer"] == "Andersen EV"
        assert device_info_dict(lock._attr_device_info)["serial_number"] == "device_1"


class TestUpdateDeviceInfoFromStatus:
    """Tests for AndersenEvLock._update_device_info_from_status()."""

    def test_known_product_id_maps_to_the_marketed_model_name(self):
        device = _make_device(live_status={"sysProductName": "Thurlestone", "sysProductId": 30})
        coordinator = _make_coordinator([device])

        lock = AndersenEvLock(coordinator, device)

        assert device_info_dict(lock._attr_device_info)["model"] == "A2"

    def test_integer_product_id_rendered_as_string(self):
        device = _make_device(live_status={"sysProductId": 99})
        coordinator = _make_coordinator([device])

        lock = AndersenEvLock(coordinator, device)

        assert device_info_dict(lock._attr_device_info)["model"] == "99"

    def test_hw_fw_and_serial_populated(self):
        device = _make_device(live_status={"sysHwVersion": "4", "sysFwVersion": "314", "konnectSerial": "1234567890"})
        coordinator = _make_coordinator([device])

        lock = AndersenEvLock(coordinator, device)

        assert device_info_dict(lock._attr_device_info)["hw_version"] == "4"
        assert device_info_dict(lock._attr_device_info)["sw_version"] == "314"
        assert device_info_dict(lock._attr_device_info)["serial_number"] == "1234567890"

    def test_no_status_keeps_default_device_info(self):
        device = _make_device(live_status=None)
        coordinator = _make_coordinator([device])

        lock = AndersenEvLock(coordinator, device)

        assert "model" not in device_info_dict(lock._attr_device_info)
        assert "hw_version" not in device_info_dict(lock._attr_device_info)
        assert "sw_version" not in device_info_dict(lock._attr_device_info)
        assert device_info_dict(lock._attr_device_info)["serial_number"] == device.device_id


class TestAvailable:
    """Tests for AndersenEvLock.available."""

    def test_available_when_device_found_and_status_available(self):
        device = _make_device(status_available=True)
        coordinator = _make_coordinator([device], last_update_success=True)
        lock = AndersenEvLock(coordinator, device)

        assert lock.available is True

    def test_unavailable_when_status_unavailable(self):
        device = _make_device(status_available=False)
        coordinator = _make_coordinator([device], last_update_success=True)
        lock = AndersenEvLock(coordinator, device)

        assert lock.available is False

    def test_available_when_polling_fails(self):
        """The lock follows the live status, so a failed poll doesn't make it unavailable."""
        device = _make_device(status_available=True)
        coordinator = _make_coordinator([device], last_update_success=False)
        lock = AndersenEvLock(coordinator, device)

        assert lock.available is True

    def test_unavailable_when_device_not_found(self):
        device = _make_device(device_id="device_1")
        coordinator = _make_coordinator([], last_update_success=True)
        lock = AndersenEvLock(coordinator, device)

        assert lock.available is False


class TestIsLocked:
    """Tests for AndersenEvLock.is_locked."""

    def test_returns_sys_user_lock_true(self):
        device = _make_device(live_status={"sysUserLock": True})
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)

        assert lock.is_locked is True

    def test_returns_sys_user_lock_false(self):
        device = _make_device(live_status={"sysUserLock": False})
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)

        assert lock.is_locked is False

    def test_unknown_when_no_status(self):
        """The getDevices userLock flag disagrees with status on real chargers, so don't guess from it."""
        device = _make_device(live_status=None, user_lock=True)
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)

        assert lock.is_locked is None

    def test_unknown_when_key_missing(self):
        device = _make_device(live_status={"other": 1}, user_lock=True)
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)

        assert lock.is_locked is None

    def test_device_not_found_returns_false(self):
        device = _make_device(device_id="device_1")
        coordinator = _make_coordinator([])
        lock = AndersenEvLock(coordinator, device)

        assert lock.is_locked is False


class TestAsyncLock:
    """Tests for AndersenEvLock.async_lock()."""

    @pytest.mark.asyncio
    async def test_success_does_not_request_refresh(self):
        device = _make_device()
        device.disable = AsyncMock(return_value=True)
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)
        lock.async_write_ha_state = MagicMock()

        await lock.async_lock()

        device.disable.assert_awaited_once()
        coordinator.async_request_refresh.assert_not_awaited()
        lock.async_write_ha_state.assert_called_once()

    @pytest.mark.asyncio
    async def test_failure_raises_home_assistant_error(self):
        device = _make_device()
        device.disable = AsyncMock(return_value=False)
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)

        with pytest.raises(HomeAssistantError):
            await lock.async_lock()

        coordinator.async_request_refresh.assert_not_awaited()


class TestAsyncUnlock:
    """Tests for AndersenEvLock.async_unlock()."""

    @pytest.mark.asyncio
    async def test_success_does_not_request_refresh(self):
        device = _make_device()
        device.enable = AsyncMock(return_value=True)
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)
        lock.async_write_ha_state = MagicMock()

        await lock.async_unlock()

        device.enable.assert_awaited_once()
        coordinator.async_request_refresh.assert_not_awaited()
        lock.async_write_ha_state.assert_called_once()

    @pytest.mark.asyncio
    async def test_failure_raises_home_assistant_error(self):
        device = _make_device()
        device.enable = AsyncMock(return_value=False)
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)

        with pytest.raises(HomeAssistantError):
            await lock.async_unlock()

        coordinator.async_request_refresh.assert_not_awaited()


class TestPendingCommand:
    """Tests for the locking/unlocking state shown while a command awaits confirmation."""

    @staticmethod
    def _make_lock(user_lock_status):
        device = _make_device(live_status={"sysUserLock": user_lock_status})
        coordinator = _make_coordinator([device])
        lock = AndersenEvLock(coordinator, device)
        lock.async_write_ha_state = MagicMock()
        return lock, device, coordinator

    @pytest.fixture
    def clock(self, monkeypatch):
        """Controllable replacement for the lock module's monotonic clock."""
        now = [1000.0]
        monkeypatch.setattr("andersen_ev.lock.monotonic", lambda: now[0])
        return now

    @pytest.mark.asyncio
    async def test_unlock_shows_unlocking_until_status_confirms(self, clock):
        lock, device, _ = self._make_lock(True)

        await lock.async_unlock()

        assert lock.is_unlocking is True
        assert lock.is_locking is False
        assert lock.is_locked is True  # still the charger's real, unconfirmed state

        device.live_status = {"sysUserLock": False}

        assert lock.is_unlocking is False
        assert lock.is_locked is False

    @pytest.mark.asyncio
    async def test_lock_shows_locking_until_status_confirms(self, clock):
        lock, device, _ = self._make_lock(False)

        await lock.async_lock()

        assert lock.is_locking is True
        assert lock.is_unlocking is False
        assert lock.is_locked is False

        device.live_status = {"sysUserLock": True}

        assert lock.is_locking is False
        assert lock.is_locked is True

    @pytest.mark.asyncio
    async def test_state_is_written_immediately_so_the_ui_reflects_the_command(self, clock):
        lock, _, _ = self._make_lock(True)

        await lock.async_unlock()

        lock.async_write_ha_state.assert_called()

    @pytest.mark.asyncio
    async def test_unconfirmed_command_reverts_after_timeout_and_warns(self, clock, caplog):
        lock, _, _ = self._make_lock(True)
        await lock.async_unlock()

        clock[0] += COMMAND_CONFIRM_TIMEOUT + 1
        with caplog.at_level(logging.WARNING):
            assert lock.is_unlocking is False

        assert lock.is_locked is True
        assert "not confirmed" in caplog.text

    @pytest.mark.asyncio
    async def test_still_pending_just_before_timeout(self, clock):
        lock, _, _ = self._make_lock(True)
        await lock.async_unlock()

        clock[0] += COMMAND_CONFIRM_TIMEOUT - 1

        assert lock.is_unlocking is True

    @pytest.mark.asyncio
    async def test_repeat_press_while_pending_sends_nothing(self, clock):
        lock, device, _ = self._make_lock(True)

        await lock.async_unlock()
        await lock.async_unlock()

        device.enable.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_opposite_press_while_pending_replaces_the_pending_command(self, clock):
        lock, device, _ = self._make_lock(True)
        await lock.async_unlock()

        await lock.async_lock()

        device.disable.assert_awaited_once()
        assert lock.is_locking is False  # already locked, nothing left to wait for
        assert lock.is_unlocking is False

    @pytest.mark.asyncio
    async def test_command_already_matching_status_is_not_shown_as_pending(self, clock):
        lock, _, _ = self._make_lock(True)

        await lock.async_lock()

        assert lock.is_locking is False

    @pytest.mark.asyncio
    async def test_failed_command_leaves_nothing_pending(self, clock):
        lock, device, _ = self._make_lock(True)
        device.enable = AsyncMock(return_value=False)

        with pytest.raises(HomeAssistantError):
            await lock.async_unlock()

        assert lock.is_unlocking is False

    @pytest.mark.asyncio
    async def test_pending_survives_missing_status_until_timeout(self, clock):
        lock, device, _ = self._make_lock(True)
        await lock.async_unlock()

        device.live_status = {}

        assert lock.is_unlocking is True
        assert lock.is_locked is None

    @pytest.mark.asyncio
    async def test_rendered_state_follows_the_command_lifecycle(self, clock):
        """The state string is what Home Assistant users and automations actually see."""
        lock, device, _ = self._make_lock(True)
        assert lock.state == "locked"

        await lock.async_unlock()
        assert lock.state == "unlocking"

        device.live_status = {"sysUserLock": False}
        assert lock.state == "unlocked"

        await lock.async_lock()
        assert lock.state == "locking"

        clock[0] += COMMAND_CONFIRM_TIMEOUT + 1
        assert lock.state == "unlocked"  # unconfirmed lock reverts to what the charger reports

    def test_rendered_state_is_unknown_when_charger_has_not_reported(self):
        device = _make_device(live_status=None)
        lock = AndersenEvLock(_make_coordinator([device]), device)

        assert lock.state is None

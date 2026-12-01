"""Tests for KonnectDevice GraphQL calls."""
# pylint: disable=protected-access

import logging
from unittest.mock import AsyncMock, patch

import pytest

from andersen_ev.konnect.device import KonnectDevice


class TestDeviceGraphQLCalls:
    """Test GraphQL calls from KonnectDevice."""

    @pytest.mark.asyncio
    async def test_get_detailed_device_status_success(self, mock_device, graphql_device_status_response):
        """Test successful get_detailed_device_status call."""
        # Mock the GraphQLClient.execute_query method
        mock_device.graphql_client.execute_query = AsyncMock(return_value=graphql_device_status_response)

        # Call the method
        status = await mock_device.get_detailed_device_status()

        # Assertions
        assert status is not None
        assert status["online"] is True
        assert status["evseState"] == "3"
        assert status["chargeStatus"]["chargePower"] == 2500

        # Verify the method was called correctly
        mock_device.graphql_client.execute_query.assert_called_once()
        call_args = mock_device.graphql_client.execute_query.call_args
        assert call_args[1]["operation_name"] == "getDeviceStatus"
        assert call_args[1]["variables"]["id"] == "test_device_123"

    @pytest.mark.asyncio
    async def test_get_detailed_device_status_error_response(self, mock_device):
        """Test get_detailed_device_status with invalid response format."""
        # Return response missing deviceStatus
        invalid_response = {"getDevice": {"name": "Test"}}
        mock_device.graphql_client.execute_query = AsyncMock(return_value=invalid_response)

        status = await mock_device.get_detailed_device_status()
        assert status is None

    @pytest.mark.asyncio
    async def test_get_detailed_device_status_graphql_error(self, mock_device):
        """Test get_detailed_device_status when GraphQL returns None (error)."""
        # GraphQLClient returns None when there are errors
        mock_device.graphql_client.execute_query = AsyncMock(return_value=None)

        status = await mock_device.get_detailed_device_status()
        assert status is None

    @pytest.mark.asyncio
    async def test_get_last_charge_success(self, mock_device, graphql_charge_logs_response):
        """Test successful get_last_charge call."""
        mock_device.graphql_client.execute_query = AsyncMock(return_value=graphql_charge_logs_response)

        charge_log = await mock_device.get_last_charge()

        assert charge_log is not None
        assert charge_log["chargeEnergyTotal"] == 15.5
        assert charge_log["chargeCostTotal"] == 4.50
        assert charge_log["startDateTimeLocal"] == "2024-02-19T10:30:00"
        assert mock_device.last_charge == charge_log

    @pytest.mark.asyncio
    async def test_get_last_charge_missing_start(self, mock_device, graphql_charge_logs_response):
        """startDateTimeLocal missing from the API response must not raise."""
        log = graphql_charge_logs_response["getDevice"]["deviceCalculatedChargeLogs"][0]
        del log["startDateTimeLocal"]
        mock_device.graphql_client.execute_query = AsyncMock(return_value=graphql_charge_logs_response)

        charge_log = await mock_device.get_last_charge()

        assert charge_log is not None
        assert charge_log["startDateTimeLocal"] is None

    @pytest.mark.asyncio
    async def test_get_last_charge_empty_logs(self, mock_device):
        """Test get_last_charge with empty logs."""
        # Empty logs response
        empty_response = {"getDevice": {"deviceCalculatedChargeLogs": []}}
        mock_device.graphql_client.execute_query = AsyncMock(return_value=empty_response)

        charge_log = await mock_device.get_last_charge()
        assert charge_log is None

    @pytest.mark.asyncio
    async def test_get_last_charge_failure_keeps_previous_cached_value(self, mock_device, graphql_charge_logs_response):
        """A later failed fetch must not clobber the last known-good charge data."""
        mock_device.graphql_client.execute_query = AsyncMock(return_value=graphql_charge_logs_response)
        await mock_device.get_last_charge()
        assert mock_device.last_charge is not None

        mock_device.graphql_client.execute_query = AsyncMock(return_value=None)
        result = await mock_device.get_last_charge()

        assert result is None
        assert mock_device.last_charge is not None
        assert mock_device.last_charge["chargeEnergyTotal"] == 15.5

    @pytest.mark.asyncio
    async def test_get_device_info_success(self, mock_device, graphql_device_info_response):
        """Test successful get_device_info call."""
        mock_device.graphql_client.execute_query = AsyncMock(return_value=graphql_device_info_response)

        device_info = await mock_device.get_device_info()

        assert device_info is not None
        assert device_info["name"] == "Andersen A2"
        assert device_info["id"] == "device_123"
        assert mock_device.currency == "GBP"

    @pytest.mark.asyncio
    async def test_get_device_info_missing_currency_leaves_it_unset(self, mock_device, graphql_device_info_response):
        """Test get_device_info doesn't overwrite currency when deviceInfo lacks it."""
        del graphql_device_info_response["getDevice"]["deviceInfo"]["currency"]
        mock_device.graphql_client.execute_query = AsyncMock(return_value=graphql_device_info_response)

        await mock_device.get_device_info()

        assert mock_device.currency is None

    @pytest.mark.asyncio
    async def test_enable_charging(self, mock_device, graphql_command_success_response):
        """Test enable charging."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=graphql_command_success_response)

        result = await mock_device.enable()

        assert result is True

    @pytest.mark.asyncio
    async def test_disable_charging(self, mock_device, graphql_command_success_response):
        """Test disable charging."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=graphql_command_success_response)

        result = await mock_device.disable()

        assert result is True

    @pytest.mark.asyncio
    async def test_charge_now(self, mock_device, graphql_command_success_response):
        """Charge now sends chargeNow then userForceStart, as the app does."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=graphql_command_success_response)

        result = await mock_device.charge_now()

        assert result is True
        assert [call.kwargs["variables"] for call in mock_device.graphql_client.execute_mutation.call_args_list] == [
            {"deviceId": "test_device_123", "functionName": "chargeNow"},
            {"deviceId": "test_device_123", "functionName": "userForceStart"},
        ]

    @pytest.mark.asyncio
    async def test_charge_now_failure(self, mock_device):
        """Charge now returns False when the command fails."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=None)

        assert await mock_device.charge_now() is False

    @pytest.mark.asyncio
    async def test_charge_now_force_start_failure(self, mock_device, graphql_command_success_response):
        """Charge now fails if userForceStart fails after chargeNow succeeds."""
        mock_device.graphql_client.execute_mutation = AsyncMock(side_effect=[graphql_command_success_response, None])

        assert await mock_device.charge_now() is False

    @pytest.mark.asyncio
    async def test_set_user_max_amps(self, mock_device: KonnectDevice, graphql_command_success_response: dict) -> None:
        """The user max current is sent as userAmpSet with JSON-encoded params, as the app does."""
        with patch.object(
            mock_device.graphql_client,
            "execute_mutation",
            AsyncMock(return_value=graphql_command_success_response),
        ) as execute_mutation:
            assert await mock_device.set_user_max_amps(16) is True

        assert execute_mutation.call_args.kwargs["variables"] == {
            "deviceId": "test_device_123",
            "functionName": "userAmpSet",
            "params": '{"userSetChargeAmpMax": 16}',
        }

    @pytest.mark.parametrize(
        ("method", "expected_log"),
        [
            pytest.param("get_detailed_device_status", "Calling GraphQL getDeviceStatus for device", id="status"),
            pytest.param("get_device_info", "Calling GraphQL getDevice for device", id="info"),
            pytest.param(
                "get_last_charge", "Calling GraphQL getDeviceCalculatedChargeLogs for device", id="charge_logs"
            ),
        ],
    )
    @pytest.mark.asyncio
    async def test_graphql_calls_are_logged_as_graphql(
        self, mock_device: KonnectDevice, caplog: pytest.LogCaptureFixture, method: str, expected_log: str
    ) -> None:
        """Debug logs name the GraphQL operation, so they can't be confused with the REST getDevice."""
        with (
            caplog.at_level(logging.DEBUG),
            patch.object(mock_device.graphql_client, "execute_query", AsyncMock(return_value=None)),
        ):
            await getattr(mock_device, method)()

        assert f"{expected_log} test_device_123 (Test Device)" in caplog.text

    @pytest.mark.asyncio
    async def test_set_user_max_amps_failure(self, mock_device: KonnectDevice) -> None:
        """set_user_max_amps returns False when the command fails."""
        with patch.object(mock_device.graphql_client, "execute_mutation", AsyncMock(return_value=None)):
            assert await mock_device.set_user_max_amps(16) is False

    @pytest.mark.asyncio
    async def test_get_user_device_caches_rest_status(self, mock_device: KonnectDevice, mock_api) -> None:
        """The REST userDevice is cached and its status exposed for entities."""
        user_device = {"device": {}, "info": {}, "status": {"sysUserMaxChargeAmpSet": 24}}
        mock_api.getDevice = AsyncMock(return_value=user_device)

        assert mock_device.last_rest_status == {}
        assert await mock_device.get_user_device() == user_device

        mock_api.getDevice.assert_awaited_once_with("test_device_123")
        assert mock_device.last_rest_status == {"sysUserMaxChargeAmpSet": 24}

    @pytest.mark.asyncio
    async def test_stop_charging(self, mock_device, graphql_command_success_response):
        """Stop charging sends userForceStop then stopChargeNow, as the app does."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=graphql_command_success_response)

        result = await mock_device.stop_charging()

        assert result is True
        calls = mock_device.graphql_client.execute_mutation.call_args_list
        sent = [call.kwargs["variables"]["functionName"] for call in calls]
        assert sent == ["userForceStop", "stopChargeNow"]

    @pytest.mark.asyncio
    async def test_stop_charging_force_stop_failure(self, mock_device):
        """Stop charging does not send stopChargeNow if userForceStop fails."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=None)

        result = await mock_device.stop_charging()

        assert result is False
        mock_device.graphql_client.execute_mutation.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_stop_charging_second_command_failure(self, mock_device, graphql_command_success_response):
        """Stop charging fails if stopChargeNow fails after userForceStop succeeds."""
        mock_device.graphql_client.execute_mutation = AsyncMock(side_effect=[graphql_command_success_response, None])

        assert await mock_device.stop_charging() is False

    @pytest.mark.asyncio
    async def test_disable_all_schedules_success(self, mock_device, graphql_command_success_response):
        """Test successful disable_all_schedules."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=graphql_command_success_response)

        result = await mock_device.disable_all_schedules()

        assert result is True
        mock_device.graphql_client.execute_mutation.assert_called_once()

    @pytest.mark.asyncio
    async def test_disable_all_schedules_failure(self, mock_device):
        """Test disable_all_schedules with error."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=None)

        result = await mock_device.disable_all_schedules()

        assert result is False

    @pytest.mark.asyncio
    async def test_request_bearer_auth_header(self, mock_device):
        """Test that Bearer token is properly passed to the GraphQL client."""
        # The GraphQLClient is initialized with the API token
        assert mock_device.graphql_client.token == mock_device.api.token

    @pytest.mark.asyncio
    async def test_graphql_url_used(self, mock_device, graphql_device_status_response):
        """Test that GraphQL client is used for requests."""
        mock_device.graphql_client.execute_query = AsyncMock(return_value=graphql_device_status_response)

        await mock_device.get_detailed_device_status()

        # Verify execute_query was called
        mock_device.graphql_client.execute_query.assert_called_once()

    # -- solar tests -------------------------------------------------------

    @pytest.mark.asyncio
    async def test_get_solar_success(self, mock_device):
        """Test get_solar re-fetches status and extracts solar fields."""
        mock_device.graphql_client.execute_query = AsyncMock(
            return_value={
                "getDevice": {
                    "deviceStatus": {
                        "solarOverride": False,
                        "solarChargeAlways": True,
                        "solarMaxGridChargePercent": 50,
                        "chargeOutsideSchedules": False,
                        "online": True,
                    }
                }
            }
        )

        solar = await mock_device.get_solar()

        assert solar is not None
        assert solar["boost"] is False
        assert solar["solarChargeAlways"] is True
        assert solar["solarMaxGridChargePercent"] == 50
        assert solar["solarChargeOutsideSchedules"] is False
        mock_device.graphql_client.execute_query.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_solar_no_status(self, mock_device):
        """Test get_solar returns None when status fetch fails."""
        mock_device.graphql_client.execute_query = AsyncMock(return_value=None)

        solar = await mock_device.get_solar()
        assert solar is None

    @pytest.mark.asyncio
    async def test_get_solar_missing_fields(self, mock_device):
        """Test get_solar returns None values for missing solar fields."""
        mock_device.graphql_client.execute_query = AsyncMock(
            return_value={"getDevice": {"deviceStatus": {"online": True}}}
        )

        solar = await mock_device.get_solar()
        assert solar is not None
        assert solar["boost"] is None
        assert solar["solarChargeAlways"] is None
        assert solar["solarMaxGridChargePercent"] is None
        assert solar["solarChargeOutsideSchedules"] is None

    @pytest.mark.asyncio
    async def test_get_solar_charge_outside_schedules_ignores_schedule_lock(self, mock_device):
        """sysScheduleLock also drops during a Charge now session, so only chargeOutsideSchedules is used."""
        mock_device.graphql_client.execute_query = AsyncMock(
            return_value={"getDevice": {"deviceStatus": {"sysScheduleLock": False, "chargeOutsideSchedules": False}}}
        )

        solar = await mock_device.get_solar()

        assert solar["solarChargeOutsideSchedules"] is False

    def test_update_solar_status_from_device_status(self, mock_device: KonnectDevice) -> None:
        """Solar cache is populated from an already-fetched status without another request."""
        with patch.object(mock_device.graphql_client, "execute_query", AsyncMock()) as execute_query:
            solar = mock_device.update_solar_status_from_device_status(
                {
                    "solarOverride": True,
                    "solarChargeAlways": False,
                    "solarMaxGridChargePercent": 30,
                    "chargeOutsideSchedules": True,
                }
            )

        execute_query.assert_not_called()
        assert solar == {
            "boost": True,
            "solarChargeAlways": False,
            "solarMaxGridChargePercent": 30,
            "solarChargeOutsideSchedules": True,
        }
        assert mock_device.last_solar_status == solar
        assert mock_device.last_grid_charge_percent == 30

    @pytest.mark.asyncio
    async def test_set_solar_all_params(self, mock_device, graphql_set_solar_response):
        """Test set_solar with all optional parameters."""
        mock_device.graphql_client.set_solar = AsyncMock(return_value=True)

        result = await mock_device.set_solar(
            boost=True,
            charge_always=False,
            max_grid_charge_percent=75,
        )

        assert result is True
        mock_device.graphql_client.set_solar.assert_called_once_with(
            "test_device_123",
            {
                "override": True,
                "chargeAlways": False,
                "maxGridChargePercent": 75,
            },
        )

    @pytest.mark.asyncio
    async def test_set_solar_single_param(self, mock_device, graphql_set_solar_response):
        """Test set_solar with only one optional parameter."""
        mock_device.graphql_client.set_solar = AsyncMock(return_value=True)

        result = await mock_device.set_solar(boost=True)

        assert result is True
        mock_device.graphql_client.set_solar.assert_called_once_with(
            "test_device_123",
            {"override": True},
        )

    @pytest.mark.parametrize(
        ("sent_percents", "success", "expected"),
        [
            pytest.param([50], True, 50, id="remembers_sent_percent"),
            pytest.param([50, 0], True, 50, id="zero_keeps_previous"),
            pytest.param([50], False, None, id="failed_write_not_remembered"),
        ],
    )
    @pytest.mark.asyncio
    async def test_set_solar_remembers_grid_charge_percent(
        self, mock_device: KonnectDevice, sent_percents: list[int], success: bool, expected: int | None
    ) -> None:
        """The last non-zero percent is kept so it can be restored."""
        with patch.object(mock_device.graphql_client, "set_solar", AsyncMock(return_value=success)):
            for percent in sent_percents:
                await mock_device.set_solar(max_grid_charge_percent=percent)

        assert mock_device.last_grid_charge_percent == expected

    @pytest.mark.parametrize(
        ("status_percents", "expected"),
        [
            pytest.param([40], 40, id="remembers_read_percent"),
            pytest.param([40, 0], 40, id="zero_keeps_previous"),
            pytest.param([0], None, id="zero_not_remembered"),
        ],
    )
    @pytest.mark.asyncio
    async def test_get_solar_remembers_grid_charge_percent(
        self, mock_device: KonnectDevice, status_percents: list[int], expected: int | None
    ) -> None:
        """Percents read from the charger are remembered too, so a restart doesn't lose them while on."""
        responses = [
            {"getDevice": {"deviceStatus": {"solarMaxGridChargePercent": percent}}} for percent in status_percents
        ]
        with patch.object(mock_device.graphql_client, "execute_query", AsyncMock(side_effect=responses)):
            for _ in status_percents:
                await mock_device.get_solar()

        assert mock_device.last_grid_charge_percent == expected

    @pytest.mark.asyncio
    async def test_set_solar_failure(self, mock_device):
        """Test set_solar when API returns None."""
        mock_device.graphql_client.set_solar = AsyncMock(return_value=False)

        result = await mock_device.set_solar(boost=True)
        assert result is False

    # -- misc / lifecycle tests ---------------------------------------------

    def test_last_status_property(self, mock_device):
        """Test that last_status exposes the private _last_status field."""
        assert mock_device.last_status is None

        mock_device._last_status = {"evseState": "3"}
        assert mock_device.last_status == {"evseState": "3"}

    @pytest.mark.asyncio
    async def test_refresh_graphql_token(self, mock_device, mock_api):
        """Test _refresh_graphql_token refreshes the API client and returns its token/expiry."""
        mock_api.token = "new-token"
        mock_api.token_expiry_time = 12345
        mock_api.refresh_token = AsyncMock()

        token, expiry = await mock_device._refresh_graphql_token()

        mock_api.refresh_token.assert_awaited_once()
        assert token == "new-token"
        assert expiry == 12345

    @pytest.mark.asyncio
    async def test_close_noop_when_graphql_client_not_created(self, mock_device):
        """Test close() is a no-op if the GraphQL client was never lazily created."""
        assert mock_device._graphql_client is None
        await mock_device.close()  # should not raise
        assert mock_device._graphql_client is None

    @pytest.mark.asyncio
    async def test_close_closes_graphql_client(self, mock_device):
        """Test close() delegates to the GraphQL client's close() once created."""
        mock_device.graphql_client
        mock_device._graphql_client.close = AsyncMock()

        await mock_device.close()

        mock_device._graphql_client.close.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_reset_rcm_success(self, mock_device, graphql_command_success_response):
        """Test reset_rcm returns True on success."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=graphql_command_success_response)

        result = await mock_device.reset_rcm()

        assert result is True

    @pytest.mark.asyncio
    async def test_reset_rcm_failure(self, mock_device):
        """Test reset_rcm returns False when the mutation fails."""
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=None)

        result = await mock_device.reset_rcm()

        assert result is False

    @pytest.mark.asyncio
    async def test_enable_failure_leaves_user_lock_unchanged(self, mock_device):
        """Test enable() does not flip user_lock when the mutation fails."""
        mock_device.user_lock = False
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=None)

        result = await mock_device.enable()

        assert result is False
        assert mock_device.user_lock is False

    @pytest.mark.asyncio
    async def test_disable_failure_leaves_user_lock_unchanged(self, mock_device):
        """Test disable() does not flip user_lock when the mutation fails."""
        mock_device.user_lock = True
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=None)

        result = await mock_device.disable()

        assert result is False
        assert mock_device.user_lock is True

    @pytest.mark.asyncio
    async def test_enable_does_not_write_user_lock_on_success(self, mock_device, graphql_command_success_response):
        """Test enable() leaves user_lock to the status read-back rather than guessing it."""
        mock_device.user_lock = True
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=graphql_command_success_response)

        await mock_device.enable()

        assert mock_device.user_lock is True

    @pytest.mark.asyncio
    async def test_disable_does_not_write_user_lock_on_success(self, mock_device, graphql_command_success_response):
        """Test disable() leaves user_lock to the status read-back rather than guessing it."""
        mock_device.user_lock = False
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value=graphql_command_success_response)

        await mock_device.disable()

        assert mock_device.user_lock is False

    @pytest.mark.asyncio
    async def test_null_command_result_is_accepted_but_not_reported_as_done(self, mock_device, caplog):
        """Test a null runAEVCommand result counts as sent, and is logged as unconfirmed.

        The API returns null for commands that are queued, applied, or no-ops alike, so the
        result says nothing about whether the charger changed state.
        """
        mock_device.graphql_client.execute_mutation = AsyncMock(return_value={"runAEVCommand": None})

        with caplog.at_level(logging.DEBUG):
            result = await mock_device.enable()

        assert result is True
        assert "awaiting confirmation" in caplog.text
        assert "Successfully" not in caplog.text

    # -- status change logging ----------------------------------------------

    @pytest.mark.asyncio
    async def test_log_status_changes_detects_evse_and_online_changes(self, mock_device, caplog):
        """Test _log_status_changes logs when evseState or online flips between polls."""
        first_status = {"evseState": "1", "online": True}
        second_status = {"evseState": "3", "online": False}

        mock_device.graphql_client.execute_query = AsyncMock(
            side_effect=[
                {"getDevice": {"deviceStatus": first_status}},
                {"getDevice": {"deviceStatus": second_status}},
            ]
        )

        await mock_device.get_detailed_device_status()
        with caplog.at_level("INFO"):
            await mock_device.get_detailed_device_status()

        assert "EVSE state changed from 1 to 3" in caplog.text
        assert "Online state changed from True to False" in caplog.text

    @pytest.mark.asyncio
    async def test_log_status_changes_no_change_does_not_log(self, mock_device, caplog):
        """Test _log_status_changes stays quiet when nothing tracked has changed."""
        status = {"evseState": "1", "online": True}

        mock_device.graphql_client.execute_query = AsyncMock(
            side_effect=[
                {"getDevice": {"deviceStatus": dict(status)}},
                {"getDevice": {"deviceStatus": dict(status)}},
            ]
        )

        await mock_device.get_detailed_device_status()
        with caplog.at_level("INFO"):
            await mock_device.get_detailed_device_status()

        assert "EVSE state changed" not in caplog.text
        assert "Online state changed" not in caplog.text

    # -- get_last_charge() error branches ------------------------------------

    @pytest.mark.asyncio
    async def test_get_last_charge_graphql_error(self, mock_device):
        """Test get_last_charge returns None when the GraphQL call itself fails."""
        mock_device.graphql_client.execute_query = AsyncMock(return_value=None)

        result = await mock_device.get_last_charge()
        assert result is None

    @pytest.mark.asyncio
    async def test_get_last_charge_invalid_response_format(self, mock_device):
        """Test get_last_charge returns None when the response is missing expected keys."""
        invalid_response = {"unexpected": "shape"}
        mock_device.graphql_client.execute_query = AsyncMock(return_value=invalid_response)

        result = await mock_device.get_last_charge()
        assert result is None

    # -- get_device_info() error branches ------------------------------------

    @pytest.mark.asyncio
    async def test_get_device_info_graphql_error(self, mock_device):
        """Test get_device_info returns None when the GraphQL call itself fails."""
        mock_device.graphql_client.execute_query = AsyncMock(return_value=None)

        result = await mock_device.get_device_info()
        assert result is None

    @pytest.mark.asyncio
    async def test_get_device_info_invalid_response_format(self, mock_device):
        """Test get_device_info returns None when the response is missing 'getDevice'."""
        mock_device.graphql_client.execute_query = AsyncMock(return_value={"unexpected": "shape"})

        result = await mock_device.get_device_info()
        assert result is None


def _charge_history_page(count: int) -> dict:
    """Build a charge history response with count logs."""
    return {
        "getDevice": {
            "deviceCalculatedChargeLogs": [
                {"uuid": f"log_{i}", "startDateTime": "2026-11-19T02:04:22.000Z", "chargeEnergyTotal": 1.0}
                for i in range(count)
            ]
        }
    }


class TestGetChargeHistory:
    """Tests for KonnectDevice.get_charge_history()."""

    @pytest.mark.asyncio
    async def test_pages_until_a_short_page(self, mock_device: KonnectDevice) -> None:
        """Every page is fetched, so the whole history is returned."""
        query = AsyncMock(side_effect=[_charge_history_page(100), _charge_history_page(3)])
        with patch.object(mock_device.graphql_client, "execute_query", query):
            logs = await mock_device.get_charge_history("2000-01-01T00:00:00Z")

        assert logs is not None
        assert len(logs) == 103
        calls = query.call_args_list
        assert [call.kwargs["variables"]["offset"] for call in calls] == [0, 100]
        assert calls[0].kwargs["operation_name"] == "getDeviceChargeHistory"
        assert calls[0].kwargs["variables"] == {
            "id": "test_device_123",
            "limit": 100,
            "offset": 0,
            "dateFrom": "2000-01-01T00:00:00Z",
        }

    @pytest.mark.asyncio
    async def test_empty_history(self, mock_device: KonnectDevice) -> None:
        """A charger with no sessions returns an empty list rather than None."""
        query = AsyncMock(return_value=_charge_history_page(0))
        with patch.object(mock_device.graphql_client, "execute_query", query):
            assert await mock_device.get_charge_history("2000-01-01T00:00:00Z") == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "second_page",
        [
            pytest.param(None, id="request_failed"),
            pytest.param({"getDevice": None}, id="no_device"),
            pytest.param({"getDevice": {"deviceCalculatedChargeLogs": None}}, id="no_logs"),
        ],
    )
    async def test_any_failed_page_returns_none(
        self, mock_device: KonnectDevice, second_page: dict | None, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Part of the history would undercount, so nothing is returned."""
        query = AsyncMock(side_effect=[_charge_history_page(100), second_page])
        with patch.object(mock_device.graphql_client, "execute_query", query):
            assert await mock_device.get_charge_history("2000-01-01T00:00:00Z") is None
        assert "Failed to fetch the charge history for Test Device" in caplog.text

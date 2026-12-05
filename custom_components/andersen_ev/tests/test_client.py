"""Tests for KonnectClient Cognito auth and device-key-aware token refresh."""
# pylint: disable=protected-access

import json
import logging
import time
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import requests
from botocore.exceptions import ClientError, EndpointConnectionError, ReadTimeoutError
from pycognito.exceptions import ForceChangePasswordException

from andersen_ev.konnect.client import KonnectClient
from andersen_ev.konnect.const import API_DEVICES_URL, AUTH_RETRY_DELAYS, GRAPHQL_USER_MAP_URL, USER_AGENT
from andersen_ev.konnect.exceptions import AndersenApiError, AndersenAuthError, AndersenConnectionError

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_srp_auth_response(device_key=None):
    """Return a minimal AWS SRP authentication response dict."""
    result = {
        "AuthenticationResult": {
            "IdToken": "test-id-token",
            "TokenType": "Bearer",
            "ExpiresIn": 3600,
            "RefreshToken": "test-refresh-token",
        }
    }
    if device_key is not None:
        result["AuthenticationResult"]["NewDeviceMetadata"] = {"DeviceKey": device_key}
    return result


def _make_cognito_refresh_response():
    """Return a minimal Cognito REFRESH_TOKEN_AUTH AuthenticationResult (no RefreshToken)."""
    return {
        "AuthenticationResult": {
            "IdToken": "refreshed-id-token",
            "TokenType": "Bearer",
            "ExpiresIn": 3600,
        }
    }


# ---------------------------------------------------------------------------
# authenticate_user() — device key capture & device confirmation
# ---------------------------------------------------------------------------


class TestAuthenticate:
    """Tests for authenticate_user() device key capture and device confirmation."""

    @pytest.mark.asyncio
    async def test_authenticate_captures_device_key_and_confirms_device(self):
        """authenticate_user() stores device_key and calls confirm_device on NewDeviceMetadata."""
        client = KonnectClient("user@example.com", "password")
        auth_response = _make_srp_auth_response(device_key="dk-1")

        mock_aws_srp = MagicMock()
        mock_aws_srp.authenticate_user.return_value = auth_response

        with patch("andersen_ev.konnect.client.AWSSRP", return_value=mock_aws_srp):
            with patch.object(
                client,
                "_KonnectClient__fetchUsername",
                new=AsyncMock(return_value="test-username"),
            ):
                await client.authenticate_user()

        assert client.device_key == "dk-1"
        assert client.token == "test-id-token"
        assert client.refresh_token_value == "test-refresh-token"
        mock_aws_srp.confirm_device.assert_called_once_with(auth_response)

    @pytest.mark.asyncio
    async def test_authenticate_no_device_metadata_leaves_device_key_none(self):
        """authenticate_user() leaves device_key as None when no NewDeviceMetadata present."""
        client = KonnectClient("user@example.com", "password")
        auth_response = _make_srp_auth_response()  # no NewDeviceMetadata

        mock_aws_srp = MagicMock()
        mock_aws_srp.authenticate_user.return_value = auth_response

        with patch("andersen_ev.konnect.client.AWSSRP", return_value=mock_aws_srp):
            with patch.object(
                client,
                "_KonnectClient__fetchUsername",
                new=AsyncMock(return_value="test-username"),
            ):
                await client.authenticate_user()

        assert client.device_key is None
        assert client.token == "test-id-token"
        mock_aws_srp.confirm_device.assert_not_called()

    @pytest.mark.asyncio
    async def test_authenticate_continues_when_confirm_device_fails(self):
        """authenticate_user() succeeds and logs a warning if confirm_device raises."""
        client = KonnectClient("user@example.com", "password")
        auth_response = _make_srp_auth_response(device_key="dk-warn")

        mock_aws_srp = MagicMock()
        mock_aws_srp.authenticate_user.return_value = auth_response
        mock_aws_srp.confirm_device.side_effect = Exception("confirm failed")

        with patch("andersen_ev.konnect.client.AWSSRP", return_value=mock_aws_srp):
            with patch.object(
                client,
                "_KonnectClient__fetchUsername",
                new=AsyncMock(return_value="test-username"),
            ):
                # Should NOT raise despite confirm_device failure
                await client.authenticate_user()

        # The token should still be set; device_key captured from NewDeviceMetadata
        assert client.token == "test-id-token"
        assert client.device_key == "dk-warn"


# ---------------------------------------------------------------------------
# refresh_token() — device-key-aware path and fallbacks
# ---------------------------------------------------------------------------


class TestRefreshToken:
    """Tests for refresh_token() device-key-aware refresh and fallback behaviour."""

    @pytest.mark.asyncio
    async def test_refresh_uses_device_key(self):
        """refresh_token() calls REFRESH_TOKEN_AUTH with DEVICE_KEY and updates token fields."""
        client = KonnectClient("user@example.com", "password")
        client.refresh_token_value = "rt"
        client.device_key = "dk"

        mock_cognito = MagicMock()
        mock_cognito.initiate_auth.return_value = _make_cognito_refresh_response()

        with patch("andersen_ev.konnect.client.boto3") as mock_boto3:
            mock_boto3.client.return_value = mock_cognito
            await client.refresh_token()

        # Verify the Cognito client was created for the correct region
        mock_boto3.client.assert_called_once_with("cognito-idp", region_name="eu-west-1")

        # Verify initiate_auth was called with the expected parameters
        mock_cognito.initiate_auth.assert_called_once_with(
            ClientId="23s0olnnniu5472ons0d9uoqt9",
            AuthFlow="REFRESH_TOKEN_AUTH",
            AuthParameters={"REFRESH_TOKEN": "rt", "DEVICE_KEY": "dk"},
        )

        # Verify token fields were updated
        assert client.token == "refreshed-id-token"
        assert client.token_type == "Bearer"
        assert client.token_expires_in == 3600

    @pytest.mark.asyncio
    async def test_dead_refresh_token_falls_back_to_full_auth(self):
        """refresh_token() falls back to authenticate_user() on NotAuthorizedException."""
        client = KonnectClient("user@example.com", "password")
        client.refresh_token_value = "expired-rt"
        client.device_key = "dk"

        not_authorized = ClientError(
            {"Error": {"Code": "NotAuthorizedException", "Message": "Invalid Refresh Token"}},
            "InitiateAuth",
        )

        mock_cognito = MagicMock()
        mock_cognito.initiate_auth.side_effect = not_authorized

        with patch("andersen_ev.konnect.client.boto3") as mock_boto3:
            mock_boto3.client.return_value = mock_cognito
            with patch.object(client, "authenticate_user", new_callable=AsyncMock) as mock_full_auth:
                await client.refresh_token()

        mock_full_auth.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_no_token_or_device_key_falls_back_to_full_auth(self):
        """refresh_token() falls back immediately when refresh_token_value or device_key is absent."""
        client = KonnectClient("user@example.com", "password")
        # Both are None by default — guard should trigger before any Cognito call

        with patch.object(client, "authenticate_user", new_callable=AsyncMock) as mock_full_auth:
            await client.refresh_token()

        mock_full_auth.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_only_device_key_missing_falls_back_to_full_auth(self):
        """refresh_token() falls back when refresh_token_value is set but device_key is None."""
        client = KonnectClient("user@example.com", "password")
        client.refresh_token_value = "rt"
        # device_key remains None

        with patch.object(client, "authenticate_user", new_callable=AsyncMock) as mock_full_auth:
            await client.refresh_token()

        mock_full_auth.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_refresh_token_not_rotated_when_absent_from_response(self):
        """refresh_token() keeps the existing refresh_token_value when Cognito does not return a new one."""
        client = KonnectClient("user@example.com", "password")
        client.refresh_token_value = "original-rt"
        client.device_key = "dk"

        mock_cognito = MagicMock()
        mock_cognito.initiate_auth.return_value = _make_cognito_refresh_response()

        with patch("andersen_ev.konnect.client.boto3") as mock_boto3:
            mock_boto3.client.return_value = mock_cognito
            await client.refresh_token()

        # The stored refresh token must NOT have been overwritten
        assert client.refresh_token_value == "original-rt"

    @pytest.mark.asyncio
    async def test_refresh_updates_refresh_token_if_rotated(self):
        """refresh_token() replaces refresh_token_value when Cognito unexpectedly rotates it."""
        client = KonnectClient("user@example.com", "password")
        client.refresh_token_value = "old-rt"
        client.device_key = "dk"

        rotated_response = {
            "AuthenticationResult": {
                "IdToken": "new-id-token",
                "TokenType": "Bearer",
                "ExpiresIn": 3600,
                "RefreshToken": "rotated-rt",
            }
        }

        mock_cognito = MagicMock()
        mock_cognito.initiate_auth.return_value = rotated_response

        with patch("andersen_ev.konnect.client.boto3") as mock_boto3:
            mock_boto3.client.return_value = mock_cognito
            await client.refresh_token()

        assert client.refresh_token_value == "rotated-rt"


# ---------------------------------------------------------------------------
# _expiry_str()
# ---------------------------------------------------------------------------


class TestExpiryStr:
    """Tests for the _expiry_str() helper."""

    def test_unknown_when_expiry_not_set(self):
        """_expiry_str() returns 'unknown' when token_expiry_time is not set."""
        client = KonnectClient("user@example.com", "password")
        assert client._expiry_str() == "unknown"

    def test_formats_local_time_when_expiry_set(self):
        """_expiry_str() formats token_expiry_time as a local time string."""
        client = KonnectClient("user@example.com", "password")
        client.token_expiry_time = time.time() + 100

        expected = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(client.token_expiry_time))
        assert client._expiry_str() == expected


# ---------------------------------------------------------------------------
# is_token_valid()
# ---------------------------------------------------------------------------


class TestIsTokenValid:
    """Tests for is_token_valid()."""

    @pytest.mark.asyncio
    async def test_no_token_is_invalid(self):
        """is_token_valid() is False when there is no token."""
        client = KonnectClient("user@example.com", "password")
        client.token = None
        client.token_expiry_time = time.time() + 100

        assert await client.is_token_valid() is False

    @pytest.mark.asyncio
    async def test_no_expiry_time_is_invalid(self):
        """is_token_valid() is False when token_expiry_time is not set."""
        client = KonnectClient("user@example.com", "password")
        client.token = "tok"
        client.token_expiry_time = None

        assert await client.is_token_valid() is False

    @pytest.mark.asyncio
    async def test_expired_token_is_invalid(self):
        """is_token_valid() is False once token_expiry_time has passed."""
        client = KonnectClient("user@example.com", "password")
        client.token = "tok"
        client.token_expiry_time = time.time() - 10

        assert await client.is_token_valid() is False

    @pytest.mark.asyncio
    async def test_valid_token_is_valid(self):
        """is_token_valid() is True while token_expiry_time is in the future."""
        client = KonnectClient("user@example.com", "password")
        client.token = "tok"
        client.token_expiry_time = time.time() + 1000

        assert await client.is_token_valid() is True


class TestSignInBackoff:
    """Tests for the wait refresh_token() enforces after failed sign-ins."""

    @pytest.mark.asyncio
    async def test_failures_back_off_then_reset(self) -> None:
        """Each failure waits longer before Cognito is tried again, and a success clears the wait."""
        client = KonnectClient("user@example.com", "password")
        renew = AsyncMock(side_effect=ClientError({"Error": {"Code": "TooManyRequestsException"}}, "InitiateAuth"))
        waits = []
        with (
            patch.object(client, "_renew_token", renew),
            patch("andersen_ev.konnect.client.monotonic", return_value=1000.0),
        ):
            for _ in range(len(AUTH_RETRY_DELAYS) + 1):
                client._auth_retry_at = 0.0
                with pytest.raises(ClientError):
                    await client.refresh_token()
                waits.append(client._auth_retry_at - 1000.0)

            client._auth_retry_at = 0.0
            renew.side_effect = None
            await client.refresh_token()

        assert waits == [*AUTH_RETRY_DELAYS, AUTH_RETRY_DELAYS[-1]]
        assert client._auth_failures == 0

    @pytest.mark.asyncio
    async def test_no_sign_in_while_waiting(self) -> None:
        """Callers during the wait get a connection error without Cognito being called."""
        client = KonnectClient("user@example.com", "password")
        renew = AsyncMock(side_effect=AndersenAuthError("Failed to sign in"))
        with patch.object(client, "_renew_token", renew):
            with pytest.raises(AndersenAuthError):
                await client.refresh_token()
            with pytest.raises(AndersenConnectionError, match="Sign-in failed recently"):
                await client.refresh_token()

        renew.assert_awaited_once()


# ---------------------------------------------------------------------------
# ensure_valid_auth()
# ---------------------------------------------------------------------------


class TestEnsureValidAuth:
    """Tests for ensure_valid_auth()."""

    @pytest.mark.asyncio
    async def test_refreshes_when_token_invalid(self):
        """ensure_valid_auth() refreshes the token when it is not valid."""
        client = KonnectClient("user@example.com", "password")
        client.is_token_valid = AsyncMock(return_value=False)
        client.refresh_token = AsyncMock()

        await client.ensure_valid_auth()

        client.refresh_token.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_skips_refresh_when_token_valid(self):
        """ensure_valid_auth() does not refresh when the token is already valid."""
        client = KonnectClient("user@example.com", "password")
        client.is_token_valid = AsyncMock(return_value=True)
        client.refresh_token = AsyncMock()
        client.token_expiry_time = time.time() + 1000

        await client.ensure_valid_auth()

        client.refresh_token.assert_not_awaited()


# ---------------------------------------------------------------------------
# getDevices()
# ---------------------------------------------------------------------------


class TestGetDevices:
    """Tests for getDevices()."""

    @pytest.mark.asyncio
    async def test_get_devices_success(self):
        """getDevices() returns KonnectDevice objects built from the response body."""
        client = KonnectClient("user@example.com", "password")
        client.ensure_valid_auth = AsyncMock()
        client.token = "abc"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "devices": [
                {"id": "dev1", "friendlyName": "My Charger", "userLock": True},
                {"id": "dev2", "friendlyName": "", "userLock": False},
            ]
        }

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.return_value = mock_response
            devices = await client.getDevices()

        assert len(devices) == 2
        assert devices[0].device_id == "dev1"
        assert devices[0].friendly_name == "My Charger"
        assert devices[0].user_lock is True
        # Empty friendlyName falls back to the default "Andersen" name.
        assert devices[1].friendly_name == "Andersen"
        mock_requests.get.assert_called_once_with(
            API_DEVICES_URL,
            headers={"Authorization": "Bearer abc", "User-Agent": USER_AGENT},
            timeout=30,
        )
        client.ensure_valid_auth.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_get_devices_empty_list(self):
        """getDevices() returns an empty list when the API reports no devices."""
        client = KonnectClient("user@example.com", "password")
        client.ensure_valid_auth = AsyncMock()
        client.token = "abc"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"devices": []}

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.return_value = mock_response
            devices = await client.getDevices()

        assert devices == []

    @pytest.mark.asyncio
    async def test_get_devices_missing_devices_key_raises_api_error(self):
        """getDevices() raises AndersenApiError when the response body has no 'devices' key at all."""
        client = KonnectClient("user@example.com", "password")
        client.ensure_valid_auth = AsyncMock()
        client.token = "abc"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"unexpected": "shape"}

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.return_value = mock_response
            with pytest.raises(AndersenApiError):
                await client.getDevices()

    @pytest.mark.asyncio
    async def test_get_devices_retries_after_401(self):
        """getDevices() refreshes the token and retries once on a 401."""
        client = KonnectClient("user@example.com", "password")
        client.ensure_valid_auth = AsyncMock()
        client.refresh_token = AsyncMock()
        client.token = "abc"

        unauthorized_response = MagicMock()
        unauthorized_response.status_code = 401
        unauthorized_response.text = "Unauthorized"

        ok_response = MagicMock()
        ok_response.status_code = 200
        ok_response.json.return_value = {"devices": []}

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.side_effect = [unauthorized_response, ok_response]
            devices = await client.getDevices()

        assert devices == []
        client.refresh_token.assert_awaited_once()
        assert mock_requests.get.call_count == 2

    @pytest.mark.asyncio
    async def test_get_devices_gives_up_after_a_second_401(self) -> None:
        """A token the API keeps refusing is refreshed once, rather than in an endless loop."""
        client = KonnectClient("user@example.com", "password")
        client.token = "abc"
        unauthorized_response = MagicMock(status_code=401, text="Unauthorized")

        with (
            patch.object(client, "ensure_valid_auth", AsyncMock()),
            patch.object(client, "refresh_token", AsyncMock()) as refresh_token,
            patch("andersen_ev.konnect.client.requests") as mock_requests,
        ):
            mock_requests.get.return_value = unauthorized_response
            with pytest.raises(AndersenConnectionError):
                await client.getDevices()

        refresh_token.assert_awaited_once()
        assert mock_requests.get.call_count == 2

    @pytest.mark.asyncio
    async def test_get_devices_non_200_raises_connection_error(self):
        """getDevices() raises AndersenConnectionError on an unexpected status code."""
        client = KonnectClient("user@example.com", "password")
        client.ensure_valid_auth = AsyncMock()
        client.token = "abc"

        error_response = MagicMock()
        error_response.status_code = 500
        error_response.text = "Server error"

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.return_value = error_response
            with pytest.raises(AndersenConnectionError):
                await client.getDevices()


@pytest.fixture
def rest_client() -> Iterator[tuple[KonnectClient, AsyncMock, AsyncMock]]:
    """Yield an authenticated client with its ensure_valid_auth and refresh_token mocked."""
    client = KonnectClient("user@example.com", "password")
    client.token = "abc"
    with (
        patch.object(client, "ensure_valid_auth", AsyncMock()) as ensure_valid_auth,
        patch.object(client, "refresh_token", AsyncMock()) as refresh_token,
    ):
        yield client, ensure_valid_auth, refresh_token


def _json_response(status_code: int, body: object) -> MagicMock:
    response = MagicMock()
    response.status_code = status_code
    response.text = str(body)
    response.json.return_value = body
    return response


class TestGetDevice:
    """Tests for getDevice(), the REST call on the mobile-staging host."""

    @pytest.mark.asyncio
    async def test_get_device_success(self, rest_client: tuple[KonnectClient, AsyncMock, AsyncMock]) -> None:
        """getDevice() calls the staging host and returns the userDevice object."""
        client, ensure_valid_auth, _ = rest_client
        user_device = {"device": {"id": 1}, "info": {}, "status": {"sysUserMaxChargeAmpSet": 16}}

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.return_value = _json_response(200, {"userDevice": user_device})
            result = await client.getDevice("dev1")

        assert result == user_device
        mock_requests.get.assert_called_once_with(
            "https://mobile-staging.andersen-ev.com/api/getDevice",
            params={"deviceId": "dev1"},
            headers={"Authorization": "Bearer abc", "User-Agent": USER_AGENT},
            timeout=30,
        )
        ensure_valid_auth.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_get_device_logs_request_and_redacted_response(
        self, rest_client: tuple[KonnectClient, AsyncMock, AsyncMock], caplog: pytest.LogCaptureFixture
    ) -> None:
        """The REST call and response are logged at debug, without account emails."""
        client, _, _ = rest_client
        body = {
            "userDevice": {
                "device": {
                    "customer_id": "owner@example.com",
                    "shared_customers": [{"customerId": "owner@example.com", "email": "owner@example.com"}],
                },
                "status": {"sysUserMaxChargeAmpSet": 16},
            }
        }

        with (
            caplog.at_level(logging.DEBUG, logger="andersen_ev.konnect.client"),
            patch("andersen_ev.konnect.client.requests") as mock_requests,
        ):
            mock_requests.get.return_value = _json_response(200, body)
            await client.getDevice("dev1")

        assert "Calling REST GET https://mobile-staging.andersen-ev.com/api/getDevice?deviceId=dev1" in caplog.text
        assert "REST getDevice dev1 (initial)" in caplog.text
        assert "'sysUserMaxChargeAmpSet': 16" in caplog.text
        assert "owner@example.com" not in caplog.text

    @pytest.mark.asyncio
    async def test_later_responses_log_only_changes(
        self, rest_client: tuple[KonnectClient, AsyncMock, AsyncMock], caplog: pytest.LogCaptureFixture
    ) -> None:
        """After the first response, only changed fields are logged, and nothing when nothing changed."""
        client, _, _ = rest_client
        bodies = [
            {"userDevice": {"status": {"sysUserMaxChargeAmpSet": 16, "sysTime": "2026-10-24T12:00:00+01:00"}}},
            {"userDevice": {"status": {"sysUserMaxChargeAmpSet": 16, "sysTime": "2026-10-24T12:00:00+01:00"}}},
            {"userDevice": {"status": {"sysUserMaxChargeAmpSet": 32, "sysTime": "2026-10-24T12:01:00+01:00"}}},
        ]

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.side_effect = [_json_response(200, body) for body in bodies]
            await client.getDevice("dev1")
            caplog.clear()
            with caplog.at_level(logging.DEBUG, logger="andersen_ev.konnect.client"):
                await client.getDevice("dev1")
                unchanged = caplog.text
                await client.getDevice("dev1")

        assert "REST getDevice dev1" not in unchanged
        assert (
            "REST getDevice dev1: userDevice.status.sysTime -> '2026-10-24T12:01:00+01:00', "
            "userDevice.status.sysUserMaxChargeAmpSet -> 32"
        ) in caplog.text

    @pytest.mark.asyncio
    async def test_get_device_retries_once_after_401(
        self, rest_client: tuple[KonnectClient, AsyncMock, AsyncMock]
    ) -> None:
        """getDevice() refreshes the token and retries once on a 401."""
        client, _, refresh_token = rest_client

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.side_effect = [
                _json_response(401, "Unauthorized"),
                _json_response(200, {"userDevice": {"status": {}}}),
            ]
            result = await client.getDevice("dev1")

        assert result == {"status": {}}
        refresh_token.assert_awaited_once()
        assert mock_requests.get.call_count == 2

    @pytest.mark.parametrize(
        "status_code",
        [pytest.param(500, id="server_error"), pytest.param(401, id="still_unauthorized_after_refresh")],
    )
    @pytest.mark.asyncio
    async def test_get_device_bad_status_raises_connection_error(
        self, rest_client: tuple[KonnectClient, AsyncMock, AsyncMock], status_code: int
    ) -> None:
        """getDevice() raises AndersenConnectionError when the call doesn't succeed."""
        client, _, _ = rest_client

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.return_value = _json_response(status_code, "error")
            with pytest.raises(AndersenConnectionError):
                await client.getDevice("dev1")

    @pytest.mark.parametrize(
        "body",
        [
            pytest.param({"data": {"userDevice": {"status": {}}}}, id="nested_under_data"),
            pytest.param({"userDevice": {"info": {}}}, id="no_status"),
            pytest.param({"userDevice": {"status": None}}, id="null_status"),
            pytest.param(["not", "a", "dict"], id="not_an_object"),
        ],
    )
    @pytest.mark.asyncio
    async def test_get_device_unexpected_shape_raises_api_error(
        self, rest_client: tuple[KonnectClient, AsyncMock, AsyncMock], body: object
    ) -> None:
        """getDevice() raises AndersenApiError when there's no userDevice.status object."""
        client, _, _ = rest_client

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.return_value = _json_response(200, body)
            with pytest.raises(AndersenApiError):
                await client.getDevice("dev1")

    @pytest.mark.asyncio
    async def test_get_device_non_json_body_raises_api_error(
        self, rest_client: tuple[KonnectClient, AsyncMock, AsyncMock]
    ) -> None:
        """getDevice() raises AndersenApiError when the body isn't JSON."""
        client, _, _ = rest_client
        response = _json_response(200, None)
        response.json.side_effect = ValueError("not json")

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.get.return_value = response
            with pytest.raises(AndersenApiError):
                await client.getDevice("dev1")

    @pytest.mark.asyncio
    async def test_get_device_request_exception_raises_connection_error(
        self, rest_client: tuple[KonnectClient, AsyncMock, AsyncMock]
    ) -> None:
        """A network failure is raised as AndersenConnectionError so the coordinator handles it."""
        client, _, _ = rest_client

        with patch(
            "andersen_ev.konnect.client.requests.get",
            side_effect=requests.ConnectionError("unreachable"),
        ):
            with pytest.raises(AndersenConnectionError):
                await client.getDevice("dev1")


# ---------------------------------------------------------------------------
# __fetchUsername()
# ---------------------------------------------------------------------------


class TestFetchUsername:
    """Tests for the private __fetchUsername() helper."""

    @pytest.mark.asyncio
    async def test_success_returns_username(self):
        """A 200 response with a 'username' key returns that username."""
        client = KonnectClient("user@example.com", "password")

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"username": "abc-123:1"}

        with patch("andersen_ev.konnect.client.requests") as mock_requests:
            mock_requests.post.return_value = mock_response
            username = await client._KonnectClient__fetchUsername()

        assert username == "abc-123:1"
        mock_requests.post.assert_called_once_with(
            GRAPHQL_USER_MAP_URL,
            json={"email": "user@example.com"},
            headers={"User-Agent": USER_AGENT},
            timeout=30,
        )


def _client_error(code: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": code}}, "InitiateAuth")


SIGN_IN_ERRORS = [
    pytest.param(_client_error("NotAuthorizedException"), AndersenAuthError, id="wrong_password"),
    pytest.param(_client_error("UserNotFoundException"), AndersenAuthError, id="unknown_user"),
    pytest.param(_client_error("PasswordResetRequiredException"), AndersenAuthError, id="password_reset_required"),
    pytest.param(_client_error("UserNotConfirmedException"), AndersenAuthError, id="unconfirmed_user"),
    pytest.param(ForceChangePasswordException("change it"), AndersenAuthError, id="password_change_required"),
    pytest.param(NotImplementedError("CUSTOM_CHALLENGE"), AndersenAuthError, id="unsupported_challenge"),
    pytest.param(_client_error("TooManyRequestsException"), AndersenConnectionError, id="throttled"),
    pytest.param(_client_error("InternalErrorException"), AndersenConnectionError, id="cognito_error"),
    pytest.param(EndpointConnectionError(endpoint_url="https://cognito"), AndersenConnectionError, id="network"),
    pytest.param(ReadTimeoutError(endpoint_url="https://cognito"), AndersenConnectionError, id="timeout"),
]


class TestSignInErrors:
    """Only problems with the account are auth errors; anything temporary is a connection error."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("error", "expected"), SIGN_IN_ERRORS)
    async def test_authenticate_user(self, error: Exception, expected: type[Exception]) -> None:
        """A full sign-in raises an auth error only when the account needs fixing."""
        client = KonnectClient("user@example.com", "password")
        aws_srp = MagicMock()
        aws_srp.authenticate_user.side_effect = error

        with (
            patch("andersen_ev.konnect.client.AWSSRP", return_value=aws_srp),
            patch.object(client, "_KonnectClient__fetchUsername", AsyncMock(return_value="test-username")),
            pytest.raises(expected),
        ):
            await client.authenticate_user()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("error", "expected"),
        [param for param in SIGN_IN_ERRORS if param.id != "wrong_password"],
    )
    async def test_refresh_token(self, error: Exception, expected: type[Exception]) -> None:
        """A token refresh failing for a temporary reason is a connection error, not an auth error."""
        client = KonnectClient("user@example.com", "password")
        client.refresh_token_value = "rt"
        client.device_key = "dk"

        with patch("andersen_ev.konnect.client.boto3") as boto3:
            boto3.client.return_value.initiate_auth.side_effect = error
            with pytest.raises(expected):
                await client.refresh_token()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("response", "expected"),
        [
            pytest.param(
                _json_response(200, {"error": "Pending user with email not found"}),
                AndersenAuthError,
                id="unknown_email",
            ),
            pytest.param(_json_response(503, "Service Unavailable"), AndersenConnectionError, id="server_error"),
            pytest.param(
                MagicMock(status_code=200, json=MagicMock(side_effect=ValueError("not json"))),
                AndersenConnectionError,
                id="unreadable_response",
            ),
            pytest.param(requests.ConnectionError("no route"), AndersenConnectionError, id="network"),
            pytest.param(_json_response(200, None), AndersenConnectionError, id="null_body"),
            pytest.param(_json_response(200, []), AndersenConnectionError, id="list_body"),
        ],
    )
    async def test_username_lookup(self, response: MagicMock | Exception, expected: type[Exception]) -> None:
        """Only an email the service doesn't know is an auth error."""
        client = KonnectClient("user@example.com", "password")

        with patch("andersen_ev.konnect.client.requests.post", side_effect=[response]), pytest.raises(expected):
            await client.authenticate_user()


def test_user_agent_names_integration_and_release() -> None:
    """The User-Agent carries the integration name and the manifest's release version."""
    manifest = json.loads((Path(__file__).resolve().parent.parent / "manifest.json").read_text())
    assert USER_AGENT == f"hassio-andersen-ev/{manifest['version']}"

"""Tests for the charge history energy totals."""

from datetime import UTC, datetime
from typing import Any

import pytest

from andersen_ev.charge_history import HISTORY_START, ChargeHistory, parse_time

# Two sessions from the charge history, newest first as the API returns them.
LOGS = [
    {"uuid": "dev_2026-11-19T08:55:51Z", "startDateTime": "2026-11-19T08:55:51.000Z", "chargeEnergyTotal": 1.5},
    {"uuid": "dev_2026-11-19T02:04:22Z", "startDateTime": "2026-11-19T02:04:22.000Z", "chargeEnergyTotal": 6.5},
]
# The live status for the newer session; its start is a few seconds before the charge log's.
LIVE_NEWER = {"chargeStatus": {"start": "2026-11-19T08:55:46Z", "chargeEnergyTotal": 2.0}}


def _history(logs: list[dict[str, Any]] | None = None) -> ChargeHistory:
    history = ChargeHistory()
    history.merge(LOGS if logs is None else logs)
    return history


def _live(start: str | None, energy: Any) -> dict[str, Any]:
    return {"chargeStatus": {"start": start, "chargeEnergyTotal": energy}}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("2026-11-19T08:55:51.000Z", datetime(2026, 11, 19, 8, 55, 51, tzinfo=UTC), id="api_time"),
        pytest.param("not a time", None, id="unparseable"),
        pytest.param("2026-13-01T00:00:00Z", None, id="invalid_month"),
        pytest.param(None, None, id="missing"),
    ],
)
def test_parse_time(value: Any, expected: datetime | None) -> None:
    """API timestamps parse to aware datetimes, and anything unusable to None."""
    assert parse_time(value) == expected


class TestChargeHistory:
    """Tests for ChargeHistory."""

    def test_nothing_known_until_loaded(self) -> None:
        """Before the first fetch succeeds there are no totals, and the next fetch loads every session."""
        history = ChargeHistory()
        history.recalculate(LIVE_NEWER, None)

        assert history.loaded is False
        assert history.date_from == HISTORY_START
        assert history.total is None
        assert history.counted is None

    def test_totals_every_session(self) -> None:
        """The total is the sum of every session's energy."""
        history = _history()
        history.recalculate({}, None)

        assert history.total == 8.0
        assert history.counted == 8.0

    def test_empty_history_totals_zero(self) -> None:
        """A charger with no sessions yet totals 0 and keeps fetching from the start."""
        history = _history([])
        history.recalculate({}, None)

        assert history.date_from == HISTORY_START
        assert history.total == 0.0

    @pytest.mark.parametrize(
        ("logs", "expected"),
        [
            pytest.param(LOGS[:1], "2026-11-19T08:55:51.000Z", id="one_session"),
            pytest.param(LOGS, "2026-11-19T02:04:22.000Z", id="sessions_within_a_day_of_the_newest"),
            pytest.param(
                [*LOGS, {"uuid": "old", "startDateTime": "2026-11-18T02:04:00.000Z", "chargeEnergyTotal": 9.0}],
                "2026-11-19T02:04:22.000Z",
                id="older_sessions_left_out",
            ),
        ],
    )
    def test_next_fetch_starts_at_the_earliest_recent_session(self, logs: list[dict[str, Any]], expected: str) -> None:
        """Recent sessions are fetched again from one's exact start, so the API returns them whole."""
        assert _history(logs).date_from == expected

    def test_log_finished_after_the_next_sessions_is_picked_up(self) -> None:
        """Back-to-back sessions: the earlier one's final log can arrive after the later one's first log."""
        history = _history([{**LOGS[1], "chargeEnergyTotal": 3.0}])
        history.merge([LOGS[0]])

        assert history.date_from == LOGS[1]["startDateTime"]
        history.merge(LOGS)
        history.recalculate({}, None)
        assert history.total == 8.0

    def test_refetched_session_replaces_its_earlier_energy(self) -> None:
        """A session fetched again, such as one still running, is updated rather than counted twice."""
        history = _history()
        history.merge([{**LOGS[0], "chargeEnergyTotal": 3.0}])
        history.recalculate({}, None)

        assert history.total == 9.5

    @pytest.mark.parametrize(
        "log",
        [
            pytest.param({"startDateTime": "2026-11-18T02:00:00Z", "chargeEnergyTotal": 1.0}, id="no_uuid"),
            pytest.param({"uuid": "x", "startDateTime": None, "chargeEnergyTotal": 1.0}, id="no_start"),
        ],
    )
    def test_unusable_logs_are_skipped(self, log: dict[str, Any]) -> None:
        """Logs without an id or a start time can't be matched or ordered, so they are left out."""
        history = _history([*LOGS, log])
        history.recalculate({}, None)

        assert history.total == 8.0

    def test_missing_energy_counts_as_zero(self) -> None:
        """A log with no energy adds nothing."""
        history = _history([{**LOGS[0], "chargeEnergyTotal": None}])
        history.recalculate({}, None)

        assert history.total == 0.0

    def test_live_session_replaces_its_charge_log(self) -> None:
        """The live session matches its charge log despite their starts differing by seconds."""
        history = _history()
        history.recalculate(LIVE_NEWER, None)

        assert history.total == 8.5

    def test_live_session_never_lowers_its_charge_log(self) -> None:
        """The live status can lag behind the charge log after the subscription drops."""
        history = _history()
        history.recalculate(_live("2026-11-19T08:55:46Z", 1.0), None)

        assert history.total == 8.0

    @pytest.mark.parametrize(
        "start",
        [
            pytest.param("2026-11-19T10:00:00Z", id="no_charge_log_yet"),
            pytest.param("2026-11-19T08:58:52Z", id="too_far_from_a_charge_log"),
        ],
    )
    def test_live_session_without_a_charge_log_is_added(self, start: str) -> None:
        """A live session with no charge log within the match window counts on its own."""
        history = _history()
        history.recalculate(_live(start, 2.0), None)

        assert history.total == 10.0

    @pytest.mark.parametrize(
        "live_status",
        [
            pytest.param({}, id="no_charge_status"),
            pytest.param(_live("2026-11-19T10:00:00Z", None), id="no_energy"),
            pytest.param(_live("2026-11-19T10:00:00Z", True), id="bool_energy"),
            pytest.param(_live(None, 2.0), id="no_start"),
        ],
    )
    def test_unusable_live_status_is_ignored(self, live_status: dict[str, Any]) -> None:
        """Live status without a usable start or energy leaves the charge log totals alone."""
        history = _history()
        history.recalculate(live_status, None)

        assert history.total == 8.0

    def test_total_never_drops(self) -> None:
        """A new session can start before the last one's charge log appears."""
        history = _history()
        history.recalculate(_live("2026-11-19T10:00:00Z", 2.0), None)
        assert history.total == 10.0

        history.recalculate(_live("2026-11-19T11:00:00Z", 0.5), None)
        assert history.total == 10.0

        history.merge([{"uuid": "dev_10", "startDateTime": "2026-11-19T10:00:05Z", "chargeEnergyTotal": 2.0}])
        history.recalculate(_live("2026-11-19T11:00:00Z", 0.5), None)
        assert history.total == 10.5

    def test_counted_never_drops(self) -> None:
        """A session running at the start, whose log arrives after the next session begins, is never counted."""
        history = _history()
        count_from = datetime(2026, 11, 19, 9, 0, tzinfo=UTC)
        history.recalculate(_live("2026-11-19T08:59:00Z", 2.0), count_from)
        assert history.counted == 0.0

        history.recalculate(_live("2026-11-19T10:00:00Z", 0.5), count_from)
        assert history.counted == 0.5

        history.merge([{"uuid": "dev_0859", "startDateTime": "2026-11-19T08:59:05Z", "chargeEnergyTotal": 2.0}])
        history.recalculate(_live("2026-11-19T10:00:00Z", 0.5), count_from)
        assert history.counted == 0.5
        assert history.total == 10.5

    @pytest.mark.parametrize(
        ("count_from", "live_status", "expected"),
        [
            pytest.param(None, {}, 8.0, id="every_session"),
            pytest.param(datetime(2026, 11, 19, 3, 0, tzinfo=UTC), {}, 1.5, id="sessions_from_the_start"),
            pytest.param(datetime(2026, 11, 19, 9, 0, tzinfo=UTC), {}, 0.0, id="no_sessions_yet"),
            pytest.param(
                datetime(2026, 11, 19, 9, 0, tzinfo=UTC), LIVE_NEWER, 0.0, id="running_session_counts_as_before"
            ),
            pytest.param(
                datetime(2026, 11, 19, 9, 0, tzinfo=UTC),
                _live("2026-11-19T10:00:00Z", 2.0),
                2.0,
                id="later_live_session_counts",
            ),
        ],
    )
    def test_counted_from(self, count_from: datetime | None, live_status: dict[str, Any], expected: float) -> None:
        """Only sessions that started from the count-from time on are counted."""
        history = _history()
        history.recalculate(live_status, count_from)

        assert history.counted == expected

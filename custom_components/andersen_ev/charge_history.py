"""Energy totals worked out from a charger's charge logs and its live charge session."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.util import dt as dt_util

# Before any charger's first session, so the first load gets every session whole.
HISTORY_START = "2000-01-01T00:00:00Z"
# The live session's start can be a few seconds off its charge log's.
LIVE_SESSION_MATCH = timedelta(minutes=2)
# Sessions often start seconds apart, so one's log can be added or finished after the next one's.
REFETCH_WINDOW = timedelta(days=1)


def parse_time(value: Any) -> datetime | None:
    """Parse an API timestamp into an aware datetime, or None if unusable."""
    if not isinstance(value, str):
        return None
    try:
        return dt_util.parse_datetime(value)
    except ValueError:
        return None


def _energy(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


@dataclass(frozen=True, slots=True)
class ChargeSession:
    """One charge session: when it started and the energy delivered, in kWh."""

    start: datetime
    energy: float
    # The start as the API gave it, for fetching from exactly this session.
    raw_start: str = ""


class ChargeHistory:
    """A charger's charge sessions, and the energy totals worked out from them."""

    def __init__(self) -> None:
        """Initialize an empty history."""
        self._sessions: dict[str, ChargeSession] = {}
        self.loaded = False
        # Whether the last fetch succeeded, so the totals include sessions up to now.
        self.last_fetch_ok = False
        # Energy over every session, and over the sessions started from the count-from time on, kWh. Neither goes
        # down, so a session briefly missing between its live status and its charge log doesn't show as a drop.
        self.total: float | None = None
        self.counted: float | None = None

    @property
    def date_from(self) -> str:
        """Return where the next fetch starts: the earliest session started within a day of the newest.

        A session's exact start is used, since a dateFrom inside a session returns only part of it.
        """
        if not self._sessions:
            return HISTORY_START
        newest = max(session.start for session in self._sessions.values())
        recent = [session for session in self._sessions.values() if session.start >= newest - REFETCH_WINDOW]
        return min(recent, key=lambda session: session.start).raw_start

    def merge(self, logs: list[dict[str, Any]]) -> None:
        """Add or update sessions from a charge history fetch."""
        for log in logs:
            uuid, raw_start = log.get("uuid"), log.get("startDateTime")
            if not uuid or not isinstance(raw_start, str) or (start := parse_time(raw_start)) is None:
                continue
            self._sessions[uuid] = ChargeSession(start, _energy(log.get("chargeEnergyTotal")) or 0.0, raw_start)
        self.loaded = True

    def recalculate(self, live_status: dict[str, Any], count_from: datetime | None) -> None:
        """Work out the totals, with the live session's energy in place of its possibly older charge log."""
        if not self.loaded:
            return
        sessions = list(self._sessions.values())
        live = live_status.get("chargeStatus") or {}
        if (live_start := parse_time(live.get("start"))) and (live_energy := _energy(live.get("chargeEnergyTotal"))):
            nearest = min(sessions, key=lambda session: abs(session.start - live_start), default=None)
            if nearest and abs(nearest.start - live_start) <= LIVE_SESSION_MATCH:
                sessions.remove(nearest)
                sessions.append(ChargeSession(nearest.start, max(nearest.energy, live_energy)))
            else:
                sessions.append(ChargeSession(live_start, live_energy))
        total = sum(session.energy for session in sessions)
        counted = sum(session.energy for session in sessions if count_from is None or session.start >= count_from)
        self.total = total if self.total is None else max(self.total, total)
        self.counted = counted if self.counted is None else max(self.counted, counted)

"""Constants for the Andersen EV integration."""

from datetime import timedelta

DOMAIN = "andersen_ev"

# Configuration
CONF_EMAIL = "email"
CONF_PASSWORD = "password"
# Option: when Lifetime Energy counts from, as an ISO timestamp; absent counts every session.
CONF_LIFETIME_ENERGY_FROM = "lifetime_energy_from"
# Form fields that set CONF_LIFETIME_ENERGY_FROM.
CONF_LIFETIME_ENERGY_START = "lifetime_energy_start"
CONF_LIFETIME_ENERGY_DATE = "lifetime_energy_date"
LIFETIME_ENERGY_START_ALL = "all_history"
LIFETIME_ENERGY_START_NOW = "now"
LIFETIME_ENERGY_START_DATE = "date"

# Defaults
DEFAULT_SCAN_INTERVAL = 60  # seconds
# Wait before resubscribing after the live status subscription drops; doubles per failure.
SUBSCRIPTION_RETRY_MIN = 5  # seconds
SUBSCRIPTION_RETRY_MAX = 300  # seconds
# Entities fed by the subscription go unavailable once it has been disconnected this long.
LIVE_STATUS_TIMEOUT = timedelta(minutes=5)
# How long setup waits for the first subscription payload before creating entities anyway.
LIVE_STATUS_SETUP_TIMEOUT = 5  # seconds
# Charge logs only change when a session ends, which the subscription reports, so they're rarely polled.
CHARGE_LOGS_INTERVAL = timedelta(minutes=30)
# Wait after a session ends before fetching its charge log, giving Andersen time to write it.
CHARGE_LOGS_AFTER_SESSION = timedelta(minutes=2)
# Waits before retrying failed charge log fetches, longest repeated.
CHARGE_LOGS_RETRY = (
    timedelta(minutes=1),
    timedelta(minutes=2),
    timedelta(minutes=5),
    timedelta(minutes=15),
    timedelta(hours=1),
)
# Pause between charge history pages, to spread out the first load's requests.
CHARGE_HISTORY_PAGE_DELAY = 2  # seconds

# Converts charge current to power, as the Konnect+ app does (32 A gives 7.2 kW).
KW_PER_AMP = 0.225
# The only user max charge currents the charger applies; it silently ignores anything else.
ALLOWED_USER_MAX_AMPS = (10, 16, 24, 32)

# As in the app, firmware below this has 5 schedule slots, and from it 10.
FW_VERSION_FOR_ADVANCED_USE = 500
SCHEDULE_SLOT_COUNT_OLD_FW = 5
SCHEDULE_SLOT_COUNT = 10

# Services
SERVICE_DISABLE_ALL_SCHEDULES = "disable_all_schedules"
SERVICE_GET_DEVICE_INFO = "get_device_info"
SERVICE_GET_DEVICE_STATUS = "get_device_status"
SERVICE_RCM_RESET = "reset_rcm"

# Attributes
ATTR_DEVICE_ID = "device_id"
ATTR_DURATION = "duration"
ATTR_CHARGE_COST_TOTAL = "charge_cost_total"
ATTR_CHARGE_ENERGY_TOTAL = "charge_energy_total"
ATTR_GRID_COST_TOTAL = "grid_cost_total"
ATTR_GRID_ENERGY_TOTAL = "grid_energy_total"
ATTR_SOLAR_ENERGY_TOTAL = "solar_energy_total"
ATTR_SOLAR_COST_TOTAL = "solar_cost_total"
ATTR_SURPLUS_USED_COST_TOTAL = "surplus_used_cost_total"
ATTR_SURPLUS_USED_ENERGY_TOTAL = "surplus_used_energy_total"

# Andersen's API reports an internal product name ("Thurlestone") that is not the name the
# charger is sold under and does not appear anywhere in the Konnect+ app. Map the product
# ids we have confirmed against a real charger onto the marketed model name. The id
# is used as the key rather than the name because it is a stable identifier, while the name
# is free text. Anything not listed here falls back to whatever the API reports.
PRODUCT_NAMES = {
    "30": "A2",
}

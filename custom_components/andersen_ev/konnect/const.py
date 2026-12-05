"""Constants for the Andersen Konnect API client."""

import json
from pathlib import Path

DOMAIN = "konnect"

# Andersen asked for this on every request so they can trace traffic to the integration and release.
_VERSION = json.loads((Path(__file__).resolve().parent.parent / "manifest.json").read_text())["version"]
USER_AGENT = f"hassio-andersen-ev/{_VERSION}"

GRAPHQL_URL = "https://graphql-mobile.andersen-ev.com"
# gql's default of 10 s is too short for the charge history when the API is busy.
GRAPHQL_EXECUTE_TIMEOUT = 30  # seconds
# Waits before signing in again after a failed sign-in or token refresh, longest repeated, so every
# caller retrying at once can't hammer Cognito.
AUTH_RETRY_DELAYS = (60, 120, 300, 900, 3600)  # seconds
# A subscription that stays up this long resets the reconnect backoff and allows another token refresh.
SUBSCRIPTION_STABLE_AFTER = 60  # seconds
GRAPHQL_WS_URL = "wss://graphql-mobile.andersen-ev.com/graphql"
GRAPHQL_USER_MAP_URL = "https://graphql.andersen-ev.com/get-pending-user"

API_DEVICES_URL = "https://mobile.andersen-ev.com/api/getDevices"
# The app's only mobile REST host; despite the name it serves live data, and far more of it
# than mobile.andersen-ev.com does.
API_DEVICE_URL = "https://mobile-staging.andersen-ev.com/api/getDevice"

GRAPHQL_SET_SCHEDULES_MUTATION = """
mutation setSchedules($deviceId: ID!, $scheduleSlots: ScheduleSlotsInput!) {
  setSchedules(deviceId: $deviceId, scheduleSlots: $scheduleSlots) {
    id
    name
    return_value
  }
}
"""

GRAPHQL_DEVICE_STATUS_SUBSCRIPTION = """
subscription deviceStatusUpdated($id: ID!) {
  deviceStatusUpdated(id: $id) {
    id
    sysFwVersion
    evseState
    online
    sysRssi
    sysSSID
    lastEvent
    lastEventAge
    sysTime
    sysSch0
    sysSch1
    sysSch2
    sysSch3
    sysSch4
    sysSch5
    sysSch6
    sysSch7
    sysSch8
    sysSch9
    sysKaluzaSch0
    sysKaluzaSch1
    sysKaluzaSch2
    sysKaluzaSch3
    sysKaluzaSch4
    sysKaluzaSch5
    sysKaluzaSch6
    sysKaluzaSch7
    sysKaluzaSch8
    sysKaluzaSch9
    sysFaultCode
    sysSchEnabled
    sysUserLock
    sysScheduleLock
    sysSolarPower
    sysGridPower
    solarMaxGridChargePercent
    solarChargeAlways
    solarOverride
    sysForceStop
    cfgCTConfig
    sysSchDSORandom
    sysPlugged
    sysUserMaxChargeAmpSet
    evseChargeAmpCurrentLimit
    sysAmpA
    chargeStatusStart
    chargeStatusDuration
    chargeStatusChargeEnergyTotal
    chargeStatusSolarEnergyTotal
    chargeStatusGridEnergyTotal
    chargeStatusChargePower
    chargeStatusChargePowerMax
    chargeStatusSolarPower
    chargeStatusGridPower
    sysStatusColour
    chargeOutsideSchedules
    sysTemperature
    sysVoltageC
    sysGridEnergyDelta
    cfgChargeAmpMax
    sysSolarCT
    sysGridCT
    konnectSerial
    sysProductId
    sysProductName
    sysHwVersion
    scheduleSlotsArray {
      startHour
      startMinute
      endHour
      endMinute
      enabled
      dayMap {
        monday
        tuesday
        wednesday
        thursday
        friday
        saturday
        sunday
      }
    }
    cfgLora0 {
      cfg
      epow
      on
      rssi
      eui
    }
    cfgLora1 {
      cfg
      epow
      on
      rssi
      eui
    }
    cfgLora2 {
      cfg
      epow
      on
      rssi
      eui
    }
    cfgLora3 {
      cfg
      epow
      on
      rssi
      eui
    }
    chargeStatus {
      start
      chargeEnergyTotal
      solarEnergyTotal
      gridEnergyTotal
      chargePower
      chargePowerMax
      solarPower
      gridPower
      duration
    }
  }
}
"""

GRAPHQL_RUN_COMMAND_QUERY = """
mutation runAEVCommand($deviceId: ID!, $functionName: String!, $params: String) {
  runAEVCommand(deviceId: $deviceId, functionName: $functionName, params: $params) {
    return_value
    __typename
  }
}
"""

GRAPHQL_DEVICE_CHARGE_LOGS_QUERY = """
query getDeviceCalculatedChargeLogs(
    $id: ID!
    $limit: Int
    $offset: Int
    $minEnergy: Float
    $dateFrom: Date
) {
  getDevice(id: $id) {
    id
    deviceCalculatedChargeLogs(
      limit: $limit
      offset: $offset
      minEnergy: $minEnergy
      dateFrom: $dateFrom
    ) {
      chargeCostTotal
      chargeEnergyTotal
      deviceId
      duration
      gridCostTotal
      gridEnergyTotal
      particleFwVersion
      solarEnergyTotal
      solarCostTotal
      startDateTimeLocal
      surplusUsedCostTotal
      surplusUsedEnergyTotal
      uuid
      __typename
    }
    __typename
  }
}
"""

# Newest first. A dateFrom inside a session returns only the part of it after dateFrom.
GRAPHQL_DEVICE_CHARGE_HISTORY_QUERY = """
query getDeviceChargeHistory($id: ID!, $limit: Int, $offset: Int, $dateFrom: Date) {
  getDevice(id: $id) {
    id
    deviceCalculatedChargeLogs(limit: $limit, offset: $offset, minEnergy: 0, dateFrom: $dateFrom) {
      uuid
      startDateTime
      chargeEnergyTotal
      __typename
    }
    __typename
  }
}
"""
CHARGE_HISTORY_PAGE_SIZE = 1000

GRAPHQL_DEVICE_INFO_QUERY = """
query getDevice($id: ID!) {
  getDevice(id: $id) {
    id
    name
    last_ip_address
    deviceStatus {
      id
      evseState
      sysFwVersion
      sysSchEnabled
      sysUserLock
      sysScheduleLock
      sysRssi
      sysSSID
      sysLan
      sysTemperature
      sysFreeMemory
      sysRuntime
      sysHwVersion
      evseFwVersion
      evseHwVersion
      sysPhase
      sysVoltageA
      sysVoltageB
      sysVoltageC
      sysAmpA
      sysAmpB
      sysAmpC
      sysPowerA
      sysPowerB
      sysPowerC
      sysSolarPower
      sysGridPower
      sysChargePower
      cfgChargeAmpMin
      cfgChargeAmpMax
      scheduleSlotsArray {
        startHour
        startMinute
        endHour
        endMinute
        enabled
        dayMap {
          monday
          tuesday
          wednesday
          thursday
          friday
          saturday
          sunday
        }
      }
    }
    deviceInfo {
      id
      currency
      enableThreePhaseMultiplier
      friendlyName
      locationLongitude
      locationLatitude
      schedule0Name
      schedule1Name
      schedule2Name
      schedule3Name
      schedule4Name
      schedule5Name
      schedule6Name
      schedule7Name
      schedule8Name
      schedule9Name
      address
      addressPlace
      addressDistrict
      addressPostcode
      addressCountry
      solarOverrideStart
      notifyRcmErrorEnabled
      notifyWeeklyReportEnabled
      notifyDeviceOfflineEnabled
      purpose
      solarChargeAlways
      timeZoneRegion
      userLock
    }
  }
}
"""

GRAPHQL_DEVICE_STATUS_DETAILED_QUERY = """
query getDeviceStatus($id: ID!) {
  getDevice(id: $id) {
    name
    deviceStatus {
      id
      konnectSerial
      online
      lastEvent
      lastEventAge
      evseState
      evseResponseTime
      evseChargeAmpCurrentLimit
      sysSchEnabled
      sysUserLock
      sysScheduleLock
      sysRssi
      sysSSID
      sysLan
      sysTemperature
      sysFreeMemory
      sysRuntime
      sysFwVersion
      sysHwVersion
      evseFwVersion
      evseHwVersion
      sysBootup
      sysOs
      sysProductId
      sysProductName
      sysOtaUpdate
      sysRcmUserCleared
      sysButton
      sysFaultCode
      sysVoltageA
      sysVoltageB
      sysVoltageC
      sysAmpA
      sysAmpB
      sysAmpC
      sysPowerA
      sysPowerB
      sysPowerC
      sysPhase
      sysSolarCT
      sysGridCT
      sysAdaptiveFuse
      sysTime
      sysSch0
      sysSch1
      sysSch2
      sysSch3
      sysSch4
      cfgPENEarthConnected
      cfgDebugEnable
      cfgChargeAmpMax
      cfgChargeAmpMin
      cfgDSTActive
      sysChargingEnabled
      sysSchSet
      sysSolarPower
      sysGridPower
      sysChargePower
      sysSolarEnergyDelta
      sysGridEnergyDelta
      solarMaxGridChargePercent
      solarChargeAlways
      solarOverride
      chargeOutsideSchedules
      cfgAFEnable
      cfgAFAmpMax
      cfgCTConfig
      chargeStatus {
        start
        chargeEnergyTotal
        solarEnergyTotal
        gridEnergyTotal
        chargePower
        chargePowerMax
        solarPower
        gridPower
        duration
      }
      scheduleSlotsArray {
        startHour
        startMinute
        endHour
        endMinute
        enabled
        dayMap {
          monday
          tuesday
          wednesday
          thursday
          friday
          saturday
          sunday
        }
      }
    }
  }
}
"""

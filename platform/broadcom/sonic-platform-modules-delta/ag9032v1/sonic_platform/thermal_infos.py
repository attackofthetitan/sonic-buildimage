import math

from sonic_platform_base.sonic_thermal_control.thermal_info_base import ThermalPolicyInfoBase
from sonic_platform_base.sonic_thermal_control.thermal_json_object import thermal_json_object
from sonic_py_common import logger

sonic_logger = logger.Logger('thermal_infos')

# Per-sensor thermal level thresholds from original Delta fancontrol.
# Each sensor has LOWER[] and UPPER[] arrays indexed 0-5.
# Index 0 = level 6 (coolest, 30%), index 5 = level 1 (hottest, 100%).
SENSOR_THRESHOLDS = {
    'CPU below side thermal sensor': {  # AFCTEMP_1: 2-004d
        'lower': [0, 39, 36, 41, 46, 55],
        'upper': [39, 39, 44, 49, 54, 150],
    },
    'MAC up side thermal sensor': {  # AFCTEMP_2: 7-004c
        'lower': [0, 61, 65, 69, 73, 82],
        'upper': [63, 67, 71, 75, 79, 150],
    },
    'MAC down side thermal sensor': {  # AFCTEMP_3: 7-004d
        'lower': [0, 51, 55, 59, 63, 71],
        'upper': [53, 57, 61, 65, 69, 150],
    },
    'Surroundings thermal sensor': {  # AFCTEMP_4: 7-004e
        'lower': [0, 46, 50, 54, 58, 65],
        'upper': [45, 52, 56, 60, 64, 150],
    },
    'Wind thermal sensor': {  # AFCTEMP_5: 30-004f
        'lower': [0, 46, 50, 54, 58, 65],
        'upper': [45, 52, 56, 60, 64, 150],
    },
}


@thermal_json_object('fan_info')
class FanInfo(ThermalPolicyInfoBase):
    INFO_NAME = 'fan_info'

    def __init__(self):
        self._all_fans = []
        self.fault = True

    def collect(self, chassis):
        self.fault = True
        try:
            drawers = chassis.get_all_fan_drawers()
            fans = [fan for drawer in drawers for fan in drawer.get_all_fans()]
            # Keep known fan objects available for emergency writes on enumeration errors.
            if len(fans) == 10 or not self._all_fans:
                self._all_fans = fans
            self.fault = (len(drawers) != 5 or len(fans) != 10 or
                          any(not d.get_presence() for d in drawers) or
                          any(not f.get_presence() or not f.get_status() for f in fans))
        except Exception as exc:
            sonic_logger.log_warning("Fan collection failed: {}".format(exc))

    def get_all_fans(self):
        return self._all_fans


@thermal_json_object('thermal_info')
class ThermalInfo(ThermalPolicyInfoBase):
    INFO_NAME = 'thermal_info'

    def __init__(self):
        self._sensor_levels = {}
        self._min_level = 1
        self._alarms = set()

    def _get_sensor_level(self, name, temp):
        thresholds = SENSOR_THRESHOLDS[name]
        upper = thresholds['upper']
        lower = thresholds['lower']
        idx = 6 - self._sensor_levels.get(name, 4)
        # Keep hysteresis where ranges overlap. In a gap select the hotter
        # range, including for fractional readings from the TMP75.
        while idx < 5 and temp > upper[idx]:
            idx += 1
        while idx > 0 and temp < lower[idx] and temp <= upper[idx - 1]:
            idx -= 1
        return 6 - idx

    def collect(self, chassis):
        self._min_level = 1
        levels = {}
        alarms = set()
        try:
            sensors = chassis.get_all_thermals()
        except Exception as exc:
            sonic_logger.log_warning("Thermal enumeration failed: {}".format(exc))
            return
        for sensor in sensors:
            try:
                name = sensor.get_name()
                if name not in SENSOR_THRESHOLDS:
                    continue
                temp = float(sensor.get_temperature())
                high = float(sensor.get_high_threshold())
                if not math.isfinite(temp) or not math.isfinite(high):
                    raise ValueError("non-finite temperature or threshold")
                levels[name] = self._get_sensor_level(name, temp)
                if temp >= high:
                    alarms.add(name)
                    if name not in self._alarms:
                        sonic_logger.log_warning("{} at {} C reached high limit {} C, full fans".format(
                            name, temp, high))
            except Exception as exc:
                sonic_logger.log_warning("Thermal read failed: {}".format(exc))

        missing = SENSOR_THRESHOLDS.keys() - levels.keys()
        if missing:
            sonic_logger.log_warning("Missing temperatures, full fans: {}".format(sorted(missing)))
        for name in self._alarms - alarms - missing:
            sonic_logger.log_info("{} below high limit".format(name))
        self._alarms = alarms | (self._alarms & missing)
        self._sensor_levels = levels
        if not missing and not alarms:
            self._min_level = min(levels.values())

    def get_min_thermal_level(self):
        return self._min_level

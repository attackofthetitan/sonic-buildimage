"""Run offline AG9032v1 policy and transceiver regressions with python3."""

import json
import runpy
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, call, mock_open, patch

ROOT = Path(__file__).resolve().parents[1]
DEVICE = ROOT / 'device/delta/x86_64-delta_ag9032v1-r0'
BOARD = ROOT / 'platform/broadcom/sonic-platform-modules-delta/ag9032v1'


def package(name, path):
    module = types.ModuleType(name)
    module.__path__ = [str(path)]
    return module


# Use SONiC's policy engine without loading hardware-dependent package initializers.
def load_modules():
    sys.modules.update({
        'sonic_platform_base': package('sonic_platform_base', ROOT / 'src/sonic-platform-common/sonic_platform_base'),
        'sonic_platform': package('sonic_platform', BOARD / 'sonic_platform'),
        'sonic_py_common': Mock(),
        'sonic_sfp.sfputilbase': Mock(SfpUtilBase=object),
    })
    from sonic_platform.thermal_manager import ThermalManager
    from sonic_platform.thermal_infos import ThermalInfo, SENSOR_THRESHOLDS, sonic_logger
    SfpUtil = runpy.run_path(str(DEVICE / 'plugins/sfputil.py'))['SfpUtil']
    return ThermalManager, ThermalInfo, SENSOR_THRESHOLDS, sonic_logger, SfpUtil


ThermalManager, ThermalInfo, SENSOR_THRESHOLDS, sonic_logger, SfpUtil = load_modules()


class ThermalTests(unittest.TestCase):
    def setUp(self):
        class Manager(ThermalManager):
            _policy_dict = {}
            _thermal_info_dict = {}

        Manager.load(DEVICE / 'thermal_policy.json')
        self.run_policy = Manager.run_policy
        self.chassis = Mock()
        self.drawers = [Mock() for _ in range(5)]
        self.fans = [Mock() for _ in range(10)]
        for i, drawer in enumerate(self.drawers):
            drawer.get_all_fans.return_value = self.fans[2*i:2*i+2]
        self.chassis.get_all_fan_drawers.return_value = self.drawers
        self.sensors = []
        for name in SENSOR_THRESHOLDS:
            sensor = Mock()
            sensor.get_name.return_value = name
            sensor.get_temperature.return_value = 25
            sensor.get_high_threshold.return_value = 65
            self.sensors.append(sensor)
        self.chassis.get_all_thermals.return_value = self.sensors

    def check_speed(self, expected):
        for fan in self.fans:
            fan.set_speed.reset_mock()
        self.run_policy(self.chassis)
        for fan in self.fans:
            fan.set_speed.assert_called_once_with(expected)

    def test_fan_conversion(self):
        module = ROOT / 'platform/pddf/platform-api-pddf-base/sonic_platform_pddf_base/pddf_fan_conversion.py'
        converter = runpy.run_path(str(module))['FanConversion']
        config = json.loads((DEVICE / 'pddf/pd-plugin.json').read_text())['FAN']
        for key, scale, maximum in [('duty_cycle_to_pwm', 255, 100), ('pwm_to_duty_cycle', 100, 255)]:
            convert = converter(config[key]).convert
            for value in range(maximum + 1):
                self.assertEqual(convert(value), value * scale / maximum)

    def test_fractional_boundaries(self):
        info = ThermalInfo()
        for name in SENSOR_THRESHOLDS:
            for previous in range(1, 7):
                for tick in range(0, 901):
                    info._sensor_levels[name] = previous
                    level = info._get_sensor_level(name, tick / 10)
                    self.assertIn(level, range(1, 7))
                    info._sensor_levels[name] = level
                    self.assertEqual(level, info._get_sensor_level(name, tick / 10))
        self.assertEqual(info._get_sensor_level('Wind thermal sensor', 45.5), 5)

    def test_missing_tray(self):
        self.drawers[1].get_presence.return_value = False
        self.check_speed(100)
        self.drawers[1].get_presence.return_value = True
        self.check_speed(30)

    def test_missing_sensor_and_recovery(self):
        self.check_speed(30)
        for value in (None, 'N/A', float('nan')):
            self.sensors[0].get_temperature.return_value = value
            self.check_speed(100)
        self.sensors[0].get_temperature.side_effect = OSError()
        self.check_speed(100)
        self.sensors[0].get_temperature.side_effect = None
        self.sensors[0].get_temperature.return_value = 25
        self.check_speed(30)

    def test_high_alarm(self):
        sonic_logger.reset_mock()
        self.sensors[-1].get_temperature.return_value = 65
        self.check_speed(100)
        sonic_logger.log_warning.assert_called_once()

    def test_failed_write(self):
        self.fans[0].set_speed.return_value = False
        self.run_policy(self.chassis)
        self.assertEqual(self.fans[-1].set_speed.call_args_list, [call(30), call(100)])


class PortTests(unittest.TestCase):
    def test_presence_and_timeout(self):
        sfp = SfpUtil.__new__(SfpUtil)
        sfp._global_port_pres_dict = {}
        with patch('builtins.open', mock_open(read_data='0\n')):
            sfp.init_global_port_presence()
            self.assertEqual(sfp.get_transceiver_change_event(1), (True, {}))
        with patch('builtins.open', mock_open(read_data='1\n')):
            self.assertEqual(sfp.get_transceiver_change_event(1),
                             (True, dict.fromkeys(range(1, 33), '1')))
            self.assertFalse(sfp.get_presence(0))
            self.assertFalse(sfp.get_presence(33))


if __name__ == '__main__':
    unittest.main()

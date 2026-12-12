from sonic_platform_base.sonic_thermal_control.thermal_action_base import ThermalPolicyActionBase
from sonic_platform_base.sonic_thermal_control.thermal_json_object import thermal_json_object
from sonic_py_common import logger

sonic_logger = logger.Logger('thermal_actions')


class SetFanSpeedAction(ThermalPolicyActionBase):
    JSON_FIELD_SPEED = 'speed'

    def __init__(self):
        self.speed = 50

    def load_from_json(self, json_obj):
        if self.JSON_FIELD_SPEED in json_obj:
            speed = float(json_obj[self.JSON_FIELD_SPEED])
            if speed < 0 or speed > 100:
                raise ValueError('SetFanSpeedAction invalid speed {}'.format(speed))
            self.speed = speed
        else:
            raise ValueError('SetFanSpeedAction missing speed field')

    @classmethod
    def set_all_fan_speed(cls, thermal_info_dict, speed):
        from .thermal_infos import FanInfo
        # PDDF exposes read-only telemetry for these self-managed PSU fans.
        fans = thermal_info_dict[FanInfo.INFO_NAME].get_all_fans()
        failed = False
        for fan in fans:
            try:
                if not fan.set_speed(int(speed)):
                    failed = True
            except Exception as exc:
                failed = True
                sonic_logger.log_warning("Fan write failed: {}".format(exc))
        if failed:
            sonic_logger.log_warning("Fan speed update incomplete")
            if speed < 100:
                cls.set_all_fan_speed(thermal_info_dict, 100)


@thermal_json_object('fan.all.set_speed')
class SetAllFanSpeedAction(SetFanSpeedAction):
    def execute(self, thermal_info_dict):
        sonic_logger.log_info("Setting all fan speed to {}%".format(self.speed))
        SetAllFanSpeedAction.set_all_fan_speed(thermal_info_dict, self.speed)

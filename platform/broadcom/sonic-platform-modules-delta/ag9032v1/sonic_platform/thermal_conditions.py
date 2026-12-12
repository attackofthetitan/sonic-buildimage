from sonic_platform_base.sonic_thermal_control.thermal_condition_base import ThermalPolicyConditionBase
from sonic_platform_base.sonic_thermal_control.thermal_json_object import thermal_json_object


class ThermalLevelCondition(ThermalPolicyConditionBase):
    def get_level(self, thermal_info_dict):
        from .thermal_infos import FanInfo, ThermalInfo
        fans = thermal_info_dict.get(FanInfo.INFO_NAME)
        thermal = thermal_info_dict.get(ThermalInfo.INFO_NAME)
        # SONiC runs all matching policies. Select exactly one fan speed.
        if not fans or fans.fault or not thermal:
            return 1
        return thermal.get_min_thermal_level()



@thermal_json_object('thermal.level.at_or_below.2')
class ThermalLevelAtOrBelow2(ThermalLevelCondition):
    def is_match(self, thermal_info_dict):
        return self.get_level(thermal_info_dict) <= 2



@thermal_json_object('thermal.level.at.3')
class ThermalLevelAt3(ThermalLevelCondition):
    def is_match(self, thermal_info_dict):
        return self.get_level(thermal_info_dict) == 3



@thermal_json_object('thermal.level.at.4')
class ThermalLevelAt4(ThermalLevelCondition):
    def is_match(self, thermal_info_dict):
        return self.get_level(thermal_info_dict) == 4



@thermal_json_object('thermal.level.at.5')
class ThermalLevelAt5(ThermalLevelCondition):
    def is_match(self, thermal_info_dict):
        return self.get_level(thermal_info_dict) == 5



@thermal_json_object('thermal.level.at_or_above.6')
class ThermalLevelAtOrAbove6(ThermalLevelCondition):
    def is_match(self, thermal_info_dict):
        return self.get_level(thermal_info_dict) >= 6

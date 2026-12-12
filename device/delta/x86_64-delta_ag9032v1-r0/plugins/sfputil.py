# sfputil.py
#
# Platform-specific SFP transceiver interface for SONiC
#

try:
    import time
    from sonic_sfp.sfputilbase import SfpUtilBase
except ImportError as e:
    raise ImportError("%s - required module not found" % str(e))

SFP_STATUS_REMOVED = '0'
SFP_STATUS_INSERTED = '1'


class SfpUtil(SfpUtilBase):
    """Platform-specific SfpUtil class"""

    PORT_START = 1
    PORT_END = 32
    PORTS_IN_BLOCK = 32

    EEPROM_OFFSET = 50



    @property
    def port_start(self):
        return self.PORT_START

    @property
    def port_end(self):
        return self.PORT_END

    @property
    def qsfp_ports(self):
        return list(range(self.PORT_START, self.PORTS_IN_BLOCK + 1))

    @property
    def port_to_eeprom_mapping(self):
        return self._port_to_eeprom_mapping

    def init_global_port_presence(self):
        for port_num in range(self.port_start, (self.port_end + 1)):
            presence = self.get_presence(port_num)
            if presence:
                self._global_port_pres_dict[port_num] = SFP_STATUS_INSERTED
            else:
                self._global_port_pres_dict[port_num] = SFP_STATUS_REMOVED

    def __init__(self):
        self._port_to_eeprom_mapping = {}
        eeprom_path = "/sys/class/i2c-adapter/i2c-{0}/{0}-0050/eeprom"

        for x in range(self.port_start, self.port_end + 1):
            self._port_to_eeprom_mapping[x] = eeprom_path.format(x + self.EEPROM_OFFSET - 1)
        self._global_port_pres_dict = {}
        self.init_global_port_presence()
        SfpUtilBase.__init__(self)

    def _path(self, port, attr):
        return "/sys/bus/i2c/devices/{}-0053/xcvr_{}".format(port + self.EEPROM_OFFSET - 1, attr)

    def _read_pin(self, port, attr):
        if self.port_start <= port <= self.port_end:
            try:
                with open(self._path(port, attr)) as pin:
                    return pin.read().strip() == "1"
            except OSError:
                pass
        return False

    def _write_pin(self, port, attr, value):
        if self.port_start <= port <= self.port_end:
            try:
                with open(self._path(port, attr), "w") as pin:
                    pin.write("1" if value else "0")
                return True
            except OSError:
                pass
        return False

    def get_presence(self, port_num):
        return self._read_pin(port_num, "present")

    def get_low_power_mode(self, port_num):
        return self._read_pin(port_num, "lpmode")

    def set_low_power_mode(self, port_num, lpmode):
        return self._write_pin(port_num, "lpmode", lpmode)

    def reset(self, port_num):
        if not self._write_pin(port_num, "reset", True):
            return False
        try:
            time.sleep(1)
        finally:
            released = self._write_pin(port_num, "reset", False)
        return released

    def get_transceiver_change_event(self, timeout=0):
        if timeout < 0:
            return False, {}
        deadline = time.monotonic() + timeout / 1000.0
        while True:
            changes = {}
            for port in range(self.port_start, self.port_end + 1):
                state = SFP_STATUS_INSERTED if self.get_presence(port) else SFP_STATUS_REMOVED
                if self._global_port_pres_dict[port] != state:
                    changes[port] = state
                    self._global_port_pres_dict[port] = state
            remaining = deadline - time.monotonic()
            if changes or (timeout and remaining <= 0):
                return True, changes
            time.sleep(min(0.5, remaining) if timeout else 0.5)

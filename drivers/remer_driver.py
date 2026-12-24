from dataclasses import field

from models import device_load
from models.device_load import DeviceLoad
from transports.telnet_transport import TelnetTransport
from models.device_version import DeviceVersion
from models.device_status import DeviceStatus
from drivers.exceptions import DriverError, DriverParseError



class RemerDriver:

    def __init__(self, transport: TelnetTransport):
        self.transport = transport


    def get_version(self) -> DeviceVersion:

        response = self.transport.send_command("version")

        data = self._parse_key_value(response)

        self._validate_required_fields(data, ["hardware revision", "software version"])

        return DeviceVersion(
            hardware=data["hardware revision"],
            software=data["software version"],
        )



    def get_status(self) -> DeviceStatus:

        response = self.transport.send_command("status")

        data = self._parse_key_value(response)

        self._validate_required_fields(
            data,
            ["device status"])



        return DeviceStatus(
            status=data["device status"],
        )



    def get_loads(self) -> list[DeviceLoad]:


        response = self.transport.send_command("load")

        loads: list[DeviceLoad] = []


        for line in response.splitlines():
            line = line.strip()

            if not line.startswith("load"):
                continue

            device_load = self._parse_load_line(line)
            loads.append(device_load)


        if not loads:
            raise DriverParseError("No load data received")


        return loads


    def get_load(self, number: int) -> DeviceLoad:

        response = self.transport.send_command("load {}".format(number))

        for line in response.splitlines():
            line = line.strip()

            if not line.startswith("load "):
                continue

            device_load = self._parse_load_line(line)

            if device_load.number != number:
                raise DriverParseError(
                    f"Expected load {number}, received {device_load.number}"
                )


            return device_load

        raise DriverParseError(f"No load data received for load {number}")




    def set_load_state(self, number: int, state: bool) -> DeviceLoad:

        if not isinstance(state, bool):
            raise DriverError("State must be a boolean")

        self._validate_load_number(number)

        if state:
            action = "on"
        else:
            action = "off"

        command = "load {} {}".format(number, action)

        self.transport.send_command(command)

        device_load = self.get_load(number)


        if state != device_load.state:
            raise DriverError(
                f"Load {number}: expected state {state}, "
                f"received {device_load.state}"
            )

        return device_load


    def reboot_load(self, number: int) -> DeviceLoad:

        self._validate_load_number(number)


        command = "load {} reboot".format(number)

        response = self.transport.send_command(command)

        for line in response.splitlines():
            line = line.strip()

            if not line.startswith("load "):
                continue

            device_load = self._parse_load_line(line)

            if device_load.number != number:
                raise DriverParseError(
                    f"Expected load {number}, received {device_load.number}"
                )

            if device_load.rebooting is False:
                raise DriverError(f"Reboot not confirmed for load {number}")


            return device_load

        raise DriverParseError(f"No load data received for load {number}")












    @staticmethod
    def _parse_key_value(response: str) -> dict[str, str]:

        data: dict[str, str] = {}

        for line in response.splitlines():
            key, separator, value = line.partition(":")
            if separator:
                data[key.strip().lower()] = value.strip()



        return data

    @staticmethod
    def _parse_load_line(line: str) -> DeviceLoad:


        parts = line.split(",")

        data: dict[str, str] = {}

        for part in parts[1:]:
            key, separator, value = part.partition(":")
            if separator:
                data[key.strip().lower()] = value.strip()

        RemerDriver._validate_required_fields(
            data,
            ["name", "state", "reboottime", "rebooting"],
        )

        if data["state"] not in ("on", "off"):
            raise DriverParseError(f"Invalid state: {data['state']}")

        if data["rebooting"] not in ("yes", "no"):
            raise DriverParseError(f"Invalid rebooting: {data['rebooting']}")

        try:
            reboot_time = int(data["reboottime"])
        except ValueError as e:
            raise DriverParseError(f"Invalid reboot time: {data['reboottime']}") from e

        try:
            number = int(parts[0].split()[1])
        except (ValueError, IndexError) as e:
            raise DriverParseError(f"Invalid number: {parts[0]}") from e




        device_load = DeviceLoad(
            number=number,
            name=data["name"],
            state=data["state"] == "on",
            reboot_time=reboot_time,
            rebooting=data["rebooting"] == "yes",
        )

        return device_load


    @staticmethod
    def _validate_required_fields(data: dict[str, str], required_fields: list[str],) -> None:

        for field in required_fields:
            if not data.get(field):
                raise DriverParseError(f"Missing or empty required field: {field}")




    @staticmethod
    def _validate_load_number(number: int) -> None:


        if type(number) is not int:
            raise DriverError("Number must be an integer")
        if number <= 0:
            raise DriverError("Number must be positive")

    def _parse_load_response(self, response: str, number: int) -> DeviceLoad:

        for line in response.splitlines():
            line = line.strip()

            if not line.startswith("load "):
                continue

            device_load = self._parse_load_line(line)


            if device_load.number != number:
                raise DriverParseError(f"Expected load {number}, received {device_load.number}")

            return device_load


        raise DriverParseError(f"No load data received for load {number}")





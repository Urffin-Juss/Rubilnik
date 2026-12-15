from transports.telnet_transport import TelnetTransport
from models.device_version import DeviceVersion
from models.device_status import DeviceStatus


class RemerDriver:

    def __init__(self, transport: TelnetTransport):
        self.transport = transport


    def get_version(self) -> DeviceVersion:

        response = self.transport.send_command("version")

        data = self._parse_key_value(response)

        return DeviceVersion(
            hardware=data.get("hardware revision", ""),
            software=data.get("software version", ""),
        )



    def get_status(self) -> DeviceStatus:

        response = self.transport.send_command("status")

        data = self._parse_key_value(response)



        return DeviceStatus(
            status=data.get("device status", ""),
        )


    @staticmethod
    def _parse_key_value(response: str) -> dict[str, str]:

        data: dict[str, str] = {}

        for line in response.splitlines():
            key, separator, value = line.partition(":")
            if separator:
                data[key.strip().lower()] = value.strip()



        return data

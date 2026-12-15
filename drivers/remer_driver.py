from transports.telnet_transport import TelnetTransport


class RemerDriver:

    def __init__(self, transport: TelnetTransport):
        self.transport = transport


    def get_version(self):
            return self.transport.send_command("version")


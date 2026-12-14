from dotenv import load_dotenv
import os
from transports.telnet_transport import TelnetTransport

load_dotenv()


password = os.getenv("PDU_PASSWORD")

if not password:
    raise RuntimeError('PDU_PASSWORD environment variable not set')



"""
with TelnetTransport("10.1.91.52", 23, "admin", password) as client:

    version = client.send_command("version")
    print(version)

    status = client.send_command("status")
    print(status)

    load = client.send_command("load")
    print(load)

"""

client = TelnetTransport("10.1.91.52", 23, "admin", password)
client.send_command("version")








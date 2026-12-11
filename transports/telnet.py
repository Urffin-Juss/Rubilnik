from netmiko import ConnectHandler
from dotenv import load_dotenv
import os
import socket

load_dotenv()


password = os.getenv("PDU_PASSWORD")

device1 = {
    "device_type": "pdu_telnet",
    "ip": "10.1.91.52",
    "username": "admin",
    "password": password,
    "port": 23,
}

with ConnectHandler(**device1) as net_connect:
    output = net_connect.send_command('version')
    print(output)

"""for commit"""
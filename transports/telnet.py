from asyncio import timeouts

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


"""
with ConnectHandler(**device1) as net_connect:
    output = net_connect.send_command('version')
    print(output)

for commit"""


def test_connection():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.settimeout(5)
        client.connect((device1["ip"], device1["port"]))

        client.sendall(b"\r\n")

        recv_data = client.recv(4096)
        print(recv_data.decode("ascii"))

        login = device1["username"] + "\r\n"
        client.sendall(login.encode("ascii"))

        recv_data = client.recv(4096)
        print(recv_data.decode("ascii"))

        password = device1["password"] + "\r\n"
        client.sendall(password.encode("ascii"))

        recv_data = client.recv(4096)

        if b"Authorization success" in recv_data:
            client.sendall(b"version\r\n")
            recv_data = client.recv(4096)
        else:
            raise RuntimeError("Authorization failed")

        recv_data = client.recv(4096)


    return recv_data

data = test_connection()

print(data)
print(repr(data))
print(data.hex(" "))
print(data.decode("ascii"))
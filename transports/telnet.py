import concurrent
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

def connection():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.settimeout(5)

    try:
        client.connect((device1["ip"], device1["port"]))
    except OSError:
        client.close()
        raise

    return client


def authentication(client):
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

    if b"Authorization success" not in recv_data:
        raise RuntimeError("Authorization failed")



def read_until(client, marker):
    buffer = b""

    while marker not in buffer:
        chunk = client.recv(4096)

        if not chunk:
            raise ConnectionError("Connection closed by device")

        buffer += chunk

    return buffer

def send_command(client, command):
    client.sendall((command + "\r\n").encode("ascii"))

    recv_data = read_until(client, b"> ")

    return recv_data.decode("ascii")





with connection() as client:
    authentication(client)

    version = send_command(client, "version")
    status = send_command(client, "status")
    loads = send_command(client, "load")



print(version)
print(status)
print(loads)



from dotenv import load_dotenv
import os
import socket

load_dotenv()


password = os.getenv("PDU_PASSWORD")



def connection(ip, port, timeout=5):
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.settimeout(timeout)

    try:
        client.connect((ip,port))
    except OSError:
        client.close()
        raise

    return client


def read_until(client, marker):
    buffer = b""

    while marker not in buffer:
        chunk = client.recv(4096)

        if not chunk:
            raise ConnectionError("Connection closed by device")

        buffer += chunk

    return buffer

def authentication(client, username, password):

    client.sendall(b"\r\n")

    recv_data = read_until(client, b"> ")
    print(recv_data.decode("ascii"))

    login = username + "\r\n"
    client.sendall(login.encode("ascii"))

    recv_data = read_until(client, b"> ")
    print(recv_data.decode("ascii"))

    password = password + "\r\n"
    client.sendall(password.encode("ascii"))

    recv_data = read_until(client, b"> ")

    if b"Authorization success" not in recv_data:
        raise RuntimeError("Authorization failed")





def send_command(client, command):
    client.sendall((command + "\r\n").encode("ascii"))

    recv_data = read_until(client, b"> ")

    return recv_data.decode("ascii")





with connection("10.1.91.52", 23) as client:
    authentication(client, "admin", password)

    version = send_command(client, "version")
    status = send_command(client, "status")
    loads = send_command(client, "load")



print(version)
print(status)
print(loads)


"""for commit"""
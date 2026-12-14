import socket
import time
from transports.exceptions import (
    TransportConnectionError,
    TransportAuthenticationError,
    TransportTimeoutError,
    TransportBufferError,
)


class TelnetTransport:

    def __init__(self, ip, port, username, password, timeout=5, max_buffer_size=65536):
        self.ip = ip
        self.port = port
        self.username = username
        self.password = password
        self.timeout = timeout
        self.max_buffer_size = max_buffer_size
        self.client = None



    def connect(self):

        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.settimeout(self.timeout)


        try:
            client.connect((self.ip, self.port))

        except TimeoutError as e:
            client.close()
            raise TransportTimeoutError("Connection timed out") from e
        except OSError as e:
            client.close()
            raise TransportConnectionError("Connection failed") from e

        self.client = client

    def _ensure_connected(self):
        if self.client is None:
            raise TransportConnectionError("Not connected to device")


    def read_until(self, marker):

        self._ensure_connected()

        buffer = b""

        start = time.monotonic()

        original_timeout = self.client.gettimeout()

        try:

            while marker not in buffer:

                remaining = self.timeout - (time.monotonic() - start)

                if remaining <= 0:
                    raise TransportTimeoutError("Timeout reached")

                self.client.settimeout(remaining)
                chunk = self.client.recv(4096)

                if not chunk:
                    raise TransportConnectionError("Connection closed by device")

                buffer += chunk

                if len(buffer) > self.max_buffer_size:
                    raise TransportBufferError("Maximum buffer size exceeded")

            return buffer

        except TimeoutError as e:
            raise TransportTimeoutError("Read timed out") from e
        except OSError as e:
            raise TransportConnectionError("Failed to receive data") from e


        finally:
            self.client.settimeout(original_timeout)


    def authentication(self):

        self._ensure_connected()

        self.client.sendall(b"\r\n")



        recv_data = self.read_until(b"> ")
        print(recv_data.decode("ascii"))

        if b"Login:" not in recv_data:
            raise TransportAuthenticationError("Login prompt not received")

        self.client.sendall(self.username.encode("ascii") + b"\r\n")
        recv_data = self.read_until(b"> ")
        print(recv_data.decode("ascii"))

        if b"Password:" not in recv_data:
            raise TransportAuthenticationError("Password prompt not received")


        self.client.sendall(self.password.encode("ascii") + b"\r\n")
        recv_data = self.read_until(b"> ")


        if b"Authorization success" not in recv_data:
            raise TransportAuthenticationError("Authorization failed")


    def send_command(self, command):

        self._ensure_connected()
        self.client.sendall(command.encode("ascii") + b"\r\n")

        recv_data = self.read_until(b"> ")

        return recv_data.decode("ascii")


    def disconnect(self):
        if self.client is not None:
            self.client.close()
            self.client = None




    def _send(self, data):

        self._ensure_connected()

        try:
            self.client.sendall(data)



        except TimeoutError e:
            raise TransportTimeoutError("Failed to send data") from e
        except OSError as e:
            raise TransportConnectionError("Failed to send data") from e



    def __enter__(self):
        self.connect()


        try:
            self.authentication()
        except Exception:
            self.disconnect()
            raise


        return self






    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()


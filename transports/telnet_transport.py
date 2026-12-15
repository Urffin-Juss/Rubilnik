import socket
import sys
import time
from transports.exceptions import (
    TransportConnectionError,
    TransportAuthenticationError,
    TransportTimeoutError,
    TransportBufferError,
)
import logging


logger = logging.getLogger(__name__)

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
        logger.info("Connecting to %s:%s", self.ip, self.port)


        try:
            client.connect((self.ip, self.port))
            logger.info("Connected to %s:%s", self.ip, self.port)

        except TimeoutError as e:
            client.close()
            logger.error("Timeout connecting to %s:%s", self.ip, self.port)
            raise TransportTimeoutError("Connection timed out") from e
        except OSError as e:
            client.close()
            logger.error("Connection to %s:%s failed", self.ip, self.port)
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
                    logger.error("Timeout reading from %s:%s", self.ip, self.port)
                    raise TransportTimeoutError("Timeout reached")

                self.client.settimeout(remaining)
                chunk = self.client.recv(4096)

                if b"\xff" in chunk:
                    print("Telnet IAC detected")

                if not chunk:
                    logger.error("Connection closed by %s:%s", self.ip, self.port)
                    raise TransportConnectionError("Connection closed by device")

                buffer += chunk

                if len(buffer) > self.max_buffer_size:
                    logger.error("Max buffer size reached")
                    raise TransportBufferError("Maximum buffer size exceeded", self.ip, self.port)

            return buffer

        except TimeoutError as e:
            logger.error("Timeout reading from %s:%s", self.ip, self.port)
            raise TransportTimeoutError("Read timed out") from e
        except OSError as e:
            logger.error("Failed to read from %s:%s", self.ip, self.port)
            raise TransportConnectionError("Failed to receive data") from e


        finally:
            self.client.settimeout(original_timeout)


    def authentication(self):

        self._ensure_connected()
        logger.debug("Authenticating with %s:%s", self.ip, self.port)

        self._send(b"\r\n")



        recv_data = self.read_until(b"> ")


        if b"Login:" not in recv_data:
            logger.error("Login to %s:%s failed", self.ip, self.port)
            raise TransportAuthenticationError("Login prompt not received")

        self._send(self.username.encode("ascii") + b"\r\n")
        recv_data = self.read_until(b"> ")


        if b"Password:" not in recv_data:
            logger.error("Password to %s:%s failed", self.ip, self.port)
            raise TransportAuthenticationError("Password prompt not received")


        self._send(self.password.encode("ascii") + b"\r\n")
        recv_data = self.read_until(b"> ")


        if b"Authorization success" not in recv_data:
            logger.info("Authorization to %s:%s failed")
            raise TransportAuthenticationError("Authorization failed")

        logger.info("Authenticated to %s:%s", self.ip, self.port)


    def send_command(self, command):

        self._ensure_connected()
        logger.debug("Start send command to %s:%s", self.ip, self.port)
        self._send(command.encode("ascii") + b"\r\n")


        recv_data = self.read_until(b"> ")
        logger.debug("Response received from %s:%s", self.ip, self.port)

        return recv_data.decode("ascii")


    def disconnect(self):
        if self.client is not None:
            self.client.close()
            logger.info("Disconnecting from %s:%s successful", self.ip, self.port)
            self.client = None




    def _send(self, data):

        self._ensure_connected()

        try:
            self.client.sendall(data)



        except TimeoutError as e:
            logger.error("Timeout sending data to %s:%s", self.ip, self.port)
            raise TransportTimeoutError("Failed to send data") from e
        except OSError as e:
            logger.error("Failed to send", self.ip, self.port)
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



"""for commit"""
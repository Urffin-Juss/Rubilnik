
import logging
from unittest.mock import Mock, call, patch

import pytest

from transports.telnet_transport import TelnetTransport
from transports.exceptions import (
    TransportConnectionError,
    TransportAuthenticationError,
    TransportTimeoutError,
    TransportBufferError,
)


@pytest.fixture
def transport():
    return TelnetTransport(
        ip="127.0.0.1",
        port=23,
        username="test_user",
        password="test_password",
        timeout=5,
        max_buffer_size=64,
    )


@pytest.fixture
def connected_transport(transport):
    transport.client = Mock()
    transport.client.gettimeout.return_value = 5
    return transport


# Connection tests

def test_connect_success(transport):
    with patch("transports.telnet_transport.socket.socket") as factory:
        client = factory.return_value

        transport.connect()

        client.connect.assert_called_once_with(("127.0.0.1", 23))
        client.settimeout.assert_called_once_with(5)
        assert transport.client is client


@pytest.mark.parametrize(
    "error, expected",
    [
        (TimeoutError, TransportTimeoutError),
        (OSError, TransportConnectionError),
    ],
)
def test_connect_failure(transport, error, expected):
    with patch("transports.telnet_transport.socket.socket") as factory:
        client = factory.return_value
        client.connect.side_effect = error("Connection failed")

        with pytest.raises(expected):
            transport.connect()

        client.close.assert_called_once()
        assert transport.client is None


def test_command_without_connection(transport):
    with pytest.raises(TransportConnectionError):
        transport.send_command("version")


# Reading tests

def test_read_complete_response(connected_transport):
    transport = connected_transport
    transport.client.recv.return_value = b"Response\r\n> "

    assert transport.read_until(b"> ") == b"Response\r\n> "
    assert transport.client.settimeout.call_args == call(5)


def test_read_fragmented_response(connected_transport):
    transport = connected_transport
    transport.client.recv.side_effect = [
        b"Res",
        b"ponse\r\n>",
        b" ",
    ]

    assert transport.read_until(b"> ") == b"Response\r\n> "
    assert transport.client.recv.call_count == 3


def test_read_connection_closed(connected_transport):
    transport = connected_transport
    transport.client.recv.return_value = b""

    with pytest.raises(TransportConnectionError):
        transport.read_until(b"> ")

    assert transport.client.settimeout.call_args == call(5)


def test_read_socket_timeout(connected_transport):
    transport = connected_transport
    transport.client.recv.side_effect = TimeoutError()

    with pytest.raises(TransportTimeoutError):
        transport.read_until(b"> ")

    assert transport.client.settimeout.call_args == call(5)


def test_read_socket_error(connected_transport):
    transport = connected_transport
    transport.client.recv.side_effect = OSError()

    with pytest.raises(TransportConnectionError):
        transport.read_until(b"> ")


def test_read_total_timeout(connected_transport):
    transport = connected_transport

    with patch(
        "transports.telnet_transport.time.monotonic",
        side_effect=[100, 101, 106],
    ):
        transport.client.recv.return_value = b"Partial"

        with pytest.raises(TransportTimeoutError):
            transport.read_until(b"> ")

    transport.client.recv.assert_called_once()
    assert transport.client.settimeout.call_args == call(5)


def test_read_buffer_overflow(connected_transport):
    transport = connected_transport
    transport.client.recv.return_value = b"x" * 65

    with pytest.raises(TransportBufferError):
        transport.read_until(b"> ")

    assert transport.client.settimeout.call_args == call(5)


# Authentication tests

def test_authentication_success(connected_transport):
    transport = connected_transport

    transport.client.recv.side_effect = [
        b"Login:\r\n> ",
        b"Password:\r\n> ",
        b"Authorization success\r\n> ",
    ]

    transport.authentication()

    assert transport.client.sendall.call_args_list == [
        call(b"\r\n"),
        call(b"test_user\r\n"),
        call(b"test_password\r\n"),
    ]


@pytest.mark.parametrize(
    "responses",
    [
        [b"Unexpected response\r\n> "],
        [b"Login:\r\n> ", b"Unexpected response\r\n> "],
        [
            b"Login:\r\n> ",
            b"Password:\r\n> ",
            b"Authorization failed\r\n> ",
        ],
    ],
)
def test_authentication_failure(connected_transport, responses):
    transport = connected_transport
    transport.client.recv.side_effect = responses

    with pytest.raises(TransportAuthenticationError):
        transport.authentication()


# Sending tests

def test_send_command(connected_transport):
    transport = connected_transport
    transport.client.recv.return_value = b"Version 2.17\r\n> "

    result = transport.send_command("version")

    transport.client.sendall.assert_called_once_with(b"version\r\n")
    assert result == "Version 2.17\r\n> "


@pytest.mark.parametrize(
    "error, expected",
    [
        (TimeoutError, TransportTimeoutError),
        (OSError, TransportConnectionError),
    ],
)
def test_send_failure(connected_transport, error, expected):
    transport = connected_transport
    transport.client.sendall.side_effect = error()

    with pytest.raises(expected):
        transport._send(b"version\r\n")


# Disconnect and context manager tests

def test_disconnect(connected_transport):
    transport = connected_transport
    client = transport.client

    transport.disconnect()

    client.close.assert_called_once()
    assert transport.client is None


def test_disconnect_without_connection(transport):
    transport.disconnect()
    assert transport.client is None


def test_context_manager(transport):
    with patch("transports.telnet_transport.socket.socket") as factory:
        client = factory.return_value
        client.gettimeout.return_value = 5
        client.recv.side_effect = [
            b"Login:\r\n> ",
            b"Password:\r\n> ",
            b"Authorization success\r\n> ",
        ]

        with transport as session:
            assert session is transport

        client.close.assert_called_once()
        assert transport.client is None


def test_context_manager_authentication_failure(transport):
    with patch("transports.telnet_transport.socket.socket") as factory:
        client = factory.return_value
        client.gettimeout.return_value = 5
        client.recv.return_value = b"Invalid response\r\n> "

        with pytest.raises(TransportAuthenticationError):
            with transport:
                pass

        client.close.assert_called_once()
        assert transport.client is None


def test_context_manager_command_failure(transport):
    with patch("transports.telnet_transport.socket.socket") as factory:
        client = factory.return_value
        client.gettimeout.return_value = 5
        client.recv.side_effect = [
            b"Login:\r\n> ",
            b"Password:\r\n> ",
            b"Authorization success\r\n> ",
        ]

        with pytest.raises(RuntimeError):
            with transport:
                raise RuntimeError("Application error")

        client.close.assert_called_once()
        assert transport.client is None


# Logging security test

def test_credentials_not_logged(connected_transport, caplog):
    transport = connected_transport

    transport.client.recv.side_effect = [
        b"Login:\r\n> ",
        b"Password:\r\n> ",
        b"Authorization success\r\n> ",
    ]

    with caplog.at_level(logging.DEBUG):
        transport.authentication()

    assert transport.username not in caplog.text
    assert transport.password not in caplog.text

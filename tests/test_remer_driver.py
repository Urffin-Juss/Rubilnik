from unittest.mock import Mock

import pytest
from unittest.mock import call
from drivers.remer_driver import RemerDriver
from drivers.exceptions import DriverError, DriverParseError
from models.device_version import DeviceVersion
from models.device_status import DeviceStatus
from models.device_load import DeviceLoad
from transports.exceptions import TransportTimeoutError
from transports.telnet_transport import TelnetTransport







@pytest.fixture
def transport():
    return Mock(spec=TelnetTransport)


@pytest.fixture
def driver(transport):
    return RemerDriver(transport)


# ==================== VERSION ====================


def test_get_version(driver, transport):
    transport.send_command.return_value = (
        "\r\nhardware revision: 3.0\r\n"
        "software version: 2.17\r\n> "
    )

    result = driver.get_version()

    assert isinstance(result, DeviceVersion)
    assert result.hardware == "3.0"
    assert result.software == "2.17"

    transport.send_command.assert_called_once_with("version")


@pytest.mark.parametrize(
    "response",
    [
        "software version: 2.17\r\n> ",
        "hardware revision: 3.0\r\n> ",
        "hardware revision: \r\nsoftware version: 2.17\r\n> ",
        "hardware revision: 3.0\r\nsoftware version: \r\n> ",
        "",
    ],
)
def test_get_version_invalid_response(driver, transport, response):
    transport.send_command.return_value = response

    with pytest.raises(DriverParseError):
        driver.get_version()


# ==================== STATUS ====================


def test_get_status(driver, transport):
    transport.send_command.return_value = (
        "\r\ndevice status:normal\r\n> "
    )

    result = driver.get_status()

    assert isinstance(result, DeviceStatus)
    assert result.status == "normal"

    transport.send_command.assert_called_once_with("status")


@pytest.mark.parametrize(
    "response",
    [
        "",
        "device status: \r\n> ",
        "unexpected field: normal\r\n> ",
    ],
)
def test_get_status_invalid_response(driver, transport, response):
    transport.send_command.return_value = response

    with pytest.raises(DriverParseError):
        driver.get_status()


# ==================== LOADS ====================


def test_get_loads(driver, transport):
    transport.send_command.return_value = (
        "\r\n"
        "load 1, name: Socket1, state: on, "
        "rebootTime: 2000, rebooting: no\r\n"
        "load 2, name: Socket2, state: off, "
        "rebootTime: 3000, rebooting: yes\r\n"
        "> "
    )

    result = driver.get_loads()

    assert isinstance(result, list)
    assert len(result) == 2

    assert result[0] == DeviceLoad(
        number=1,
        name="Socket1",
        state=True,
        reboot_time=2000,
        rebooting=False,
    )

    assert result[1] == DeviceLoad(
        number=2,
        name="Socket2",
        state=False,
        reboot_time=3000,
        rebooting=True,
    )

    transport.send_command.assert_called_once_with("load")


def test_get_eight_loads(driver, transport):
    transport.send_command.return_value = "\r\n".join(
        f"load {number}, name: Socket{number}, "
        "state: on, rebootTime: 2000, rebooting: no"
        for number in range(1, 9)
    ) + "\r\n> "

    result = driver.get_loads()

    assert len(result) == 8
    assert [load.number for load in result] == list(range(1, 9))


# ==================== BOOLEAN VALUES ====================


@pytest.mark.parametrize(
    "state, rebooting, expected_state, expected_rebooting",
    [
        ("on", "yes", True, True),
        ("on", "no", True, False),
        ("off", "yes", False, True),
        ("off", "no", False, False),
    ],
)
def test_load_boolean_conversion(
    driver,
    state,
    rebooting,
    expected_state,
    expected_rebooting,
):
    line = (
        f"load 1, name: Socket1, state: {state}, "
        f"rebootTime: 2000, rebooting: {rebooting}"
    )

    result = driver._parse_load_line(line)

    assert result.state is expected_state
    assert result.rebooting is expected_rebooting


@pytest.mark.parametrize(
    "state",
    ["unknown", "invalid", "yes", "1", ""],
)
def test_load_invalid_state(driver, state):
    line = (
        f"load 1, name: Socket1, state: {state}, "
        "rebootTime: 2000, rebooting: no"
    )

    with pytest.raises(DriverParseError):
        driver._parse_load_line(line)


@pytest.mark.parametrize(
    "rebooting",
    ["unknown", "invalid", "on", "0", ""],
)
def test_load_invalid_rebooting(driver, rebooting):
    line = (
        "load 1, name: Socket1, state: on, "
        f"rebootTime: 2000, rebooting: {rebooting}"
    )

    with pytest.raises(DriverParseError):
        driver._parse_load_line(line)


# ==================== REQUIRED FIELDS ====================


@pytest.mark.parametrize(
    "missing_field",
    ["name", "state", "rebootTime", "rebooting"],
)
def test_load_missing_required_field(driver, missing_field):
    fields = {
        "name": "Socket1",
        "state": "on",
        "rebootTime": "2000",
        "rebooting": "no",
    }

    del fields[missing_field]

    line = "load 1, " + ", ".join(
        f"{key}: {value}"
        for key, value in fields.items()
    )

    with pytest.raises(DriverParseError):
        driver._parse_load_line(line)


def test_load_empty_name(driver):
    line = (
        "load 1, name: , state: on, "
        "rebootTime: 2000, rebooting: no"
    )

    with pytest.raises(DriverParseError):
        driver._parse_load_line(line)


# ==================== NUMERIC VALUES ====================


@pytest.mark.parametrize(
    "reboot_time",
    ["unknown", "abc", "20.5"],
)
def test_load_invalid_reboot_time(driver, reboot_time):
    line = (
        "load 1, name: Socket1, state: on, "
        f"rebootTime: {reboot_time}, rebooting: no"
    )

    with pytest.raises(DriverParseError) as exc_info:
        driver._parse_load_line(line)

    assert isinstance(exc_info.value.__cause__, ValueError)


@pytest.mark.parametrize(
    "header, expected_exception",
    [
        ("load abc", ValueError),
        ("load 1.5", ValueError),
        ("load", IndexError),
    ],
)
def test_load_invalid_number(driver, header, expected_exception):
    line = (
        f"{header}, name: Socket1, state: on, "
        "rebootTime: 2000, rebooting: no"
    )

    with pytest.raises(DriverParseError) as exc_info:
        driver._parse_load_line(line)

    assert isinstance(
        exc_info.value.__cause__,
        expected_exception,
    )


# ==================== RESPONSE NORMALIZATION ====================


def test_load_extra_whitespace(driver):
    line = (
        "load 1, name:  Socket1  , state:  on  , "
        "rebootTime:  2000  , rebooting:  no"
    )

    result = driver._parse_load_line(line)

    assert result.name == "Socket1"
    assert result.state is True
    assert result.reboot_time == 2000
    assert result.rebooting is False




# ==================== SINGLE LOAD ====================


def test_get_single_load(driver, transport):
    transport.send_command.return_value = (
        "\r\nload 3, name: Socket3, state: on, "
        "rebootTime: 2000, rebooting: no\r\n> "
    )

    result = driver.get_load(3)

    assert isinstance(result, DeviceLoad)
    assert result.number == 3
    assert result.name == "Socket3"
    assert result.state is True
    assert result.reboot_time == 2000
    assert result.rebooting is False

    transport.send_command.assert_called_once_with("load 3")


def test_get_single_load_wrong_number(driver, transport):
    transport.send_command.return_value = (
        "load 5, name: Socket5, state: on, "
        "rebootTime: 2000, rebooting: no\r\n> "
    )

    with pytest.raises(DriverParseError):
        driver.get_load(3)


@pytest.mark.parametrize(
    "response",
    [
        "",
        "\r\n> ",
        "Command invalid.\r\n> ",
    ],
)
def test_get_single_load_missing_data(driver, transport, response):
    transport.send_command.return_value = response

    with pytest.raises(DriverParseError):
        driver.get_load(3)


def test_get_single_load_invalid_state(driver, transport):
    transport.send_command.return_value = (
        "load 3, name: Socket3, state: unknown, "
        "rebootTime: 2000, rebooting: no\r\n> "
    )

    with pytest.raises(DriverParseError):
        driver.get_load(3)


@pytest.mark.parametrize(
    "response",
    [
        "",
        "\r\n> ",
        "Command invalid.\r\n> ",
    ],
)
def test_get_loads_empty_response(driver, transport, response):
    transport.send_command.return_value = response

    with pytest.raises(DriverParseError):
        driver.get_loads()



@pytest.mark.parametrize(
    "state, action",
    [
        (True, "on"),
        (False, "off"),
    ],
)
def test_set_load_state_success(driver, transport, state, action):
    transport.send_command.side_effect = [
        "\r\n> ",
        (
            f"load 3, name: Socket3, state: {action}, "
            "rebootTime: 2000, rebooting: no\r\n> "
        ),
    ]

    result = driver.set_load_state(3, state)

    assert result.number == 3
    assert result.name == "Socket3"
    assert result.state is state
    assert result.reboot_time == 2000
    assert result.rebooting is False

    assert transport.send_command.call_args_list == [
        call(f"load 3 {action}"),
        call("load 3"),
    ]

@pytest.mark.parametrize(
    "state",
    [1, 0, "on", "off", "True", "False", None],
)
def test_set_load_state_invalid_state(driver, transport, state):
    with pytest.raises(DriverError):
        driver.set_load_state(3, state)

    transport.send_command.assert_not_called()


@pytest.mark.parametrize(
    "number",
    [0, -1, -10, "3", 3.0, True, False, None],
)
def test_set_load_state_invalid_number(driver, transport, number):
    with pytest.raises(DriverError):
        driver.set_load_state(number, True)

    transport.send_command.assert_not_called()



@pytest.mark.parametrize(
    "state, action, actual_state",
    [
        (True, "on", "off"),
        (False, "off", "on"),
    ],
)
def test_set_load_state_mismatch(
    driver, transport, state, action, actual_state
):
    transport.send_command.side_effect = [
        "\r\n> ",
        (
            f"load 3, name: Socket3, state: {actual_state}, "
            "rebootTime: 2000, rebooting: no\r\n> "
        ),
    ]

    with pytest.raises(DriverError):
        driver.set_load_state(3, state)

    assert transport.send_command.call_args_list == [
        call(f"load 3 {action}"),
        call("load 3"),
    ]


def test_set_load_state_invalid_response(driver, transport):
    transport.send_command.side_effect = [
        "\r\n> ",
        "Command invalid.\r\n> ",
    ]

    with pytest.raises(DriverParseError):
        driver.set_load_state(3, True)

    assert transport.send_command.call_args_list == [
        call("load 3 on"),
        call("load 3"),
    ]


def test_set_load_state_command_timeout(driver, transport):
    transport.send_command.side_effect = TransportTimeoutError(
        "Command timed out"
    )

    with pytest.raises(TransportTimeoutError):
        driver.set_load_state(3, True)

    transport.send_command.assert_called_once_with("load 3 on")


def test_set_load_state_verification_timeout(driver, transport):
    transport.send_command.side_effect = [
        "\r\n> ",
        TransportTimeoutError("Verification timed out"),
    ]

    with pytest.raises(TransportTimeoutError):
        driver.set_load_state(3, True)

    assert transport.send_command.call_args_list == [
        call("load 3 on"),
        call("load 3"),
    ]


def test_set_load_state_verification_timeout(driver, transport):
    transport.send_command.side_effect = [
        "\r\n> ",
        TransportTimeoutError("Verification timed out"),
    ]

    with pytest.raises(TransportTimeoutError):
        driver.set_load_state(3, True)

    assert transport.send_command.call_args_list == [
        call("load 3 on"),
        call("load 3"),
    ]


def test_reboot_load_success(driver, transport):
    transport.send_command.return_value = (
        "\r\nload 1, name: Socket1, state: off, "
        "rebootTime: 2000, rebooting: yes\r\n\r\n> "
    )

    result = driver.reboot_load(1)

    assert result.number == 1
    assert result.name == "Socket1"
    assert result.state is False
    assert result.reboot_time == 2000
    assert result.rebooting is True

    transport.send_command.assert_called_once_with(
        "load 1 reboot"
    )


@pytest.mark.parametrize(
    "number",
    [0, -1, -10, "1", 1.0, True, False, None],
)
def test_reboot_load_invalid_number(
    driver, transport, number
):
    with pytest.raises(DriverError):
        driver.reboot_load(number)

    transport.send_command.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        "",
        "\r\n> ",
        "Command invalid.\r\n> ",
    ],
)
def test_reboot_load_empty_response(
    driver, transport, response
):
    transport.send_command.return_value = response

    with pytest.raises(DriverParseError):
        driver.reboot_load(1)


def test_reboot_load_wrong_number(driver, transport):
    transport.send_command.return_value = (
        "load 2, name: Socket2, state: off, "
        "rebootTime: 2000, rebooting: yes\r\n> "
    )

    with pytest.raises(DriverParseError):
        driver.reboot_load(1)


def test_reboot_load_not_confirmed(driver, transport):
    transport.send_command.return_value = (
        "load 1, name: Socket1, state: on, "
        "rebootTime: 2000, rebooting: no\r\n> "
    )

    with pytest.raises(
        DriverError, match="Reboot not confirmed"
    ):
        driver.reboot_load(1)


def test_reboot_load_invalid_response(driver, transport):
    transport.send_command.return_value = (
        "load 1, name: Socket1, state: off, "
        "rebootTime: 2000, rebooting: unknown\r\n> "
    )

    with pytest.raises(DriverParseError):
        driver.reboot_load(1)


def test_reboot_load_transport_timeout(driver, transport):
    transport.send_command.side_effect = (
        TransportTimeoutError("Read timed out")
    )

    with pytest.raises(TransportTimeoutError):
        driver.reboot_load(1)

    transport.send_command.assert_called_once_with(
        "load 1 reboot"
    )

#for commit
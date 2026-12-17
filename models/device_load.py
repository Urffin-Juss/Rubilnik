from dataclasses import dataclass


@dataclass
class DeviceLoad:
    number: int
    name: str
    state: bool
    reboot_time: int
    rebooting: bool
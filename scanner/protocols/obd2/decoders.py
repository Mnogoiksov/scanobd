from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from scanner.models import DiagnosticTroubleCode, LiveValue, SupportedPid


@dataclass(frozen=True, slots=True)
class PidDefinition:
    name: str
    unit: str | None
    decoder: Callable[[bytes], float | int | str]


PID_DEFINITIONS: dict[int, PidDefinition] = {
    0x03: PidDefinition(
        "Fuel system status",
        None,
        lambda data: {
            1: "Open loop",
            2: "Closed loop",
            4: "Open loop — engine load",
            8: "Open loop — system failure",
            16: "Closed loop — sensor fault",
        }.get(data[0], f"Status 0x{data[0]:02X}"),
    ),
    0x04: PidDefinition("Calculated engine load", "%", lambda data: data[0] * 100 / 255),
    0x05: PidDefinition("Engine coolant temperature", "°C", lambda data: data[0] - 40),
    0x06: PidDefinition("Short-term fuel trim", "%", lambda data: (data[0] / 128 - 1) * 100),
    0x07: PidDefinition("Long-term fuel trim", "%", lambda data: (data[0] / 128 - 1) * 100),
    0x0A: PidDefinition("Fuel pressure", "kPa", lambda data: data[0] * 3),
    0x0B: PidDefinition("Intake manifold pressure", "kPa", lambda data: data[0]),
    0x0C: PidDefinition("Engine speed", "rpm", lambda data: int.from_bytes(data[:2]) / 4),
    0x0D: PidDefinition("Vehicle speed", "km/h", lambda data: data[0]),
    0x0E: PidDefinition("Timing advance", "°", lambda data: data[0] / 2 - 64),
    0x0F: PidDefinition("Intake air temperature", "°C", lambda data: data[0] - 40),
    0x10: PidDefinition("Mass air flow", "g/s", lambda data: int.from_bytes(data[:2]) / 100),
    0x11: PidDefinition("Throttle position", "%", lambda data: data[0] * 100 / 255),
    0x1C: PidDefinition(
        "OBD standard",
        None,
        lambda data: {
            1: "OBD-II (CARB)",
            3: "OBD and OBD-II",
            6: "EOBD",
            13: "EOBD and OBD-II",
        }.get(data[0], f"Standard 0x{data[0]:02X}"),
    ),
    0x1F: PidDefinition("Run time since engine start", "s", lambda data: int.from_bytes(data[:2])),
}

OBD_DTC_RESPONSE_STATUS = {
    0x43: ("stored", "OBD-II Mode 03"),
    0x47: ("pending", "OBD-II Mode 07"),
    0x4A: ("permanent", "OBD-II Mode 0A"),
}

UDS_DTC_STATUS_FLAGS = {
    0x01: "test failed",
    0x02: "test failed this operation cycle",
    0x04: "pending",
    0x08: "confirmed",
    0x10: "test not completed since last clear",
    0x20: "test failed since last clear",
    0x40: "test not completed this operation cycle",
    0x80: "warning indicator requested",
}

DTC_DESCRIPTIONS = {
    "P0100": "Mass or volume air flow sensor A circuit",
    "P0103": "Mass or volume air flow sensor A circuit high input",
    "P0133": "Oxygen sensor circuit slow response, bank 1 sensor 1",
    "P0300": "Random or multiple cylinder misfire detected",
    "P0302": "Cylinder 2 misfire detected",
    "P0304": "Cylinder 4 misfire detected",
    "U040100": "Invalid data received from ECM/PCM A",
    "B116816": "Steering angle sensor voltage too low",
    "U112300": "Data bus error value received",
    "U112200": "Data bus message implausible",
    "C102D00": "Tire pressure warning",
    "B10AF04": "Air quality sensor faulty",
    "U112100": "Data bus message missing",
    "U019900": "Lost communication with door control module A",
    "U105200": "Generator communication unavailable",
}


def decode_supported_pids(base_pid: int, bitmap: bytes) -> list[SupportedPid]:
    if len(bitmap) != 4:
        raise ValueError("Supported PID bitmap must be exactly four bytes")
    bits = int.from_bytes(bitmap, "big")
    supported: list[SupportedPid] = []
    for offset in range(1, 33):
        if bits & (1 << (32 - offset)):
            pid = base_pid + offset
            definition = PID_DEFINITIONS.get(pid)
            supported.append(
                SupportedPid(pid=pid, name=definition.name if definition else f"PID 0x{pid:02X}")
            )
    return supported


def decode_live_value(response: bytes) -> LiveValue:
    if len(response) < 3 or response[0] != 0x41:
        raise ValueError("Not a Mode 01 response")
    pid = response[1]
    definition = PID_DEFINITIONS.get(pid)
    if definition is None:
        raise ValueError(f"PID 0x{pid:02X} has no decoder")
    value = definition.decoder(response[2:])
    if isinstance(value, float):
        value = round(value, 2)
    return LiveValue(
        pid=pid,
        name=definition.name,
        value=value,
        unit=definition.unit,
        raw_response=response.hex().upper(),
    )


def decode_dtcs(response: bytes, module_id: int) -> list[DiagnosticTroubleCode]:
    if not response or response[0] not in OBD_DTC_RESPONSE_STATUS:
        raise ValueError("Not a supported OBD-II DTC response")
    status, source = OBD_DTC_RESPONSE_STATUS[response[0]]
    dtcs: list[DiagnosticTroubleCode] = []
    data = response[1:]
    for offset in range(0, len(data) - 1, 2):
        first, second = data[offset : offset + 2]
        if first == second == 0:
            continue
        code = _format_sae_dtc(first, second)
        dtcs.append(
            DiagnosticTroubleCode(
                code=code,
                module_id=module_id,
                status=status,
                description=describe_dtc(code),
                source=source,
                raw=bytes([first, second]).hex().upper(),
            )
        )
    return dtcs


def decode_uds_dtcs(
    response: bytes,
    module_id: int,
    module_name: str | None = None,
) -> list[DiagnosticTroubleCode]:
    if len(response) < 3 or response[:2] != b"\x59\x02":
        raise ValueError("Not a UDS reportDTCByStatusMask response")
    records = response[3:]
    if len(records) % 4:
        raise ValueError("Malformed UDS DTC response")
    dtcs: list[DiagnosticTroubleCode] = []
    for offset in range(0, len(records), 4):
        first, second, subtype, status_mask = records[offset : offset + 4]
        if first == second == subtype == 0:
            continue
        code = f"{_format_sae_dtc(first, second)}{subtype:02X}"
        flags = [
            label for mask, label in UDS_DTC_STATUS_FLAGS.items() if status_mask & mask
        ]
        dtcs.append(
            DiagnosticTroubleCode(
                code=code,
                module_id=module_id,
                module_name=module_name,
                status=_uds_status_label(status_mask),
                status_flags=flags,
                status_mask=status_mask,
                description=describe_dtc(code),
                source="UDS 0x19",
                raw=records[offset : offset + 4].hex().upper(),
            )
        )
    return dtcs


def describe_dtc(code: str) -> str:
    description = DTC_DESCRIPTIONS.get(code) or DTC_DESCRIPTIONS.get(code[:5])
    if description is not None:
        return description
    families = {
        "P": "Powertrain diagnostic trouble code",
        "C": "Chassis diagnostic trouble code",
        "B": "Body diagnostic trouble code",
        "U": "Network communication diagnostic trouble code",
    }
    return families.get(code[:1], "Diagnostic trouble code")


def _format_sae_dtc(first: int, second: int) -> str:
    prefixes = "PCBU"
    return f"{prefixes[first >> 6]}{(first >> 4) & 0x3}{first & 0xF:X}{second:02X}"


def _uds_status_label(status_mask: int) -> str:
    if status_mask & 0x03:
        return "active/static"
    if status_mask & 0x04:
        return "pending"
    if status_mask & 0x28:
        return "passive/sporadic"
    return "stored/history"

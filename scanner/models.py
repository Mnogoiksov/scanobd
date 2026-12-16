from __future__ import annotations

import time
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Direction(StrEnum):
    RX = "rx"
    TX = "tx"


class ConnectionState(StrEnum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"


class CanFrame(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp_ns: int = Field(default_factory=time.time_ns, ge=0)
    channel: int = Field(default=0, ge=0)
    arbitration_id: int = Field(ge=0, le=0x1FFFFFFF)
    is_extended: bool = False
    is_fd: bool = False
    bitrate_switch: bool = False
    direction: Direction = Direction.RX
    data: str = ""

    @field_validator("data")
    @classmethod
    def normalize_hex(cls, value: str) -> str:
        normalized = value.replace(" ", "").upper()
        if len(normalized) % 2:
            raise ValueError("CAN data must contain complete bytes")
        try:
            bytes.fromhex(normalized)
        except ValueError as error:
            raise ValueError("CAN data must be hexadecimal") from error
        return normalized

    @model_validator(mode="after")
    def validate_frame(self) -> CanFrame:
        max_bytes = 64 if self.is_fd else 8
        if self.dlc > max_bytes:
            raise ValueError(f"Frame exceeds {max_bytes}-byte payload limit")
        if not self.is_extended and self.arbitration_id > 0x7FF:
            raise ValueError("Standard CAN identifiers cannot exceed 0x7FF")
        if self.bitrate_switch and not self.is_fd:
            raise ValueError("Bitrate switch is valid only for CAN FD")
        return self

    @property
    def dlc(self) -> int:
        return len(self.data) // 2


class AdapterCapabilities(BaseModel):
    supports_classic_can: bool = True
    supports_can_fd: bool = False
    supports_listen_only: bool = True
    channel_count: int = Field(default=1, ge=1)
    bitrates: tuple[int, ...] = (125_000, 250_000, 500_000, 1_000_000)


class AdapterInfo(BaseModel):
    id: str
    name: str
    backend: str
    serial_number: str | None = None
    firmware: str | None = None
    connected: bool = False
    capabilities: AdapterCapabilities = Field(default_factory=AdapterCapabilities)


class ConnectionConfig(BaseModel):
    adapter_id: str = "virtual-0"
    bitrate: Literal[125000, 250000, 500000, 1000000] = 500_000
    channel: int = Field(default=0, ge=0)
    listen_only: bool = False
    confirm_active: bool = False
    can_fd: bool = False
    replay_path: str | None = None


class ConnectionStatus(BaseModel):
    state: ConnectionState = ConnectionState.DISCONNECTED
    adapter: AdapterInfo | None = None
    config: ConnectionConfig | None = None
    frames_received: int = 0
    frames_sent: int = 0
    error: str | None = None
    connected_at_ns: int | None = None


class CaptureStatus(BaseModel):
    recording: bool = False
    path: str | None = None
    frame_count: int = 0


class SupportedPid(BaseModel):
    pid: Annotated[int, Field(ge=0, le=0xFF)]
    name: str


class LiveValue(BaseModel):
    pid: int
    name: str
    value: float | int | str
    unit: str | None = None
    raw_response: str


class EcuModule(BaseModel):
    request_id: int
    response_id: int
    protocol: str
    name: str
    identifiers: dict[str, str] = Field(default_factory=dict)


class CatalogValue(BaseModel):
    signal_id: str
    name: str
    path: str | None = None
    value: float | int | str
    unit: str | None = None
    module_id: int
    source_id: str
    request: str
    raw_response: str


class PassiveCanValue(BaseModel):
    message: str
    signal: str
    value: float | int | str
    unit: str | None = None
    frame_id: int
    dbc_profile: str


class ScanCoverage(BaseModel):
    manufacturer: str | None = None
    profile_id: str | None = None
    profile_mode: str = "generic-only"
    generic_queries: int = 0
    extended_queries: int = 0
    successful_extended_queries: int = 0
    unqueried_extended_commands: int = 0
    decoded_catalog_signals: int = 0
    decoded_can_signals: int = 0
    obd_dtc_queries: int = 0
    uds_dtc_queries: int = 0
    uds_dtc_modules_queried: int = 0
    uds_dtc_modules_responded: int = 0
    dtc_query_failures: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class DiagnosticTroubleCode(BaseModel):
    code: str
    module_id: int
    module_name: str | None = None
    status: str
    status_flags: list[str] = Field(default_factory=list)
    status_mask: int | None = None
    description: str | None = None
    description_source: str | None = None
    description_scope: str | None = None
    system: str | None = None
    system_label: str | None = None
    manufacturer_references: list[str] = Field(default_factory=list)
    source: str = "OBD-II"
    raw: str


class ObdScanResult(BaseModel):
    vin: str | None = None
    manufacturer: str | None = None
    ecu_ids: list[int] = Field(default_factory=list)
    modules: list[EcuModule] = Field(default_factory=list)
    supported_pids: list[SupportedPid] = Field(default_factory=list)
    live_values: list[LiveValue] = Field(default_factory=list)
    catalog_values: list[CatalogValue] = Field(default_factory=list)
    passive_can_values: list[PassiveCanValue] = Field(default_factory=list)
    dtcs: list[DiagnosticTroubleCode] = Field(default_factory=list)
    raw_responses: list[CanFrame] = Field(default_factory=list)
    coverage: ScanCoverage = Field(default_factory=ScanCoverage)

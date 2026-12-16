from __future__ import annotations

from scanner.models import CanFrame


def single_frame_payload(frame: CanFrame) -> bytes | None:
    data = bytes.fromhex(frame.data)
    if not data or data[0] >> 4 != 0:
        return None
    length = data[0] & 0x0F
    if length > len(data) - 1:
        raise ValueError("Malformed ISO-TP single frame")
    return data[1 : 1 + length]


class IsoTpAssembler:
    def __init__(self) -> None:
        self._expected_length: int | None = None
        self._buffer = bytearray()
        self._next_sequence = 1

    def feed(self, frame: CanFrame) -> tuple[bytes | None, bool]:
        data = bytes.fromhex(frame.data)
        if not data:
            raise ValueError("Empty ISO-TP frame")
        frame_type = data[0] >> 4
        if frame_type == 0:
            length = data[0] & 0x0F
            return bytes(data[1 : 1 + length]), False
        if frame_type == 1:
            self._expected_length = ((data[0] & 0x0F) << 8) | data[1]
            self._buffer = bytearray(data[2:])
            self._next_sequence = 1
            return self._finish_if_complete(), True
        if frame_type == 2:
            if self._expected_length is None:
                raise ValueError("Consecutive frame received before a first frame")
            sequence = data[0] & 0x0F
            if sequence != self._next_sequence:
                raise ValueError("Unexpected ISO-TP sequence number")
            self._next_sequence = (self._next_sequence + 1) & 0x0F
            self._buffer.extend(data[1:])
            return self._finish_if_complete(), False
        raise ValueError(f"Unsupported ISO-TP frame type: {frame_type}")

    def _finish_if_complete(self) -> bytes | None:
        if self._expected_length is None or len(self._buffer) < self._expected_length:
            return None
        payload = bytes(self._buffer[: self._expected_length])
        self._expected_length = None
        self._buffer.clear()
        return payload

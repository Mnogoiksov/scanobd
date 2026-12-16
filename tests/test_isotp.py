from scanner.models import CanFrame
from scanner.protocols.obd2.isotp import IsoTpAssembler


def test_assembles_multiframe_payload() -> None:
    assembler = IsoTpAssembler()
    first = CanFrame(arbitration_id=0x7E8, data="100A490201575647")
    second = CanFrame(arbitration_id=0x7E8, data="215A5A5A00000000")

    payload, needs_flow_control = assembler.feed(first)
    assert payload is None
    assert needs_flow_control is True

    payload, needs_flow_control = assembler.feed(second)
    assert payload == bytes.fromhex("4902015756475A5A5A00")
    assert needs_flow_control is False


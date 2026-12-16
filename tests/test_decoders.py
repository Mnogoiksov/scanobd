from scanner.protocols.obd2.decoders import (
    decode_dtcs,
    decode_live_value,
    decode_supported_pids,
    decode_uds_dtcs,
)


def test_decodes_supported_pid_bitmap() -> None:
    supported = decode_supported_pids(0, bytes.fromhex("18000000"))
    assert [item.pid for item in supported] == [0x04, 0x05]


def test_decodes_engine_speed() -> None:
    value = decode_live_value(bytes.fromhex("410C1AF8"))
    assert value.name == "Engine speed"
    assert value.value == 1726
    assert value.unit == "rpm"


def test_decodes_standard_dtc() -> None:
    dtcs = decode_dtcs(bytes.fromhex("4301330000"), 0x7E8)
    assert len(dtcs) == 1
    assert dtcs[0].code == "P0133"
    assert dtcs[0].status == "stored"
    assert dtcs[0].source == "OBD-II Mode 03"


def test_decodes_pending_and_permanent_obd_dtcs() -> None:
    pending = decode_dtcs(bytes.fromhex("470302"), 0x7E8)
    permanent = decode_dtcs(bytes.fromhex("4A0304"), 0x7E8)

    assert [(dtc.code, dtc.status) for dtc in pending + permanent] == [
        ("P0302", "pending"),
        ("P0304", "permanent"),
    ]


def test_decodes_uds_dtc_subtype_and_status_flags() -> None:
    dtcs = decode_uds_dtcs(
        bytes.fromhex("5902FFC4010009D1210028"),
        0x7E9,
        "Transmission electronics",
    )

    assert [dtc.code for dtc in dtcs] == ["U040100", "U112100"]
    assert dtcs[0].status == "active/static"
    assert dtcs[0].status_flags == ["test failed", "confirmed"]
    assert dtcs[0].description == "Invalid data received from ECM/PCM A"
    assert dtcs[0].module_name == "Transmission electronics"
    assert dtcs[1].status == "passive/sporadic"
    assert dtcs[1].status_mask == 0x28


def test_rejects_malformed_uds_dtc_records() -> None:
    try:
        decode_uds_dtcs(bytes.fromhex("5902FFC40100"), 0x7E9)
    except ValueError as error:
        assert str(error) == "Malformed UDS DTC response"
    else:
        raise AssertionError("Malformed UDS DTC records must be rejected")

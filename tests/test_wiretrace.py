import logging

from tretlager.bridge import clickprobe, wiretrace, zwiftsvc


def test_describe_command_shows_all_fields():
    # op 4, field 5 (bike): gear ratio 12000, bike weight 1000
    data = bytes([0x04, 0x2A, 0x06, 0x10]) + zwiftsvc.varint(12000) + bytes([0x20]) + zwiftsvc.varint(1000)
    text = zwiftsvc.describe(data)
    assert "op 0x04" in text and "5={2=12000" in text and "4=1000" in text


def test_describe_keeps_unknown_fields_and_fixed_widths():
    data = bytes([0x41, 0x0D, 1, 2, 3, 4, 0x11, 1, 2, 3, 4, 5, 6, 7, 8, 0x38, 0x07])
    text = zwiftsvc.describe(data)
    assert "1=f:01020304" in text and "2=d:0102030405060708" in text and "7=7" in text


def test_describe_handshake_and_garbage():
    assert zwiftsvc.describe(b"RideOn\x01\x02").startswith("RideOn +0102")
    assert "not protobuf" in zwiftsvc.describe(bytes([0x09, 0xFF, 0xFF]))
    assert zwiftsvc.describe(b"") == "(empty)"


def test_short_names():
    assert wiretrace.short("00002ad9-0000-1000-8000-00805f9b34fb") == "2ad9"
    assert wiretrace.short(zwiftsvc.SYNC_RX) == "zwift-3"


def test_log_goes_to_file_and_nowhere_else(tmp_path):
    for h in list(wiretrace.log.handlers):
        wiretrace.log.removeHandler(h)
    path = tmp_path / "zwift-service.log"
    wiretrace.setup(path)
    wiretrace.setup(tmp_path / "other.log")  # second call changes nothing
    wiretrace.log.info("write zwift-3 04 08")
    for h in wiretrace.log.handlers:
        h.flush()
    assert "write zwift-3 04 08" in path.read_text()
    assert not (tmp_path / "other.log").exists()
    assert wiretrace.log.propagate is False
    for h in list(wiretrace.log.handlers):
        wiretrace.log.removeHandler(h)
        h.close()


def test_probe_masks_the_address():
    assert clickprobe.masked("AA:BB:CC:DD:EE:FF") == "xx:xx:xx:xx:EE:FF"

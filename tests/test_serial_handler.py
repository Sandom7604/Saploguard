import json
import pytest
import serial

from backend import serial_handler


class FakePort:
    def __init__(self, lines=None, is_open=True):
        self.lines = list(lines or [])
        self.is_open = is_open
        self.written = []
        self.flushed = 0

    def readline(self):
        if not self.lines:
            return b""
        return self.lines.pop(0)

    def write(self, payload):
        self.written.append(payload)
        return len(payload)

    def flush(self):
        self.flushed += 1

    def close(self):
        self.is_open = False

    def reset_input_buffer(self):
        pass


def test_read_sensor_data_parses_json():
    port = FakePort([b'{"type":"sensor","moisture":500,"light":300,"ir":1}\n'])
    result = serial_handler.read_sensor_data(port)
    assert result == {"type": "sensor", "moisture": 500, "light": 300, "ir": 1}


@pytest.mark.parametrize("line", [
    b"",
    b"not json\n",
    b"[]\n",
    b"\xff\xfe\n",
])
def test_read_sensor_data_ignores_invalid_lines(line):
    assert serial_handler.read_sensor_data(FakePort([line])) is None


def test_read_sensor_data_returns_none_for_closed_port():
    port = FakePort()
    port.is_open = False
    assert serial_handler.read_sensor_data(port) is None


def test_send_command_writes_newline_and_flushes():
    port = FakePort()
    assert serial_handler.send_command(port, "MODE:COLLECTION") is True
    assert port.written == [b"MODE:COLLECTION\n"]
    assert port.flushed == 1


def test_send_command_rejects_closed_port():
    port = FakePort()
    port.close()
    assert serial_handler.send_command(port, "STOP") is False


def test_send_command_handles_serial_error():
    class BrokenPort(FakePort):
        def write(self, payload):
            raise serial.SerialException("disconnected")

    assert serial_handler.send_command(BrokenPort(), "STOP") is False


def test_connect_arduino_returns_none_when_port_open_fails(monkeypatch):
    def fail(*args, **kwargs):
        raise serial.SerialException("port unavailable")

    monkeypatch.setattr(serial_handler.serial, "Serial", fail)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    assert serial_handler.connect_arduino() is None

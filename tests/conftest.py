import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# The application uses pyserial on the device. Tests use fake serial ports,
# so provide a small substitute when pyserial is not installed in the test
# environment.
import importlib.util
import types

if importlib.util.find_spec("serial") is None:
    serial_stub = types.ModuleType("serial")

    class SerialException(Exception):
        pass

    def unavailable_serial(*args, **kwargs):
        raise SerialException("pyserial is not installed in this test environment")

    serial_stub.SerialException = SerialException
    serial_stub.Serial = unavailable_serial
    sys.modules["serial"] = serial_stub

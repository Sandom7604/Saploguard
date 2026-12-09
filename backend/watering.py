"""Small command helper. Pump presence is learned from Arduino config JSON;
there is no second Python-side pump-connected configuration switch.
"""


class WateringController:
    MAX_RUNTIME_MS = 3000
    DATA_COLLECTION = "DATA_COLLECTION"
    PLANT_CARE = "PLANT_CARE"

    def __init__(self, serial_port):
        self.serial_port = serial_port
        self.pump_connected = None
        self.current_mode = self.PLANT_CARE
        self.pump_status = "UNKNOWN"
        self.auto_enabled = False

    def _send(self, command):
        if self.serial_port is None or not getattr(self.serial_port, "is_open", False):
            return False, "Arduino is not connected"
        try:
            self.serial_port.write((command + "\n").encode("utf-8"))
            self.serial_port.flush()
            return True, "Command sent; waiting for Arduino confirmation"
        except Exception as error:
            return False, f"Communication error: {error}"

    def set_mode(self, mode):
        if mode in ("COLLECTION", self.DATA_COLLECTION):
            return self._send("MODE:COLLECTION")
        if mode in ("CARE", self.PLANT_CARE):
            return self._send("MODE:CARE")
        return False, "Invalid mode. Use COLLECTION or CARE."

    def water(self, duration_ms=1000):
        if self.pump_connected is not True:
            return False, "Watering unavailable: Arduino has not confirmed a connected pump"
        if self.current_mode != self.PLANT_CARE:
            return False, "Switch to Plant Care Mode and wait for Arduino confirmation"
        if type(duration_ms) is not int or not 1 <= duration_ms <= self.MAX_RUNTIME_MS:
            return False, "Duration must be an integer between 1 and 3000 ms"
        return self._send(f"PUMP:{duration_ms}")

    def stop(self):
        return self._send("STOP")

    def set_auto(self, threshold):
        if self.pump_connected is not True:
            return False, "Arduino has not confirmed a connected pump"
        if self.current_mode != self.PLANT_CARE:
            return False, "Switch to Plant Care Mode first"
        if type(threshold) is not int or not 1 <= threshold <= 989:
            return False, "Enter a calibrated raw ADC threshold between 1 and 989"
        return self._send(f"AUTO:ON:{threshold}")

    def handle_message(self, message):
        if not isinstance(message, dict):
            return
        kind = message.get("type")
        if kind == "config" and type(message.get("pump_connected")) is bool:
            self.pump_connected = message["pump_connected"]
        elif kind == "mode":
            mode = message.get("mode")
            if mode in (self.DATA_COLLECTION, self.PLANT_CARE):
                self.current_mode = mode
        elif kind == "pump":
            self.pump_status = message.get("status", "UNKNOWN")
        elif kind == "auto":
            self.auto_enabled = message.get("enabled") is True

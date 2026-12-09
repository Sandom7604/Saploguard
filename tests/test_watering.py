import pytest

from backend.watering import WateringController


class FakePort:
    def __init__(self, is_open=True, fail_write=False):
        self.is_open = is_open
        self.fail_write = fail_write
        self.commands = []
        self.flush_count = 0

    def write(self, payload):
        if self.fail_write:
            raise OSError("USB disconnected")
        self.commands.append(payload.decode())
        return len(payload)

    def flush(self):
        self.flush_count += 1


def ready_controller():
    controller = WateringController(FakePort())
    controller.handle_message({"type": "config", "pump_connected": True})
    controller.handle_message({"type": "mode", "mode": "PLANT_CARE"})
    return controller


def test_pump_connection_is_learned_from_arduino_configuration():
    controller = WateringController(FakePort())
    assert controller.pump_connected is None
    controller.handle_message({"type": "config", "pump_connected": False})
    assert controller.pump_connected is False
    assert not controller.water(1000)[0]
    assert controller.serial_port.commands == []


def test_watering_requires_arduino_connected_pump_confirmation():
    controller = WateringController(FakePort())
    controller.handle_message({"type": "mode", "mode": "PLANT_CARE"})
    assert not controller.water(1000)[0]


def test_set_mode_accepts_short_names_and_constants():
    controller = WateringController(FakePort())
    assert controller.set_mode("CARE")[0]
    assert controller.set_mode(controller.PLANT_CARE)[0]
    assert controller.set_mode("COLLECTION")[0]
    assert controller.set_mode(controller.DATA_COLLECTION)[0]
    assert controller.serial_port.commands == [
        "MODE:CARE\n", "MODE:CARE\n", "MODE:COLLECTION\n", "MODE:COLLECTION\n"
    ]


def test_mode_changes_only_after_arduino_acknowledgement():
    controller = WateringController(FakePort())
    controller.set_mode("CARE")
    assert controller.current_mode == controller.DATA_COLLECTION
    controller.handle_message({"type": "mode", "mode": "PLANT_CARE"})
    assert controller.current_mode == controller.PLANT_CARE


@pytest.mark.parametrize("duration", [0, -1, 3001, 1.5, "1000", True, None])
def test_water_rejects_invalid_durations(duration):
    controller = ready_controller()
    assert not controller.water(duration)[0]
    assert controller.serial_port.commands == []


def test_water_sends_valid_duration_in_care_mode():
    controller = ready_controller()
    ok, message = controller.water(1500)
    assert ok
    assert "waiting" in message.lower()
    assert controller.serial_port.commands == ["PUMP:1500\n"]


def test_auto_watering_requires_calibrated_threshold():
    controller = ready_controller()
    assert not controller.set_auto(0)[0]
    assert not controller.set_auto(990)[0]
    assert controller.set_auto(320)[0]
    assert controller.serial_port.commands == ["AUTO:ON:320\n"]


def test_stop_sends_stop_command():
    controller = ready_controller()
    assert controller.stop()[0]
    assert controller.serial_port.commands == ["STOP\n"]


def test_controller_handles_closed_or_missing_port():
    assert not WateringController(None).stop()[0]
    assert not WateringController(FakePort(is_open=False)).stop()[0]


def test_controller_handles_write_failure():
    controller = WateringController(FakePort(fail_write=True))
    ok, message = controller.stop()
    assert not ok
    assert "communication error" in message.lower()


def test_pump_acknowledgement_updates_status():
    controller = ready_controller()
    controller.handle_message({"type": "pump", "status": "ON"})
    assert controller.pump_status == "ON"


def test_auto_acknowledgement_updates_status():
    controller = ready_controller()
    controller.handle_message({"type": "auto", "status": "ENABLED", "enabled": True})
    assert controller.auto_enabled is True


def test_unknown_acknowledgement_does_not_change_mode():
    controller = WateringController(FakePort())
    controller.handle_message({"type": "mode", "mode": "UNKNOWN"})
    assert controller.current_mode == controller.DATA_COLLECTION

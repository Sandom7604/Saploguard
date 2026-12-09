import main


class FakePort:
    is_open = True


def test_process_hardware_message_persists_single_arduino_pump_flag(monkeypatch):
    updates = []
    monkeypatch.setattr(main, "update_hardware_state", lambda **kwargs: updates.append(kwargs))
    main.process_hardware_message({"type": "config", "pump_connected": True})
    assert updates[0]["pump_connected"] is True
    assert updates[0]["arduino_connected"] is True


def test_process_hardware_message_ignores_non_boolean_pump_config(monkeypatch):
    updates = []
    monkeypatch.setattr(main, "update_hardware_state", lambda **kwargs: updates.append(kwargs))
    main.process_hardware_message({"type": "config", "pump_connected": "yes"})
    assert updates == []


def test_dashboard_command_queue_is_forwarded_by_logger(monkeypatch):
    finished = []
    monkeypatch.setattr(main, "claim_hardware_commands", lambda: [
        {"id": 4, "command": "MODE:CARE"},
        {"id": 5, "command": "PUMP:1000"},
    ])
    monkeypatch.setattr(main, "send_command", lambda port, command: command != "PUMP:1000")
    monkeypatch.setattr(main, "finish_hardware_command", lambda *args: finished.append(args))
    main.dispatch_hardware_commands(FakePort())
    assert finished == [
        (4, "SENT", "Sent to Arduino; awaiting hardware acknowledgement"),
        (5, "FAILED", "Could not write command to Arduino"),
    ]

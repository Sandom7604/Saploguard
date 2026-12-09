import main


class FakePort:
    def __init__(self):
        self.is_open = True
        self.closed = False

    def close(self):
        self.is_open = False
        self.closed = True


def test_main_logs_sensor_readings_and_closes_cleanly(tmp_path, monkeypatch):
    port = FakePort()
    saved = []
    commands = []
    reads = iter([
        {"type": "mode", "mode": "DATA_COLLECTION"},
        {"type": "sensor", "moisture": 610, "light": 420, "ir": 1},
    ])

    def fake_read(_port):
        try:
            return next(reads)
        except StopIteration:
            raise KeyboardInterrupt

    monkeypatch.setattr(main, "initialize_database", lambda: None)
    monkeypatch.setattr(main, "initialize_hardware_tables", lambda: None)
    monkeypatch.setattr(main, "update_hardware_state", lambda **kwargs: None)
    monkeypatch.setattr(main, "claim_hardware_commands", lambda: [])
    monkeypatch.setattr(main, "finish_hardware_command", lambda *args: None)
    monkeypatch.setattr(main, "initialize_csv", lambda: None)
    monkeypatch.setattr(main, "CSV_PATH", tmp_path / "data.csv")
    monkeypatch.setattr(main, "connect_arduino", lambda: port)
    monkeypatch.setattr(main, "send_command", lambda _p, command: commands.append(command) or True)
    monkeypatch.setattr(main, "read_sensor_data", fake_read)
    monkeypatch.setattr(
        main,
        "save_reading",
        lambda **kwargs: saved.append(kwargs)
    )

    main.main()

    assert len(saved) == 1
    assert saved[0]["moisture"] == 610
    assert saved[0]["light"] == 420
    assert saved[0]["ir"] == 1
    assert saved[0]["timestamp"].endswith("+05:30")
    assert commands[0] == "MODE:COLLECTION"
    assert commands[-2:] == ["STOP", "MODE:COLLECTION"]
    assert port.closed is True

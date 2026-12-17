import json

import pytest

from rentpulse import alerts, telegram


def test_private_pairing_requires_the_exact_code():
    def update(kind, text, chat_id):
        return {"message": {"text": text, "chat": {"type": kind, "id": chat_id}}}

    group = update("group", "pair", -1)
    wrong = update("private", "other", 2)
    right = update("private", "pair", 1)
    assert telegram.private_chat([group, wrong, right], "pair") == 1
    with pytest.raises(RuntimeError):
        telegram.private_chat([group, wrong], "pair")


def test_saved_pairing_is_used_for_normal_alerts(tmp_path, monkeypatch):
    config = tmp_path / "telegram.json"
    config.write_text(json.dumps({"token": "123:synthetic", "chat": 1}))
    monkeypatch.setattr(telegram, "CONFIG", config)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    sent = []
    monkeypatch.setattr(
        alerts, "api", lambda *args, **kwargs: sent.append((args, kwargs))
    )
    alerts.notify("Available")
    assert sent[0][0][1] == "sendMessage"
    assert sent[0][1]["chat_id"] == 1
    assert sent[0][1]["text"] == "Available"


@pytest.mark.parametrize("delivery_succeeds", [True, False])
def test_pairing_preserves_the_previous_configuration_on_failure(
    tmp_path, monkeypatch, delivery_succeeds
):
    config = tmp_path / "secrets" / "telegram.json"
    config.parent.mkdir()
    previous = {"token": "123:previous", "chat": 1}
    config.write_text(json.dumps(previous), encoding="utf-8")
    monkeypatch.setattr(telegram, "CONFIG", config)
    monkeypatch.setattr(telegram.os, "isatty", lambda _: True)
    monkeypatch.setattr(telegram, "getpass", lambda _: "456:replacement")
    monkeypatch.setattr(telegram.secrets, "token_hex", lambda _: "sample")
    monkeypatch.setattr("builtins.input", lambda _: "")

    def fake_api(_token, method, **_params):
        if method == "getMe":
            return {"username": "sample"}
        if method == "getUpdates":
            return [
                {
                    "message": {
                        "text": "rentpulse-sample",
                        "chat": {"type": "private", "id": 2},
                    }
                }
            ]
        if not delivery_succeeds:
            raise RuntimeError("offline")

    monkeypatch.setattr(telegram, "api", fake_api)
    if delivery_succeeds:
        telegram.setup()
        expected = {"token": "456:replacement", "chat": 2}
    else:
        with pytest.raises(RuntimeError, match="offline"):
            telegram.setup()
        expected = previous
    assert json.loads(config.read_text(encoding="utf-8")) == expected
    assert list(config.parent.iterdir()) == [config]


def test_windows_requires_telegram_instead_of_macos_notifications(monkeypatch):
    monkeypatch.setattr(alerts.sys, "platform", "win32")
    monkeypatch.setattr(alerts, "credentials", lambda: None)
    with pytest.raises(RuntimeError, match="--connect-telegram"):
        alerts.notify("Available")

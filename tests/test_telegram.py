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

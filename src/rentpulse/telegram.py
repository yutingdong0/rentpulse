"""Telegram transport and local private-chat pairing."""

import json
import os
import re
import secrets
from getpass import getpass
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

CONFIG = Path("secrets/telegram.json")


def api(token, method, **params):
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise RuntimeError("Telegram Token 格式不正确")
    data = urlencode(params).encode()
    try:
        with urlopen(
            f"https://api.telegram.org/bot{token}/{method}", data, timeout=15
        ) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Telegram 返回 HTTP {exc.code}") from None
    except (URLError, OSError, ValueError):
        raise RuntimeError("无法连接 Telegram 或响应无效") from None
    if not payload.get("ok"):
        raise RuntimeError("Telegram 未接受请求")
    return payload["result"]


def credentials():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if token or chat:
        if not (token and chat):
            raise RuntimeError("请同时设置 Telegram Token 和 Chat ID")
        return token, chat
    try:
        saved = json.loads(CONFIG.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise RuntimeError("无法读取 Telegram 本地配置") from None
    if not isinstance(saved, dict) or not saved.get("token") or not saved.get("chat"):
        raise RuntimeError("Telegram 本地配置不完整")
    return saved["token"], saved["chat"]


def private_chat(updates, code):
    matches = {
        chat["id"]
        for update in updates
        if (message := update.get("message"))
        and message.get("text") == code
        and (chat := message.get("chat", {})).get("type") == "private"
    }
    if len(matches) != 1:
        raise RuntimeError("未找到唯一匹配的私聊，请确认已向这个 Bot 发送配对码")
    return matches.pop()


def setup():
    if not os.isatty(0):
        raise RuntimeError("请在本机终端运行配置向导")
    while True:
        token = getpass(
            "粘贴 BotFather 给你的 Bot Token（屏幕不会显示字符），然后按回车："
        ).strip()
        if not token:
            print("没有收到 Token，请粘贴后再按回车。", flush=True)
            continue
        print("正在验证 Token…", flush=True)
        try:
            username = api(token, "getMe")["username"]
            break
        except RuntimeError as exc:
            print(f"{exc}。请重试，或按 Ctrl+C 退出。", flush=True)
    code = "rentpulse-" + secrets.token_hex(8)
    print(f"在手机打开 https://t.me/{username}，点 Start，再发送下面这一整行")
    print(code, flush=True)
    while True:
        input("在 Telegram 私聊发送配对码后，回到此窗口按回车。")
        print("正在查找你的 Telegram 私聊…", flush=True)
        updates = api(token, "getUpdates", allowed_updates='["message"]')
        try:
            chat = private_chat(updates, code)
            break
        except RuntimeError as exc:
            print(f"{exc}。可用同一个配对码重试。", flush=True)
    CONFIG.parent.mkdir(mode=0o700, exist_ok=True)
    pending = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=CONFIG.parent, delete=False
        ) as file:
            pending = Path(file.name)
            json.dump({"token": token, "chat": chat}, file)
        print("已找到私聊，正在发送一条测试消息…", flush=True)
        api(
            token,
            "sendMessage",
            chat_id=chat,
            text="【RentPulse 测试】Telegram 已接通。这是一条测试通知。",
        )
        pending.replace(CONFIG)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
    print("Telegram 已接受测试消息。本机配置已保存，请查看手机是否收到。")

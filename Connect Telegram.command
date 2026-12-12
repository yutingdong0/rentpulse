#!/bin/zsh
cd -- "${0:A:h}" || exit 1
.venv/bin/python -m rentpulse --connect-telegram
result=$?
read -r '?按回车关闭窗口。'
exit "$result"

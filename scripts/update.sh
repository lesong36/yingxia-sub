#!/bin/bash
# 本机（大陆网络）测源 → 提交 → 推送。由 launchd 每天 08:05 触发。
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/Users/coty/.local/bin"
cd "$(dirname "$0")/.." || exit 1
LOG="$HOME/.hermes/logs/yingxia-sub.log"
mkdir -p "$HOME/.hermes/logs"
{
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') 开始测源"
  /usr/bin/python3 scripts/build.py || { echo "build 失败"; exit 1; }
  git add sub.json status.json state.json
  if git diff --cached --quiet; then
    echo "无变化"
  else
    git -c user.name="coty" -c user.email="coty@local" commit -m "测源 $(date '+%Y-%m-%d %H:%M')" || exit 1
    git pull --rebase -q origin main && git push -q origin main
    echo "已推送"
  fi
} >> "$LOG" 2>&1

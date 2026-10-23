#!/usr/bin/env bash
# AI Notify - Linux desktop notification backend (P103 / T2).
# Contract: positional args <event> [project] [summary];
# exit 0 = submitted / 1 = backend unavailable or send failed / 2 = invalid args or event.
# Event->title mapping is the single source for the Linux family.

set -u

EVENTS="task.completed decision.required task.failed agent.idle"

fail2() { echo "ai-notify: $1" >&2; exit 2; }
fail1() { echo "ai-notify: $1" >&2; exit 1; }

[ $# -ge 1 ] && [ $# -le 3 ] || fail2 "expected 1..3 positional arguments, got $#"

EVENT="$1"
case " $EVENTS " in
  *" $EVENT "*) ;;
  *) fail2 "unknown event '$EVENT' (legal: $EVENTS)" ;;
esac

case "$EVENT" in
  task.completed)    TITLE="AI 任务完成" ;;
  decision.required) TITLE="等待人工决策" ;;
  task.failed)       TITLE="AI 任务失败" ;;
  agent.idle)        TITLE="AI 会话空闲" ;;
esac

PROJECT="${2:-AI Coding}"
SUMMARY="${3:-任务状态更新}"

# Content guards: single-line + length caps (mirror windows/notify.ps1).
PROJECT="$(printf '%s' "$PROJECT" | tr '\r\n' '  ')"
SUMMARY="$(printf '%s' "$SUMMARY" | tr '\r\n' '  ')"
[ ${#PROJECT} -gt 100 ] && PROJECT="${PROJECT:0:100}"
[ ${#SUMMARY} -gt 200 ] && SUMMARY="${SUMMARY:0:200}"

command -v notify-send >/dev/null 2>&1 \
  || fail1 "notify-send not found (install the distribution's libnotify-bin package for desktop notifications)"

if ! notify-send --urgency=normal -- "$TITLE" "$PROJECT - $SUMMARY"; then
  fail1 "notify-send failed"
fi
exit 0

# AI Notify - Windows Toast backend (P103 / T2).
# Contract: positional args <event> [project] [summary];
# exit 0 = submitted / 1 = backend unavailable or send failed / 2 = invalid args or event.
# Validation runs BEFORE the backend (constraint 1: invalid event exits 2 even when
# BurntToast is missing). Event->title mapping is the single source for the Windows
# family (WSL + pure Windows share this file). Adopted verbatim in P103-T1 from the
# machine-verified implementation; T2 adds the exit-code contract and content guards
# only - the BurntToast construction is unchanged.

$ErrorActionPreference = "Stop"

$EVENTS = @("task.completed", "decision.required", "task.failed", "agent.idle")
$LABELS = @{
    "task.completed"    = "AI 任务完成"
    "decision.required" = "等待人工决策"
    "task.failed"       = "AI 任务失败"
    "agent.idle"        = "AI 会话空闲"
}

function Exit-Code2([string]$detail) {
    [Console]::Error.WriteLine("ai-notify: invalid arguments - $detail")
    exit 2
}

# Arg count (positional contract: <event> [project] [summary])
if ($args.Count -lt 1 -or $args.Count -gt 3) {
    Exit-Code2 "expected 1..3 positional arguments, got $($args.Count)"
}

$Event = "$($args[0])".Trim()
if ($EVENTS -notcontains $Event) {
    Exit-Code2 "unknown event '$Event' (legal: $($EVENTS -join ', '))"
}

$Project = if ($args.Count -ge 2) { "$($args[1])" } else { "AI Coding" }
$Summary = if ($args.Count -ge 3) { "$($args[2])" } else { "任务状态更新" }

# Content guards: single-line + length caps (toast shows ~2 lines; see README).
$Project = ($Project -replace "[`r`n]", " ")
if ($Project.Length -gt 100) { $Project = $Project.Substring(0, 100) }
$Summary = ($Summary -replace "[`r`n]", " ")
if ($Summary.Length -gt 200) { $Summary = $Summary.Substring(0, 200) }

try {
    Import-Module BurntToast -ErrorAction Stop

    $title = $LABELS[$Event]
    $body = "$Project - $Summary"

    $content = New-BTContent `
        -Visual (
            New-BTVisual `
                -BindingGeneric (
                    New-BTBinding `
                        -Children @(
                            (New-BTText -Content $title)
                            (New-BTText -Content $body)
                        )
                )
        ) `
        -ActivationType Background

    Submit-BTNotification -Content $content
    exit 0
}
catch {
    [Console]::Error.WriteLine(
        "Notification failed: $($_.Exception.Message)"
    )
    exit 1
}

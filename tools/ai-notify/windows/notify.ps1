param(
    [Parameter(Mandatory = $true)]
    [ValidateSet(
        "task.completed",
        "decision.required",
        "task.failed",
        "agent.idle"
    )]
    [string]$Event,

    [string]$Project = "AI Coding",

    [string]$Summary = "任务状态更新"
)

$ErrorActionPreference = "Stop"

try {
    Import-Module BurntToast -ErrorAction Stop

    $labels = @{
        "task.completed"   = "AI 任务完成"
        "decision.required" = "等待人工决策"
        "task.failed"      = "AI 任务失败"
        "agent.idle"       = "AI 会话空闲"
    }

    $title = $labels[$Event]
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
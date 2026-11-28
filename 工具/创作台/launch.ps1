param(
    [switch]$NoBrowser,
    [switch]$Restart,
    [switch]$Status,
    [switch]$Stop
)

$ErrorActionPreference = 'Stop'
try {
    # The desktop and packaged Codex can resolve AppData to different locations.
    # Use the dashboard's workspace-local session so both reuse one server.
    $workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
    $runtime = Join-Path $workspace '.short-drama'
    $dashboard = Join-Path $PSScriptRoot 'dashboard.py'
    $python = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue |
        Where-Object Source -NotLike '*\Microsoft\WindowsApps\*' |
        Select-Object -First 1
    $pythonArgs = @('-B', $dashboard)
    if (-not $python) {
        $python = Get-Command py.exe -CommandType Application | Select-Object -First 1
        $pythonArgs = @('-3') + $pythonArgs
    }

    if ($Status) {
        $pythonArgs += '--status'
    } elseif ($Stop) {
        $pythonArgs += '--stop'
    } else {
        $pythonArgs += @('--port', '4211', '--detach')
        if (-not $NoBrowser) { $pythonArgs += '--open' }
        if ($Restart) { $pythonArgs += '--restart' }
    }
    $env:PYTHONUTF8 = '1'
    & $python.Source @pythonArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Dashboard exited with code $LASTEXITCODE. Local logs: $runtime"
    }
} catch {
    if ($NoBrowser -or $Status -or $Stop) { throw }
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show($_.Exception.Message, 'BeyondSight Dashboard') | Out-Null
    exit 1
}

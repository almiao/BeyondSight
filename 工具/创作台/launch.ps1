param(
    [switch]$NoBrowser,
    [switch]$Restart,
    [switch]$Status,
    [switch]$Stop
)

$ErrorActionPreference = 'Stop'

function Read-DashboardState([string]$StatePath) {
    if (-not (Test-Path -LiteralPath $StatePath)) { return $null }
    try {
        $stream = [System.IO.File]::Open(
            $StatePath,
            [System.IO.FileMode]::Open,
            [System.IO.FileAccess]::Read,
            [System.IO.FileShare]::ReadWrite
        )
        try {
            $reader = New-Object System.IO.StreamReader($stream, [System.Text.Encoding]::UTF8)
            return ($reader.ReadToEnd() | ConvertFrom-Json)
        } finally {
            $stream.Dispose()
        }
    } catch {
        return $null
    }
}

function Test-DashboardAlive($State) {
    if (-not $State -or -not $State.host -or -not $State.port) { return $false }
    try {
        $probe = "http://$($State.host):$($State.port)/"
        $resp = Invoke-WebRequest -Uri $probe -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        return ($resp.StatusCode -eq 200)
    } catch {
        return $false
    }
}

try {
    $workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
    $runtime = Join-Path $workspace '.short-drama'
    $stateFile = Join-Path $runtime 'dashboard.json'
    $dashboard = Join-Path $PSScriptRoot 'dashboard.py'

    $state = Read-DashboardState $stateFile
    $alive = Test-DashboardAlive $state

    if ($Status) {
        if ($alive) {
            Write-Output "Running (PID $($state.pid)): $($state.url)"
            exit 0
        }
        Write-Output 'Stopped'
        exit 1
    }

    if ($Stop) {
        if ($state -and $state.pid) {
            Stop-Process -Id ([int]$state.pid) -Force -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 300
        }
        exit 0
    }

    # Fast path: if already running and not restarting, open browser immediately without lock contention.
    if ($alive -and -not $Restart) {
        if (-not $NoBrowser -and $state.url) {
            Start-Process $state.url | Out-Null
        }
        Write-Output "Dashboard: $($state.url)"
        exit 0
    }

    # Clean up old server before starting or restarting so dashboard.json.lock is released.
    if ($state -and $state.pid) {
        Stop-Process -Id ([int]$state.pid) -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 400
    }

    $python = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue |
        Where-Object Source -NotLike '*\Microsoft\WindowsApps\*' |
        Select-Object -First 1
    $argList = @('-B', "`"$dashboard`"", '--port', '4211', '--detach')
    if (-not $python) {
        $python = Get-Command py.exe -CommandType Application | Select-Object -First 1
        $argList = @('-3') + $argList
    }
    if (-not $python) {
        throw '未找到可用的 Python 环境，无法启动见仙创作台。'
    }

    $env:PYTHONUTF8 = '1'
    Start-Process -FilePath $python.Source -ArgumentList ($argList -join ' ') -WorkingDirectory $workspace -WindowStyle Hidden | Out-Null

    $readyState = $null
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 250
        $candidate = Read-DashboardState $stateFile
        if (Test-DashboardAlive $candidate) {
            $readyState = $candidate
            break
        }
    }

    if (-not $readyState) {
        throw "见仙创作台后台未能在预期时间内就绪，请检查日志：$runtime\dashboard.log"
    }

    if (-not $NoBrowser -and $readyState.url) {
        Start-Process $readyState.url | Out-Null
    }
    Write-Output "Dashboard: $($readyState.url)"
} catch {
    if ($NoBrowser -or $Status -or $Stop) { throw }
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show($_.Exception.Message, '见仙创作台') | Out-Null
    exit 1
}

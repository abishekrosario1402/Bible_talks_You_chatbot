param(
    [switch]$FrontendOnly,
    [switch]$UsePostgres,
    [switch]$SkipInstall,
    [switch]$StopExisting
)

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$RunDir = Join-Path $RootDir ".codex\run-logs"
$BackendVenvDir = Join-Path $BackendDir ".venv-win"
$BackendPython = Join-Path $BackendVenvDir "Scripts\python.exe"

New-Item -ItemType Directory -Force -Path $RunDir | Out-Null

function Get-RequiredCommand {
    param(
        [string[]]$Names,
        [string]$InstallHint
    )

    foreach ($Name in $Names) {
        $Command = Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($Command) {
            return $Command.Source
        }
    }

    throw "Missing command: $($Names -join ' or '). $InstallHint"
}

function Escape-SingleQuotedPowerShell {
    param([string]$Value)
    return $Value.Replace("'", "''")
}

function Start-DevWindow {
    param(
        [string]$Title,
        [string]$ScriptPath
    )

    $Shell = (Get-Command pwsh -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    if (-not $Shell) {
        $Shell = (Get-Command powershell.exe -ErrorAction Stop | Select-Object -First 1).Source
    }

    try {
        Start-Process `
            -FilePath $Shell `
            -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-File", $ScriptPath) `
            -WorkingDirectory $RootDir
    }
    catch {
        Write-Warning "Start-Process failed, falling back to cmd.exe start: $($_.Exception.Message)"
        & $env:ComSpec /c start "`"$Title`"" "`"$Shell`"" -NoExit -ExecutionPolicy Bypass -File "`"$ScriptPath`""
    }
}

function Get-PortOwners {
    param([int[]]$Ports)

    Get-NetTCPConnection -LocalPort $Ports -ErrorAction SilentlyContinue |
        Where-Object { $_.State -eq "Listen" } |
        Select-Object -Property LocalPort, OwningProcess -Unique
}

function Stop-PortOwners {
    param([int[]]$Ports)

    $Owners = Get-PortOwners -Ports $Ports
    foreach ($Owner in $Owners) {
        Write-Host "Stopping process $($Owner.OwningProcess) on port $($Owner.LocalPort)..."
        Stop-Process -Id $Owner.OwningProcess -Force -ErrorAction Stop
    }
}

function Assert-PortsAvailable {
    param([int[]]$Ports)

    $Owners = Get-PortOwners -Ports $Ports
    if ($Owners) {
        $Details = ($Owners | ForEach-Object { "port $($_.LocalPort) by process $($_.OwningProcess)" }) -join ", "
        throw "$Details is already in use. Close the old dev terminal, or rerun with: .\run-dev.ps1 -StopExisting"
    }
}

if ($StopExisting) {
    Stop-PortOwners -Ports @(8000, 5173)
}

$EnvFile = Join-Path $RootDir ".env"
$EnvExample = Join-Path $RootDir ".env.example"
if (-not (Test-Path $EnvFile) -and (Test-Path $EnvExample)) {
    Copy-Item -LiteralPath $EnvExample -Destination $EnvFile
    Write-Warning "Created .env from .env.example. Edit OPENAI_API_KEY in .env for AI chat, speech, and transcription."
}

if (Test-Path $EnvFile) {
    $EnvText = Get-Content -LiteralPath $EnvFile -Raw
    if ($EnvText -match "OPENAI_API_KEY\s*=\s*(your_openai_api_key_here)?\s*(\r?\n|$)") {
        Write-Warning "OPENAI_API_KEY is not set in .env. The app can start, but AI features will fail until you add your key."
    }
}

if (-not $FrontendOnly -and $UsePostgres) {
    $Docker = Get-Command docker -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($Docker) {
        Write-Host "Starting PostgreSQL..."
        Push-Location $RootDir
        try {
            & docker compose up -d postgres
        }
        finally {
            Pop-Location
        }
    }
    else {
        Write-Warning "Docker was not found. The app will use the DATABASE_URL from .env instead."
    }
}

if (-not $SkipInstall) {
    $Npm = Get-RequiredCommand -Names @("npm.cmd", "npm") -InstallHint "Install Node.js LTS, then rerun this script."

    if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
        Write-Host "Installing frontend dependencies..."
        Push-Location $FrontendDir
        try {
            & $Npm install
        }
        finally {
            Pop-Location
        }
    }

    if (-not $FrontendOnly) {
        if (-not (Test-Path $BackendPython)) {
            $Python = Get-RequiredCommand -Names @("py.exe", "py", "python.exe", "python", "python3") -InstallHint "Install Python 3.11+ and enable 'Add python.exe to PATH'."
            Write-Host "Creating backend virtual environment..."
            Push-Location $BackendDir
            try {
                if ((Split-Path -Leaf $Python) -in @("py.exe", "py")) {
                    & $Python -3 -m venv .venv-win
                }
                else {
                    & $Python -m venv .venv-win
                }
            }
            finally {
                Pop-Location
            }
        }

        Write-Host "Installing backend dependencies..."
        Push-Location $BackendDir
        try {
            & $BackendPython -m pip install -r requirements.txt
        }
        finally {
            Pop-Location
        }
    }
}

if (-not $FrontendOnly) {
    if (-not (Test-Path $BackendPython)) {
        throw "Backend Python was not found at $BackendPython. Rerun without -SkipInstall after installing Python 3.11+."
    }

    Assert-PortsAvailable -Ports @(8000)

    $BackendScript = Join-Path $RunDir "start-backend.ps1"
    $BackendDirEscaped = Escape-SingleQuotedPowerShell $BackendDir
    $BackendPythonEscaped = Escape-SingleQuotedPowerShell $BackendPython
    Set-Content -LiteralPath $BackendScript -Encoding UTF8 -Value @"
`$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath '$BackendDirEscaped'
& '$BackendPythonEscaped' -m uvicorn app.main:app --reload --port 8000
"@

    Start-DevWindow -Title "Bible AI Backend" -ScriptPath $BackendScript
}

$NpmForRun = Get-RequiredCommand -Names @("npm.cmd", "npm") -InstallHint "Install Node.js LTS, then rerun this script."
Assert-PortsAvailable -Ports @(5173)
$FrontendScript = Join-Path $RunDir "start-frontend.ps1"
$FrontendDirEscaped = Escape-SingleQuotedPowerShell $FrontendDir
$NpmEscaped = Escape-SingleQuotedPowerShell $NpmForRun
Set-Content -LiteralPath $FrontendScript -Encoding UTF8 -Value @"
`$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath '$FrontendDirEscaped'
& '$NpmEscaped' run dev
"@

Start-DevWindow -Title "Bible AI Frontend" -ScriptPath $FrontendScript

Write-Host ""
Write-Host "Bible AI is starting."
Write-Host "Frontend: http://localhost:5173"
if (-not $FrontendOnly) {
    Write-Host "Backend:  http://localhost:8000/api/health"
}
Write-Host "Keep the opened terminal windows running while you use the app."

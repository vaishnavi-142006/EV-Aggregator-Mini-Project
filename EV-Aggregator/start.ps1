# EV Aggregator development launcher. Use a separate PowerShell process as shown in README.
[CmdletBinding()]
param(
    [switch]$BrowserTest, [switch]$Demo, [switch]$Lan, [switch]$Check, [switch]$Setup, [switch]$Install,
    [string]$Python = "python",
    [string]$FrontendUrl = ""
)
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$pythonExe = Join-Path $backend "venv\Scripts\python.exe"
$apiProcess = $null
$webProcess = $null
function Assert-EvSuccess([string]$task) {
    if ($LASTEXITCODE -ne 0) { throw "$task failed. See the message above." }
}
function Install-EvPackages([string]$directory, [string]$marker) {
    Push-Location -LiteralPath $directory
    try {
        if ($Install -or -not (Test-Path -LiteralPath $marker)) {
            & npm.cmd ci
            Assert-EvSuccess "Installing JavaScript packages"
        }
    } finally { Pop-Location }
}
if ($BrowserTest) {
    if ($Lan) { throw "Browser tests require localhost." }
    $Demo = $true
}
if ($Demo -and ($Check -or $Setup)) { throw "Use -Demo separately from -Setup or -Check." }
Push-Location -LiteralPath $root
try {
    $env:ANONYMIZED_TELEMETRY = "false"
    if ($FrontendUrl) {
        $publicUrl = [System.Uri]$FrontendUrl
        if (-not $publicUrl.IsAbsoluteUri -or $publicUrl.Scheme -ne 'https' -or
            $publicUrl.UserInfo -or $publicUrl.Query -or $publicUrl.Fragment -or
            $publicUrl.AbsolutePath -ne '/' -or $publicUrl.IsLoopback) {
            throw "Use the HTTPS origin of your existing EV Aggregator site, without a path."
        }
        $env:FRONTEND_URL = $publicUrl.GetLeftPart([System.UriPartial]::Authority)
    }
    if ($Demo) {
        $env:DIRECT_URL = "sqlite:///./ev_demo_local.db"
        $env:EV_BROWSER_TEST = "false"
        if ($BrowserTest) {
            $env:EV_BROWSER_TEST = "true"
            # The isolated UI suite uses seven demo logins from one loopback address.
            $env:LOGIN_RATE_LIMIT_MAX_ATTEMPTS = "10"
            $env:DIRECT_URL = "sqlite:///./ev_test_$([guid]::NewGuid().ToString('N')).db"
        }
        $env:ENABLE_DEMO_LOGIN = "true"
        $env:DEBUG = "false"
        $env:APP_ENV = "development"
        $env:COOKIE_SECURE = "false"
        $env:LLM_PROVIDER = "none"
        $env:RAZORPAY_TEST_MODE = "false"
        $env:JWT_SECRET_KEY = "CHANGE_ME_LOCAL"
        $env:CSRF_SECRET_KEY = "CHANGE_ME_LOCAL"
        $env:EV_LOCAL_ONLY = "true"
        $env:UPLOAD_DIR = "./uploads/demo"
        $env:ML_ARTIFACTS_DIR = "./ml_artifacts/demo"
        $env:CHROMA_PERSIST_DIR = "./chroma_data/demo"
    } elseif ($env:DIRECT_URL) {
        throw "A terminal DIRECT_URL overrides the root .env. Start a fresh terminal or run Remove-Item Env:DIRECT_URL in this terminal."
    }
    $fresh = -not (Test-Path -LiteralPath $pythonExe)
    if ($fresh) {
        & $Python -m venv (Join-Path $backend "venv")
        Assert-EvSuccess "Creating the backend virtual environment"
    }
    $marker = Join-Path $backend "venv\.ev-installed"
    $requirements = Join-Path $backend "requirements.txt"
    $digest = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
    if ($fresh -or $Install -or -not (Test-Path $marker) -or ((Get-Content $marker -Raw).Trim() -ne $digest)) {
        & $pythonExe -m pip install -r $requirements
        Assert-EvSuccess "Installing Python dependencies"
        & $pythonExe -m pip check
        Assert-EvSuccess "Checking Python dependencies"
        Set-Content -LiteralPath $marker -Value $digest
    }
    if (-not $Demo) {
        Install-EvPackages $root "node_modules\.bin\prisma.cmd"
        if ($Setup) {
            & $pythonExe backend\scripts\configure.py
            Assert-EvSuccess "Preparing .env"
            return
        }
        if (-not (Test-Path -LiteralPath ".env")) { throw "Use -Setup to prepare your local environment or use -Demo." }
        & npm.cmd run prisma:validate
        Assert-EvSuccess "Prisma validation"
        & npm.cmd run prisma:generate
        Assert-EvSuccess "Prisma generation"
        & $pythonExe backend\scripts\doctor.py
        if ($LASTEXITCODE -eq 3) { throw "No public tables found. Review docs/DATABASE.md before approving any changes." }
        Assert-EvSuccess "Read-only PostgreSQL inspection"
        if ($Check) { return }
    }
    Install-EvPackages $frontend "node_modules\.bin\vite.cmd"
    foreach ($port in 8000,5173) {
        if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
            throw "Port $port is already in use. Stop the earlier server before restarting."
        }
    }
    if ($Demo) {
        Push-Location -LiteralPath $backend
        try {
            & $pythonExe scripts\seed_demo_data.py
            Assert-EvSuccess "Preparing fictional demo data"
        } finally { Pop-Location }
    }
    $apiProcess = Start-Process -NoNewWindow -PassThru -WorkingDirectory $backend -FilePath $pythonExe -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log"
    $ready = $false
    for ($n = 0; $n -lt 120; $n++) {
        if ($apiProcess.HasExited) { throw "Backend exited. Review the startup error above." }
        try {
            $status = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/status" -TimeoutSec 3
            if ($status.database_connected -and ($status.demo_mode -eq [bool]$Demo)) { $ready = $true; break }
        } catch {}
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw "Backend failed its database or mode check." }
    $bind = "localhost"
    if ($Lan) { $bind = "0.0.0.0"; Write-Warning "Only use trusted Wi-Fi. Keep private data and real credentials out of LAN demos." }
    Write-Host "Database driver $($status.database_driver). Keep this window open. Press Ctrl+C to stop."
    if (-not $Demo -and $status.account_links_local_only) {
        Write-Warning "Email links point to this computer. Open them here. Use a reachable HTTPS FRONTEND_URL for phone access."
    }
    $webProcess = Start-Process -NoNewWindow -PassThru -WorkingDirectory $frontend -FilePath "node.exe" -ArgumentList "node_modules/vite/bin/vite.js --host $bind --port 5173 --strictPort"
    while (-not $apiProcess.HasExited -and -not $webProcess.HasExited) { Start-Sleep -Seconds 1 }
    if ($apiProcess.HasExited -or $webProcess.ExitCode -ne 0) { throw "A server exited. See the preceding messages." }
} finally {
    foreach ($child in $webProcess,$apiProcess) {
        if ($null -ne $child -and -not $child.HasExited) { Stop-Process -Id $child.Id -ErrorAction SilentlyContinue }
    }
    Pop-Location
}

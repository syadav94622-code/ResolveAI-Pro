$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

$python = (Get-Command python).Source
$api = $null
$healthy = $false

try {
    $health = Invoke-RestMethod `
        http://127.0.0.1:8000/health `
        -TimeoutSec 3

    $healthy = $health.status -eq "healthy"
}
catch {
    $healthy = $false
}

try {

    if (-not $healthy) {

        Write-Host "Starting business sandbox..."

        $api = Start-Process `
            -FilePath $python `
            -ArgumentList @(
                "-m", "uvicorn", "sandbox.api:app",
                "--host", "127.0.0.1",
                "--port", "8000"
            ) `
            -PassThru -NoNewWindow

        for ($i = 0; $i -lt 20; $i++) {

            Start-Sleep -Seconds 1

            if ($api.HasExited) {
                throw "Sandbox process exited."
            }

            try {

                $health = Invoke-RestMethod `
                    http://127.0.0.1:8000/health `
                    -TimeoutSec 2

                if ($health.status -eq "healthy") {
                    $healthy = $true
                    break
                }
            }
            catch {}
        }
    }

    if (-not $healthy) {
        throw "Business sandbox health check failed."
    }

    Write-Host "Sandbox API healthy"
    Write-Host "Starting ResolveAI Pro..."

    & $python -m streamlit run resolveai_app.py `
        --theme.base dark `
        --server.address 127.0.0.1
}
finally {

    if ($null -ne $api -and -not $api.HasExited) {

        Stop-Process -Id $api.Id
    }
}

# Быстрая проверка окружения (Windows)
Set-Location $PSScriptRoot\..

if (-not (Test-Path .env)) {
    Write-Host "Создайте .env из .env.example" -ForegroundColor Yellow
    exit 1
}

python -m app.main check @args
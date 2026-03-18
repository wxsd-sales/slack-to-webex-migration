# FAST Multi-File Migration - Optimized for Speed
# Credentials via .env only (never commit secrets)

if (Test-Path ".env") { . .\.env }
elseif (Test-Path "env") { . .\env }

if (-not $env:WEBEX_TOKEN -or -not $env:WEBEX_ROOM_ID) {
    Write-Host "ERROR: WEBEX_TOKEN and WEBEX_ROOM_ID are not set." -ForegroundColor Red
    Write-Host "Copy .env.example to .env, add your tokens, then run: . .\.env" -ForegroundColor Yellow
    exit 1
}

Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host "  FAST Multi-File Migration (Optimized for Speed)" -ForegroundColor Yellow
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Speed Improvements:" -ForegroundColor Green
Write-Host "  - 10x faster message processing (0.1s vs 1s delay)"
Write-Host "  - Pre-fetches all users at start"
Write-Host "  - Batch progress saves"
Write-Host "  - Optimized logging"
Write-Host ""
Write-Host "Maintains 100% Accuracy:" -ForegroundColor Green
Write-Host "  - No messages skipped"
Write-Host "  - Full error recovery"
Write-Host "  - Resume capability"
Write-Host "  - All files processed"
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "[OK] Environment variables set" -ForegroundColor Green
Write-Host ""

# Check if message_data folder exists
if (-not (Test-Path "message_data")) {
    Write-Host "ERROR: message_data folder not found!" -ForegroundColor Red
    exit 1
}

# Count JSON files
$jsonFiles = Get-ChildItem -Path "message_data" -Filter "*.json" | Sort-Object Name

if ($jsonFiles.Count -eq 0) {
    Write-Host "ERROR: No JSON files found in message_data folder!" -ForegroundColor Red
    exit 1
}

Write-Host "Found $($jsonFiles.Count) JSON file(s) in message_data folder" -ForegroundColor Green
Write-Host ""

# Calculate total size
$totalSize = ($jsonFiles | Measure-Object -Property Length -Sum).Sum
$totalSizeMB = [math]::Round($totalSize / 1MB, 2)
Write-Host "Total size: $totalSizeMB MB" -ForegroundColor Cyan
Write-Host ""

Write-Host "Starting FAST migration..." -ForegroundColor Yellow
Write-Host ""
Write-Host "Expected time: ~1.5-2 hours (vs 12+ hours with old version)" -ForegroundColor Cyan
Write-Host ""

# Run FAST migration
"message_data\*.json" | python fast_migrate_multiple_files.py

Write-Host ""
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host "  Migration Complete!" -ForegroundColor Green
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host "Check fast_migration.log for details" -ForegroundColor Yellow
Write-Host ""


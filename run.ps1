Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "     StudyMind AI - Startup Script" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Starting Flask Server..." -ForegroundColor Yellow

Set-Location backend
py -3 app.py

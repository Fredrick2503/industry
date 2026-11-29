#!/usr/bin/env pwsh

Write-Host "Starting Motor Monitoring System..." -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv .venv
}

& .\.venv\Scripts\Activate.ps1

Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt

Write-Host ""
Write-Host "Starting data collector..." -ForegroundColor Green
Start-Process pwsh -ArgumentList "-NoExit", "-Command", "python data_collector.py" -WindowTitle "Data Collector"

Start-Sleep -Seconds 3

Write-Host "Starting Historical Analytics Dashboard..." -ForegroundColor Green
Start-Process pwsh -ArgumentList "-NoExit", "-Command", "streamlit run analytics_dashboard.py" -WindowTitle "Historical Analytics Dashboard"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Services started!" -ForegroundColor Cyan
Write-Host "Dashboard: http://localhost:8501" -ForegroundColor Cyan
Write-Host "Data collector logging to data/motor_data_YYYYMMDD.csv" -ForegroundColor Cyan
Write-Host "Close the console windows to stop services." -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
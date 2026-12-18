Write-Host "Starting Banking Complaint Root-Cause Intelligence (Dev Mode)..." -ForegroundColor Cyan
$root = $PSScriptRoot

$lines = netstat -ano -p TCP 2>$null | Select-String ":8000\s+.*LISTENING\s+(\d+)"
foreach ($line in $lines) {
    if ($line.Matches.Count -gt 0) {
        $pidToKill = $line.Matches[0].Groups[1].Value
        if ($pidToKill -and $pidToKill -ne "0") {
            Write-Host "Stopping older server on port 8000 (PID $pidToKill)..." -ForegroundColor Yellow
            taskkill /PID $pidToKill /F 2>$null | Out-Null
        }
    }
}
Start-Sleep -Milliseconds 600

$backend = Start-Process -FilePath "$root\.venv\Scripts\python.exe" -ArgumentList "-m","uvicorn","backend.app.main:app","--reload","--host","127.0.0.1","--port","8000" -WorkingDirectory $root -PassThru
Write-Host "Backend API running at http://127.0.0.1:8000 (PID $($backend.Id))" -ForegroundColor Green
try {
    Set-Location "$root\frontend"
    npm run dev
} finally {
    Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
}

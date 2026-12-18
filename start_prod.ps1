Write-Host "Starting Banking Complaint Root-Cause Intelligence (Production Server)..." -ForegroundColor Cyan
Set-Location $PSScriptRoot

# Stop any older running backend server (port 8000 or uvicorn backend.app.main:app)
try {
    $procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.CommandLine -like "*backend.app.main:app*"
    }
    foreach ($p in $procs) {
        Write-Host "Stopping older backend server (PID $($p.ProcessId))..." -ForegroundColor Yellow
        Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    }
} catch {}

try {
    $conns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        if ($c.OwningProcess -and $c.OwningProcess -ne 0) {
            Write-Host "Stopping process on port 8000 (PID $($c.OwningProcess))..." -ForegroundColor Yellow
            Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        }
    }
} catch {}

Start-Sleep -Milliseconds 800

# Verify whether port 8000 is available; if still occupied by another process, use 8080
$port = .\.venv\Scripts\python.exe -c "
import socket
for p in (8000, 8080, 8081):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(('127.0.0.1', p))
        s.close()
        print(p)
        break
    except OSError:
        s.close()
"
if (-not $port) { $port = 8080 }

if ($port -ne "8000") {
    Write-Host "Port 8000 is still occupied by another process. Starting on port $port instead!" -ForegroundColor Yellow
}
Write-Host "Open in your browser: http://127.0.0.1:$port" -ForegroundColor Green
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port $port

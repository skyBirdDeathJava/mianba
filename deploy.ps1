# ============================================
# Mianba Deploy Script
# Usage: .\deploy.ps1
# ============================================

$ErrorActionPreference = "Stop"

$SERVER       = "43.99.50.203"
$USER_NAME    = "root"
$REMOTE_PATH  = "/var/www/mianbar"
$SSH_PORT     = 22
$SSH_TARGET   = "${USER_NAME}@${SERVER}"
$LOCAL_BACKEND = Join-Path $PSScriptRoot "backend"

$SSH_OPTS = @(
    "-o", "StrictHostKeyChecking=no",
    "-o", "UserKnownHostsFile=/dev/null",
    "-p", "$SSH_PORT"
)

$SCP_OPTS = @(
    "-o", "StrictHostKeyChecking=no",
    "-o", "UserKnownHostsFile=/dev/null",
    "-P", "$SSH_PORT"
)

$EXCLUDES = @(
    ".env*", "temp", "temp_audio", "__pycache__",
    "*.pyc", "*.pyo", "*.log", "test_*", "test_result*", "mianba.json"
)

function Exec-Remote($cmd, $timeout = 0) {
    $sshArgs = $SSH_OPTS + @($SSH_TARGET, $cmd)
    if ($timeout -gt 0) {
        $job = Start-Job -ScriptBlock {
            param($a) & "ssh" @a
        } -ArgumentList (,$sshArgs)
        $done = Wait-Job $job -Timeout $timeout
        $out = Receive-Job $job -ErrorAction SilentlyContinue
        Remove-Job $job -Force
        if (-not $done) { throw "Remote command timed out (${timeout}s): $cmd" }
        return $out
    } else {
        return & "ssh" @sshArgs
    }
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Mianba Deploy" -ForegroundColor Cyan
Write-Host "  Server: ${SSH_TARGET}" -ForegroundColor Cyan
Write-Host "  Target: ${REMOTE_PATH}" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# ---------- 1. SSH check ----------
Write-Host ""
Write-Host ">>> Checking SSH ..." -ForegroundColor Yellow
try {
    $alive = Exec-Remote "echo alive" 8
    if ($alive -ne "alive") { throw "unexpected: $alive" }
} catch {
    Write-Host "[ERROR] SSH failed or timed out (8s)" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] SSH connected" -ForegroundColor Green

# ---------- 2. Check local tar ----------
Write-Host ""
Write-Host ">>> Checking local tar ..." -ForegroundColor Yellow
$tarCmd = Get-Command tar -ErrorAction SilentlyContinue
if (-not $tarCmd) {
    Write-Host "[ERROR] tar not found" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] tar found: $($tarCmd.Source)" -ForegroundColor Green

# ---------- 3. Back up server .env (用 .deploybak 后缀，避免被 scp 覆盖) ----------
Write-Host ""
Write-Host ">>> Backing up server .env ..." -ForegroundColor Yellow
Exec-Remote "cp ${REMOTE_PATH}/backend/.env ${REMOTE_PATH}/backend/.env.deploybak 2>/dev/null; echo DONE" | Out-Null
Write-Host "[OK] Server .env backed up" -ForegroundColor Green

# ---------- 4. Check rsync availability ----------
Write-Host ""
$rsyncLocal = Get-Command rsync -ErrorAction SilentlyContinue

if ($rsyncLocal) {
    # ---------- 4a. rsync mode ----------
    Write-Host "[OK] Local rsync found: $($rsyncLocal.Source)" -ForegroundColor Green

    Write-Host ""
    Write-Host ">>> Checking rsync on server ..." -ForegroundColor Yellow
    try {
        $serverRsync = (Exec-Remote "command -v rsync || echo NOT_FOUND" 10).Trim()
    } catch {
        $serverRsync = "NOT_FOUND"
    }
    if ($serverRsync -eq "NOT_FOUND" -or [string]::IsNullOrWhiteSpace($serverRsync)) {
        Write-Host "[INFO] Installing rsync on server ..." -ForegroundColor Yellow
        try {
            Exec-Remote "apt-get update -qq && apt-get install -y rsync" 60 | Out-Null
        } catch {
            Write-Host "[ERROR] Failed to install rsync on server" -ForegroundColor Red
            exit 1
        }
        Write-Host "[OK] rsync installed on server" -ForegroundColor Green
    } else {
        Write-Host "[OK] Server rsync: ${serverRsync}" -ForegroundColor Green
    }

    Write-Host ""
    Write-Host ">>> Ensuring target directory ..." -ForegroundColor Yellow
    Exec-Remote "mkdir -p ${REMOTE_PATH}/backend" | Out-Null

    Write-Host ""
    Write-Host ">>> Syncing files (rsync) ..." -ForegroundColor Yellow

    $excludeArgs = $EXCLUDES | ForEach-Object { "--exclude=$_" }
    $rsyncArgs = @(
        "-avz", "--delete", "--progress"
    ) + $excludeArgs + @(
        "-e", "ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -p ${SSH_PORT}",
        "${LOCAL_BACKEND}/",
        "${SSH_TARGET}:${REMOTE_PATH}/backend/"
    )

    & "rsync" @rsyncArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] rsync failed! (exit: ${LASTEXITCODE})" -ForegroundColor Red
        exit 1
    }
    Write-Host "[OK] Files synced via rsync" -ForegroundColor Green
} else {
    # ---------- 4b. scp recursive (fallback) ----------
    Write-Host "[INFO] rsync not found locally, using scp recursive instead" -ForegroundColor Yellow

    Write-Host ""
    Write-Host ">>> Ensuring target directory ..." -ForegroundColor Yellow
    Exec-Remote "mkdir -p ${REMOTE_PATH}/backend" | Out-Null
    Write-Host "[OK] Target directory ready" -ForegroundColor Green

    Write-Host ""
    Write-Host ">>> Syncing files (scp) ..." -ForegroundColor Yellow

    $scpRecurseArgs = $SCP_OPTS + @("-r", "${LOCAL_BACKEND}\.", "${SSH_TARGET}:${REMOTE_PATH}/backend/")
    & "scp" @scpRecurseArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] scp failed! (exit: ${LASTEXITCODE})" -ForegroundColor Red
        exit 1
    }
    Write-Host "[OK] Files synced via scp" -ForegroundColor Green
}

# ---------- 5. Restore server .env (从 .deploybak 恢复，防止本地 .env 覆盖) ----------
Write-Host ""
Write-Host ">>> Restoring server .env ..." -ForegroundColor Yellow
Exec-Remote "if [ -f ${REMOTE_PATH}/backend/.env.deploybak ]; then cp ${REMOTE_PATH}/backend/.env.deploybak ${REMOTE_PATH}/backend/.env && rm ${REMOTE_PATH}/backend/.env.deploybak && echo RESTORED; else echo NO_BACKUP; fi" | Out-Null
Write-Host "[OK] Server .env preserved" -ForegroundColor Green

# ---------- 6. .env.example ----------
Write-Host ""
Write-Host ">>> Syncing .env.example ..." -ForegroundColor Yellow
$scpArgs = $SCP_OPTS + @("${LOCAL_BACKEND}/.env.example", "${SSH_TARGET}:${REMOTE_PATH}/backend/")
& "scp" @scpArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host "[WARN] .env.example scp failed, continuing..." -ForegroundColor Yellow
} else {
    Write-Host "[OK] .env.example synced" -ForegroundColor Green
}

# ---------- 7. Install deps ----------
Write-Host ""
Write-Host ">>> Installing dependencies ..." -ForegroundColor Yellow
try {
    $out = Exec-Remote "cd ${REMOTE_PATH} && source venv/bin/activate && pip install -r backend/requirements.txt && echo DEPLOY_DONE" 120
    if ($out -match "DEPLOY_DONE") {
        Write-Host "[OK] Dependencies installed" -ForegroundColor Green
    } else {
        Write-Host "[WARN] pip may have warnings, continuing..." -ForegroundColor Yellow
    }
} catch {
    Write-Host "[ERROR] pip install failed or timed out" -ForegroundColor Red
}

# ---------- 8. Restart service ----------
Write-Host ""
Write-Host ">>> Restarting service ..." -ForegroundColor Yellow
try {
    Exec-Remote "systemctl daemon-reload && systemctl restart mianbar" 15 | Out-Null
    Write-Host "[OK] Restart triggered" -ForegroundColor Green
} catch {
    Write-Host "[ERROR] Restart command failed" -ForegroundColor Red
    exit 1
}

# ---------- 9. Wait ----------
Write-Host ""
Write-Host ">>> Waiting 5 seconds for service to start ..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# ---------- 10. Check status ----------
try {
    $status = (Exec-Remote "systemctl is-active mianbar" 8).Trim()
} catch {
    $status = "unknown"
}
if ($status -eq "active") {
    Write-Host "[OK] Service is active" -ForegroundColor Green
} else {
    Write-Host "[ERROR] Service status: ${status}" -ForegroundColor Red
    try {
        $logs = Exec-Remote "journalctl -u mianbar -n 20 --no-pager" 10
        Write-Host $logs
    } catch {}
    exit 1
}

# ---------- 11. Check port ----------
Write-Host ""
Write-Host ">>> Checking port 8023 ..." -ForegroundColor Yellow
try {
    $port = (Exec-Remote "ss -tlnp | grep ':8023' || echo PORT_NOT_FOUND" 8).Trim()
} catch {
    $port = "PORT_NOT_FOUND"
}
if ($port -match "PORT_NOT_FOUND") {
    Write-Host "[WARN] Port 8023 not listening" -ForegroundColor Yellow
} else {
    Write-Host "[OK] Port 8023 is listening" -ForegroundColor Green
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Deploy complete!" -ForegroundColor Green
Write-Host "  http://${SERVER}" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# QueryLab: inicia la página y la publica con un enlace https temporal de Cloudflare.
# Se abre con doble clic en "Publicar QueryLab.bat". No hace falta VS Code.
# Al cerrar (Enter o cerrando esta ventana) el enlace deja de funcionar.

Set-Location $PSScriptRoot
$Host.UI.RawUI.WindowTitle = 'QueryLab - publicado'
$puerto = 5001

$cf = @("${env:ProgramFiles(x86)}\cloudflared\cloudflared.exe", "$env:ProgramFiles\cloudflared\cloudflared.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $cf) {
    Write-Host 'No se encontró cloudflared. Instálalo con:  winget install Cloudflare.cloudflared' -ForegroundColor Red
    Read-Host 'Presiona Enter para salir'
    exit 1
}

# Si la vez anterior se cerró la ventana con la X, quedan procesos ocultos: se detienen.
$pids = Join-Path $env:TEMP 'querylab.pids'
if (Test-Path $pids) {
    Get-Content $pids | ForEach-Object { Stop-Process -Id ([int]$_) -Force -ErrorAction SilentlyContinue }
    Remove-Item $pids -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
}

# 1) La página (si ya está corriendo en ese puerto, se reutiliza)
$servidor = $null
if (Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "La página ya estaba corriendo en el puerto $puerto." -ForegroundColor DarkGray
} else {
    Write-Host 'Iniciando la página...' -ForegroundColor Cyan
    $env:AULA_PORT = "$puerto"
    $env:PYTHONIOENCODING = 'utf-8'
    $servidor = Start-Process python -ArgumentList 'app.py' -WindowStyle Hidden -PassThru
    for ($i = 0; $i -lt 30 -and -not (Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue); $i++) {
        Start-Sleep -Milliseconds 500
    }
}

# 2) El túnel público
Write-Host 'Creando el enlace público...' -ForegroundColor Cyan
$log = Join-Path $env:TEMP 'querylab-tunel.log'
Remove-Item $log -ErrorAction SilentlyContinue
$tunel = Start-Process $cf -ArgumentList "tunnel --no-autoupdate --url http://127.0.0.1:$puerto" `
    -RedirectStandardError $log -WindowStyle Hidden -PassThru

@($tunel.Id) + @($servidor | Where-Object { $_ } | ForEach-Object { $_.Id }) | Set-Content $pids

$url = $null
for ($i = 0; $i -lt 60 -and -not $url; $i++) {
    Start-Sleep -Seconds 1
    if (Test-Path $log) {
        $m = Select-String -Path $log -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' | Select-Object -First 1
        if ($m) { $url = $m.Matches[0].Value }
    }
}

try {
    if (-not $url) {
        Write-Host 'No se pudo crear el enlace. Revisa tu conexión a internet.' -ForegroundColor Red
        Read-Host 'Presiona Enter para salir'
        return
    }
    Set-Clipboard -Value $url
    Write-Host ''
    Write-Host '  ==========================================================' -ForegroundColor Green
    Write-Host '   QueryLab está publicado en:' -ForegroundColor Green
    Write-Host "   $url" -ForegroundColor Yellow
    Write-Host '   (el enlace ya está copiado: pégalo con Ctrl+V)' -ForegroundColor DarkGray
    Write-Host '  ==========================================================' -ForegroundColor Green
    Write-Host ''
    Write-Host '  Deja esta ventana abierta mientras quieras que se vea.'
    if (-not $env:QUERYLAB_SIN_NAVEGADOR) { Start-Process $url }
    Read-Host '  Presiona Enter para detener la publicación'
} finally {
    Write-Host 'Deteniendo...' -ForegroundColor DarkGray
    if ($tunel -and -not $tunel.HasExited) { Stop-Process -Id $tunel.Id -Force -ErrorAction SilentlyContinue }
    if ($servidor -and -not $servidor.HasExited) { Stop-Process -Id $servidor.Id -Force -ErrorAction SilentlyContinue }
    Remove-Item $pids -ErrorAction SilentlyContinue
}

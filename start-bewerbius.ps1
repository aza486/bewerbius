# Windows standalone launcher. Uses a NEW Compose project; never touches bewerbius-dev.
param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker fehlt. Installiere Docker Desktop: https://www.docker.com/products/docker-desktop/ und starte es mit WSL 2.'
    }
    try {
        & docker compose version --short
        if ($LASTEXITCODE -ne 0) { throw 'Compose not available' }
    } catch { throw 'Docker Compose fehlt. Aktualisiere Docker Desktop.' }
    if ($env:DOCKER_HOST -or $env:DOCKER_CONTEXT) {
        throw 'Docker-Host ist manuell gesetzt. Verwende fuer diese lokale Installation den lokalen Docker-Desktop-Kontext.'
    }
    $endpoint = & docker context inspect --format '{{.Endpoints.docker.Host}}'
    if ($LASTEXITCODE -ne 0 -or "$endpoint" -notlike 'npipe://*') {
        throw 'Kein lokaler Windows-Docker-Kontext. Docker Desktop starten und den Linux-Kontext auswaehlen.'
    }
    try {
        $osType = & docker info --format '{{.OSType}}'
        if ($LASTEXITCODE -ne 0 -or "$osType" -ne 'linux') { throw 'Engine unavailable' }
    } catch { throw 'Docker Engine nicht erreichbar oder Windows-Container aktiv. Docker Desktop starten, WSL 2 aktualisieren und Linux-Container verwenden.' }
    foreach ($required in @('compose.standalone.yml','Dockerfile','setup-dev.ps1','workflows/setup-owner.cjs','workflows/bewerbius-v1.json','workflows/bewerbius-resume-v1.json','workflows/check-webhook.py','web/index.html')) {
        if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
            throw "Projektdatei fehlt: $required. Bewerbius vollstaendig entpacken oder auschecken."
        }
    }
    # Compose gives process variables precedence over --env-file. Refuse overrides.
    foreach ($name in @('BEWERBIUS_PORT','BEWERBIUS_N8N_PORT','BEWERBIUS_N8N_VERSION','BEWERBIUS_TIMEZONE','BEWERBIUS_WEBHOOK_TOKEN','N8N_ENCRYPTION_KEY')) {
        if (Test-Path "Env:$name") { throw "Umgebungsvariable $name ist gesetzt. Entferne sie aus dieser Shell; die lokale Konfiguration bleibt unveraendert." }
    }

    function New-RandomHex {
        $b = New-Object byte[] 32
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($b) } finally { $rng.Dispose() }
        return ([BitConverter]::ToString($b)).Replace('-','').ToLowerInvariant()
    }
    $file = '.env.standalone'
    if (-not (Test-Path -LiteralPath $file)) {
        # Create once; never rotate a key while its database volume exists.
        $volumes = @(& docker volume ls --format '{{.Name}}')
        if ($LASTEXITCODE -ne 0) { throw 'Docker-Datenvolumes konnten nicht geprueft werden.' }
        if ($volumes -contains 'bewerbius_n8n_data' -or $volumes -contains 'bewerbius_templates') {
            throw 'Datenvolume existiert bereits, aber die Konfiguration fehlt. Originale .env.standalone wiederherstellen, nicht neu erzeugen.'
        }
        @(
            'BEWERBIUS_PORT=18084'
            'BEWERBIUS_N8N_PORT=15679'
            'BEWERBIUS_N8N_VERSION=2.25.7'
            'BEWERBIUS_TIMEZONE=Europe/Berlin'
            "BEWERBIUS_WEBHOOK_TOKEN=$(New-RandomHex)"
            "N8N_ENCRYPTION_KEY=$(New-RandomHex)"
        ) | Set-Content -LiteralPath $file -Encoding ASCII
        Write-Host 'Lokale Konfiguration erstellt.'
    }
    $lines = @(Get-Content -LiteralPath $file)
    foreach ($name in @('BEWERBIUS_WEBHOOK_TOKEN','N8N_ENCRYPTION_KEY')) {
        if (@($lines | Where-Object { $_ -match "^$name=[a-f0-9]{64}$" }).Count -ne 1) {
            throw "Ungueltige oder fehlende Konfiguration: $name. Bestehende Schluessel nicht ersetzen."
        }
    }
    $portLine = @($lines | Where-Object { $_ -match '^BEWERBIUS_PORT=[0-9]{1,5}$' })
    if ($portLine.Count -ne 1) { throw 'BEWERBIUS_PORT in .env.standalone fehlt oder ist ungueltig.' }
    $port = [int]($portLine[0].Split('=')[1])
    if ($port -lt 1024 -or $port -gt 65535) { throw 'Ungueltiger lokaler Port.' }
    $compose = @('compose','-p','bewerbius','--env-file',$file,'-f','compose.standalone.yml')
    & docker @compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Compose-Konfiguration ungueltig.' }
    & docker @compose up -d --build
    if ($LASTEXITCODE -ne 0) { throw 'Containerstart fehlgeschlagen. Pruefe Internetzugang, Docker-Speicher, belegte Ports und die Docker-Ausgabe. Keine Volumes loeschen.' }
    & docker @compose exec -T n8n node /opt/bewerbius/workflows/setup-owner.cjs
    if ($LASTEXITCODE -ne 0) { throw 'Automatische n8n-Kontoerstellung nicht bestaetigt. Bestehende Konten bleiben erhalten.' }

    Get-Content -Raw workflows/check-webhook.py | & docker @compose exec -T pdf-engine python -
    $probe = $LASTEXITCODE
    if ($probe -eq 10) {
        $answer = Read-Host 'KI-Verbindung fehlt. Mit OpenAI-Key einrichten? [J/n]'
        if ($answer -eq '' -or $answer -match '^[jJyY]$') {
            # Explicit confirmation before import into this dedicated instance.
            & (Join-Path $PSScriptRoot 'setup-dev.ps1') -ProjectName bewerbius -EnvFile $file
        } else {
            Write-Host 'KI-Einrichtung uebersprungen. Starte dieses Skript erneut, um sie nachzuholen.'
        }
    } elseif ($probe -ne 0) {
        throw 'Webhook-Pruefung nicht eindeutig. Kein Workflow wurde importiert oder ersetzt.'
    } else {
        Write-Host 'KI-Webhook bereits eingerichtet. Kein Neuimport. Fuer Lebenslaeufe bei einem Update den separaten Workflow gemaess docs/n8n-setup.md importieren oder aktualisieren.'
    }
    $url = "http://localhost:$port"
    $healthy = $false
    for ($i=0; $i -lt 30; $i++) {
        try {
            $health = Invoke-RestMethod "$url/health" -TimeoutSec 3
            if ($health.ok -eq $true) { $healthy = $true; break }
        } catch { }
        Start-Sleep -Seconds 1
    }
    if (-not $healthy) { throw 'Bewerbius-Backend nicht erreichbar. Pruefe den lokalen Containerstatus.' }
    Write-Host "Bewerbius: $url (Version $($health.version))"
    if (-not $NoBrowser) { Start-Process $url }
} catch {
    Write-Host "Einrichtung gestoppt: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
} finally {
    Pop-Location
}

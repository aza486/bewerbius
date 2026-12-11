# Development-only bootstrap for the dedicated Compose project.
# Run from the repository with: powershell -NoProfile -File .\setup-dev.ps1
param(
    [ValidateSet('bewerbius-dev','bewerbius')][string]$ProjectName = 'bewerbius-dev',
    [ValidateSet('.env','.env.standalone')][string]$EnvFile = '.env'
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath $EnvFile)) { throw 'Create the local .env first.' }
    $lines = @(Get-Content -LiteralPath $EnvFile | Where-Object { $_ -match '^BEWERBIUS_WEBHOOK_TOKEN=[a-f0-9]{64}$' })
    if ($lines.Count -ne 1) { throw 'Expected one generated BEWERBIUS_WEBHOOK_TOKEN in .env.' }
    $token = $lines[0].Substring('BEWERBIUS_WEBHOOK_TOKEN='.Length)
    $compose = @('compose','-p',$ProjectName,'--env-file',$EnvFile,'-f','compose.standalone.yml')
    $secure = Read-Host 'OpenAI API key' -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        $payload = @{apiKey=$key; webhookToken=$token} | ConvertTo-Json -Compress
        $payload | & docker @compose exec -T n8n node /opt/bewerbius/workflows/setup-standalone.cjs
        if ($LASTEXITCODE -ne 0) { throw 'n8n bootstrap failed. See the stage above.' }
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        $secure.Dispose()
        $key = $null
        $payload = $null
    }

    & docker @compose restart n8n
    if ($LASTEXITCODE -ne 0) { throw 'n8n restart failed.' }

    # Probe the authenticated production webhook with an intentionally invalid
    # request. The workflow rejects it before any paid OpenAI call.
    @'
import json, os, time, urllib.request, urllib.error
url = os.environ["BEWERBIUS_N8N_URL"]
token = os.environ["BEWERBIUS_WEBHOOK_TOKEN"]
def probe(auth):
    headers = {"Content-Type": "application/json"}
    if auth:
        headers["X-Bewerbius-Token"] = token
    req = urllib.request.Request(url, data=b"{}", headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (OSError, urllib.error.URLError):
        return 0, b""
for _ in range(40):
    code, body = probe(True)
    try:
        result = json.loads(body)
    except ValueError:
        result = {}
    if code == 502 and isinstance(result, dict) and result.get("error", {}).get("stage") == "Auftrag validieren":
        unauth, _ = probe(False)
        if unauth not in (401, 403):
            raise SystemExit("Webhook authorization check failed: HTTP " + str(unauth))
        print("Production webhook and header authentication: OK")
        break
    time.sleep(2)
else:
    raise SystemExit("Production webhook not verified: last HTTP " + str(code))
'@ | & docker @compose exec -T pdf-engine python -
    if ($LASTEXITCODE -ne 0) { throw 'Webhook verification failed.' }
    Write-Host 'Setup complete. The first real application is the next test.'
} finally {
    $token = $null
    Pop-Location
}

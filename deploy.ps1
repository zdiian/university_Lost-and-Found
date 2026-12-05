param([ValidateSet('Start', 'Stop')][string]$Action = 'Start')

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$settings = Join-Path $PSScriptRoot '.deploy.env'
$compose = @('compose', '--env-file', 'deploy.env', '--env-file', '.deploy.env', '--file', 'compose.deploy.yaml')

function New-Secret {
    $bytes = [byte[]]::new(32)
    $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $random.GetBytes($bytes)
    } finally {
        $random.Dispose()
    }
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}

function Get-DockerType {
    $ErrorActionPreference = 'SilentlyContinue'
    $containerType = & $docker info --format '{{.OSType}}' 2>$null
    if ($LASTEXITCODE -eq 0) { return $containerType }
}

try {
    if ($Action -eq 'Stop' -and -not (Test-Path -LiteralPath $settings -PathType Leaf)) {
        Write-Host 'No deployment configuration exists in this directory.'
        exit 0
    }
    $docker = (Get-Command docker.exe -ErrorAction Stop).Source
    $dockerType = Get-DockerType
    if (-not $dockerType -and $Action -eq 'Start') {
        $desktop = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
        if (-not (Test-Path -LiteralPath $desktop -PathType Leaf)) { throw 'Start Docker Desktop or the local Docker engine first.' }
        Write-Host 'Starting Docker Desktop...'
        Start-Process -FilePath $desktop -WindowStyle Hidden
        $deadline = [DateTime]::UtcNow.AddSeconds(100)
        do {
            Start-Sleep -Seconds 2
            $dockerType = Get-DockerType
        } until ($dockerType -or [DateTime]::UtcNow -ge $deadline)
    }
    if ($dockerType -ne 'linux') { throw 'A local Docker engine running Linux containers is required.' }

    if ($Action -eq 'Stop') {
        & $docker @compose down
        if ($LASTEXITCODE -ne 0) { throw 'Docker Compose could not stop the deployment.' }
        Write-Host 'Deployment stopped. Host data directories are retained.'
        exit 0
    }

    if (-not (Test-Path -LiteralPath $settings -PathType Leaf)) {
        $lines = @(
            "CAMPUS_MYSQL_PASSWORD=$(New-Secret)"
            "CAMPUS_MYSQL_ROOT_PASSWORD=$(New-Secret)"
            "CAMPUS_RABBITMQ_PASSWORD=$(New-Secret)"
            "CAMPUS_JWT_SECRET=$(New-Secret)"
        )
        $stream = [System.IO.File]::Open($settings, 'CreateNew', 'Write', 'None')
        try {
            $writer = [System.IO.StreamWriter]::new($stream)
            try { $writer.WriteLine($lines -join "`n") } finally { $writer.Dispose() }
        } finally {
            $stream.Dispose()
        }
    }

    & $docker @compose up -d --build --wait --wait-timeout 180
    if ($LASTEXITCODE -ne 0) { throw 'Deployment failed. Check the Docker Compose output above.' }
    $binding = & $docker @compose port web 80
    if ($LASTEXITCODE -ne 0 -or -not $binding) { throw 'Could not read the published web address.' }
    $address = $binding -replace '^(0\.0\.0\.0|\[::\]):', '127.0.0.1:'
    $url = "http://$address/"
    Write-Host "Deployment ready. Opening $url"
    Start-Process $url
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}

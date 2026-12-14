param(
    [string]$BackupRoot = '..\moodboard-backups'
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path '.env.deploy') -or -not (Test-Path 'compose.deploy.yml')) {
    throw 'Run this script from the repository root with .env.deploy present'
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$target = Join-Path $BackupRoot $stamp
$remote = "/tmp/moodboard-$stamp.dump"
New-Item -Path $target -ItemType Directory -Force | Out-Null

$composeArgs = @('compose', '--env-file', '.env.deploy', '-f', 'compose.deploy.yml')
try {
    & docker @composeArgs exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$1"' sh $remote
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL backup failed' }

    & docker @composeArgs cp "db:$remote" (Join-Path $target 'database.dump')
    if ($LASTEXITCODE -ne 0) { throw 'Could not copy PostgreSQL backup to host' }

    & docker @composeArgs cp 'api:/srv/moodboard/storage' (Join-Path $target 'media')
    if ($LASTEXITCODE -ne 0) { throw 'Could not copy media to host' }

    Write-Output "Backup saved to $target"
}
finally {
    & docker @composeArgs exec -T db rm -f $remote | Out-Null
}

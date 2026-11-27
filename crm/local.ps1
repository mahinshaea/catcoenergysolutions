param([ValidateSet('start','stop','status','backup')][string]$Action='start')
$ErrorActionPreference='Stop'
$runtime=Join-Path $env:LOCALAPPDATA 'CatcoEnergyWorkspace'
$env:CATCO_ENV_FILE=Join-Path $runtime 'runtime.env'
if(!(Test-Path -LiteralPath $env:CATCO_ENV_FILE)){throw 'Configure runtime.env as described in README.md first.'}
$compose=@('compose','--env-file',$env:CATCO_ENV_FILE,'-f',(Join-Path $PSScriptRoot 'compose.yaml'))
switch($Action){
    start { & docker @compose up -d }
    stop { & docker @compose stop }
    status { & docker @compose ps }
    backup {
        $line=Get-Content -LiteralPath $env:CATCO_ENV_FILE | Where-Object {$_ -like 'CATCO_BACKUP_DIR=*'} | Select-Object -First 1
        $dest=if($env:CATCO_BACKUP_DIR){$env:CATCO_BACKUP_DIR}elseif($line -and $line.Length -gt 17){($line -split '=',2)[1]}else{Join-Path $runtime 'backups'}
        New-Item -Force -ItemType Directory $dest | Out-Null
        $stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
        foreach($database in 'catco','catco_automation'){
            $name="$database-$stamp.dump"
            & docker @compose exec -T db pg_dump -U catco -d $database -Fc -f "/tmp/$name"
            if($LASTEXITCODE -ne 0){throw "Backup failed for $database."}
            & docker @compose exec -T db pg_restore --list "/tmp/$name" | Out-Null
            if($LASTEXITCODE -ne 0){throw 'Archive verification failed.'}
            & docker @compose cp "db:/tmp/$name" (Join-Path $dest $name)
            if($LASTEXITCODE -ne 0){throw 'Could not copy backup.'}
            & docker @compose exec -T db rm "/tmp/$name"
            Write-Output (Join-Path $dest $name)
        }
    }
}
exit $LASTEXITCODE

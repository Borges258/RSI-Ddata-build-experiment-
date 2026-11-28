param(
    [ValidateSet('up','down','status','worker-database','worker-backend','worker-frontend')][string]$Action='up',
    [switch]$EnableLlm,
    [switch]$OpenBrowser
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$runtime=Join-Path $root 'runtime'
$stateFile=Join-Path $root 'run/processes.json'
$portFile=Join-Path $root 'run/ports.json'
$java=Join-Path $runtime 'java/bin/java.exe'
$node=Join-Path $runtime 'node/node.exe'
$db=Join-Path $runtime 'database'
$shell=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'

function Is-Listening([int]$Port) {
    $tcp=New-Object Net.Sockets.TcpClient
    try { return $tcp.ConnectAsync('127.0.0.1',$Port).Wait(300) -and $tcp.Connected }
    catch { return $false } finally { $tcp.Dispose() }
}
function Free-Port([int]$First) {
    for ($candidate=$First; $candidate -lt $First+100; $candidate++) {
        $listener=New-Object Net.Sockets.TcpListener ([Net.IPAddress]::Loopback),$candidate
        try { $listener.Start(); return $candidate } catch { } finally { $listener.Stop() }
    }
    throw "No free port near $First. Close unused local services."
}
function Restore-DependencyLinks {
    $manifest=Get-Content -LiteralPath "$root/dependency-links.json" -Raw | ConvertFrom-Json
    $prefix=[IO.Path]::GetFullPath($root).TrimEnd('\')+'\'
    $count=0
    foreach ($entry in $manifest) {
        $link=[IO.Path]::GetFullPath((Join-Path $root $entry.link))
        $target=[IO.Path]::GetFullPath((Join-Path $root $entry.target))
        if (-not $link.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -or -not $target.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid dependency link outside package.' }
        if (-not (Test-Path -LiteralPath $target)) { throw "Incomplete dependency package: $($entry.target)" }
        if (Test-Path -LiteralPath $link) {
            $item=Get-Item -LiteralPath $link -Force
            if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Dependency path already exists and is not a link: $($entry.link)" }
            $actual=[IO.Path]::GetFullPath([string]@($item.Target)[0])
            if ($actual.Equals($target,[StringComparison]::OrdinalIgnoreCase)) { continue }
            # Remove only the directory link itself, never its target or contents.
            [IO.Directory]::Delete($link)
        }
        $null=New-Item -ItemType Directory -Path (Split-Path -Parent $link) -Force
        $null=New-Item -ItemType Junction -Path $link -Target $target
        $count++
    }
    Write-Host "Dependencies ready ($count local links restored). No downloads or installations."
}
function Tracked-Process($Entry) {
    $process=Get-Process -Id $Entry.pid -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().Ticks.ToString() -eq $Entry.startTicks) { return $process }
    return $null
}
function Stop-Stack {
    if (-not (Test-Path -LiteralPath $stateFile)) { Write-Host 'No tracked running services.'; return }
    $state=Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
    $remaining=@()
    $items=@($state.processes)
    for ($index=$items.Count-1; $index -ge 0; $index--) {
        $entry=$items[$index]
        $process=Tracked-Process $entry
        if (-not $process) { continue }
        if ($entry.name -eq 'database') {
            $ports=Get-Content -LiteralPath $portFile -Raw | ConvertFrom-Json
            $null=Start-Process -FilePath "$db/bin/mysql.exe" -ArgumentList @('--no-defaults','--protocol=TCP','--host=127.0.0.1',"--port=$($ports.database)",'--user=root','--execute=SHUTDOWN') -WindowStyle Hidden -Wait -PassThru `
                -RedirectStandardOutput "$root/logs/database-stop.out.log" -RedirectStandardError "$root/logs/database-stop.err.log"
            $null=$process.WaitForExit(10000)
        }
        if (-not $process.HasExited) {
            & taskkill.exe /PID $entry.pid /T /F | Out-Null
            $null=$process.WaitForExit(10000)
        }
        if (-not $process.HasExited) { $remaining += $entry } else { Write-Host "Stopped $($entry.name)." }
    }
    if ($remaining.Count) {
        @{processes=$remaining} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $stateFile -Encoding UTF8
        throw 'Some services remain. Use the same Windows account as START, then run STOP again.'
    }
    Remove-Item -LiteralPath $stateFile
    Write-Host 'Stopped. Local database and logs retained.'
}
function Start-ServiceProcess([string]$Name) {
    $arguments=@('-NoProfile','-ExecutionPolicy','Bypass','-File',('"'+$PSCommandPath+'"'),'-Action',"worker-$Name")
    if ($EnableLlm -and $Name -eq 'backend') { $arguments += '-EnableLlm' }
    $process=Start-Process -FilePath $shell -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/logs/$Name.out.log" -RedirectStandardError "$root/logs/$Name.err.log"
    $script:entries += @{name=$Name;pid=$process.Id;startTicks=$process.StartTime.ToUniversalTime().Ticks.ToString()}
    @{processes=@($script:entries)} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $stateFile -Encoding UTF8
    return $process
}
function Wait-Ready($Process,[scriptblock]$Probe,[string]$Name) {
    $watch=[Diagnostics.Stopwatch]::StartNew()
    while ($watch.Elapsed.TotalSeconds -lt 180) {
        $Process.Refresh()
        if ($Process.HasExited) { throw "$Name exited. Open logs/$Name.err.log and logs/$Name.out.log." }
        try { if (& $Probe) { Write-Host "$Name ready."; return } } catch { }
        Start-Sleep -Milliseconds 700
    }
    throw "$Name timed out. Open logs/$Name.err.log and logs/$Name.out.log."
}

if ($Action.StartsWith('worker-')) {
    # Native frontend modules can reuse the C runtime DLLs shipped with this JRE.
    # Child compilers also resolve the bundled Node before any system installation.
    $env:PATH="$runtime/java/bin;$runtime/node;$env:PATH"
    $ports=Get-Content -LiteralPath $portFile -Raw | ConvertFrom-Json
    if ($Action -eq 'worker-database') {
        & "$db/bin/mysqld.exe" --no-defaults "--basedir=$db" "--datadir=$root/data/mysql" "--port=$($ports.database)" --bind-address=127.0.0.1 --console
    } elseif ($Action -eq 'worker-frontend') {
        $env:NEXT_PUBLIC_API_BASE_URL=''
        $env:NEXT_TELEMETRY_DISABLED='1'
        $env:NODE_ENV='development'
        Set-Location "$root/RSI/rsi-data-platform"
        & $node './node_modules/next/dist/bin/next' dev --hostname 127.0.0.1 --port $ports.frontend
    } else {
        # No inherited database or model configuration can select an external service accidentally.
        foreach ($name in @('SPRING_DATASOURCE_URL','SPRING_DATASOURCE_USERNAME','SPRING_DATASOURCE_PASSWORD','SPRING_DATASOURCE_DRUID_URL','SPRING_DATASOURCE_DRUID_USERNAME','SPRING_DATASOURCE_DRUID_PASSWORD','WHERE_PRIOR_BASE_URL','WHERE_PRIOR_API_KEY','WHERE_PRIOR_MODEL')) {
            [Environment]::SetEnvironmentVariable($name,$null,'Process')
        }
        $source=@{url="jdbc:mysql://127.0.0.1:$($ports.database)/rsi_base?useSSL=false&serverTimezone=UTC";username='root';password=''}
        $env:SPRING_APPLICATION_JSON=@{spring=@{datasource=@{url=$source.url;username='root';password='';druid=$source};cache=@{type='none'}};eureka=@{client=@{enabled=$false}}} | ConvertTo-Json -Depth 6 -Compress
        $env:WHERE_PRIOR_ALLOW_LLM=if ($EnableLlm) {'true'} else {'false'}
        if ($EnableLlm) {
            $values=@{}
            foreach ($line in Get-Content -LiteralPath "$root/.env") {
                $line=$line.Trim()
                if ($line -and -not $line.StartsWith('#') -and $line.Contains('=')) {
                    $parts=$line.Split('=',2); $values[$parts[0].Trim().ToLowerInvariant()]=$parts[1].Trim().Trim('"').Trim("'")
                }
            }
            $env:WHERE_PRIOR_BASE_URL=$values['base_url']; $env:WHERE_PRIOR_MODEL=$values['model']
            $env:WHERE_PRIOR_API_KEY=if ($values.ContainsKey('api_key')) {$values['api_key']} else {$values['apikey']}
            if (-not $env:WHERE_PRIOR_BASE_URL -or -not $env:WHERE_PRIOR_MODEL -or -not $env:WHERE_PRIOR_API_KEY) { throw 'Complete base_url, api_key and model in the package .env.' }
        }
        & $java '-Dfile.encoding=UTF-8' -jar "$root/backend/core-starter.jar" --spring.profiles.active=dev "--server.port=$($ports.backend)" --server.address=127.0.0.1
    }
    exit $LASTEXITCODE
}

switch ($Action) {
    'down' { Stop-Stack }
    'status' {
        if (Test-Path -LiteralPath $stateFile) {
            $state=Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
            foreach ($entry in $state.processes) { Write-Host "$($entry.name): running=$([bool](Tracked-Process $entry))" }
            if (Test-Path -LiteralPath "$root/OPEN-ME.txt") { Get-Content -LiteralPath "$root/OPEN-ME.txt" }
        } else { Write-Host 'Services are stopped. Double-click START.cmd.' }
    }
    'up' {
        foreach ($file in @($java,$node,"$db/bin/mysqld.exe","$db/bin/mysql.exe","$db/bin/mysql_install_db.exe","$root/backend/core-starter.jar","$root/RSI/rsi-data-platform/app/page.tsx","$root/RSI/rsi-data-visual/dist/index.js","$root/dependency-links.json")) {
            if (-not (Test-Path -LiteralPath $file)) { throw "Incomplete package: $file. Extract the entire ZIP first." }
        }
        if (Test-Path -LiteralPath $stateFile) { Write-Host 'A previous start is registered. Use STATUS.cmd or STOP.cmd, then retry.'; exit 1 }
        if ($EnableLlm -and -not (Test-Path -LiteralPath "$root/.env")) { throw 'Copy model.env.example to .env and fill your provider settings before START-LLM.cmd.' }
        if (Is-Listening 30845) { throw 'Backend port 30845 is occupied. Stop the other base instance first; the original frontend proxy uses this port.' }
        foreach ($folder in @('run','logs','data')) { $null=New-Item -ItemType Directory -Path "$root/$folder" -Force }
        Restore-DependencyLinks
        $ports=@{frontend=(Free-Port 3000);backend=30845;database=(Free-Port 40846)}
        $ports | ConvertTo-Json | Set-Content -LiteralPath $portFile -Encoding UTF8
        if (-not (Test-Path -LiteralPath "$root/data/mysql/mysql")) {
            if ((Test-Path -LiteralPath "$root/data/mysql") -and @(Get-ChildItem -LiteralPath "$root/data/mysql" -Force).Count) { throw 'Incomplete database initialization. Keep data/mysql for inspection; do not overwrite existing data.' }
            $install=Start-Process -FilePath "$db/bin/mysql_install_db.exe" -ArgumentList @(('"--datadir='+$root+'/data/mysql"'),"--port=$($ports.database)") -WindowStyle Hidden -Wait -PassThru `
                -RedirectStandardOutput "$root/logs/database-install.out.log" -RedirectStandardError "$root/logs/database-install.err.log"
            if ($install.ExitCode -ne 0) { throw 'Local database initialization failed. See logs/database-install.*.log; try extracting to an English-only writable path.' }
        }
        $script:entries=@()
        try {
            $database=Start-ServiceProcess 'database'
            Wait-Ready $database {Is-Listening $ports.database} 'database'
            & "$db/bin/mysql.exe" --no-defaults --protocol=TCP --host=127.0.0.1 "--port=$($ports.database)" --user=root '--execute=CREATE DATABASE IF NOT EXISTS rsi_base CHARACTER SET utf8mb4'
            if ($LASTEXITCODE -ne 0) { throw 'Local database setup failed. See logs/database.out.log.' }
            $backend=Start-ServiceProcess 'backend'
            Wait-Ready $backend {(Invoke-RestMethod -Uri "http://127.0.0.1:$($ports.backend)/api/where-prior/health" -TimeoutSec 3).status -eq 'READY'} 'backend'
            $frontend=Start-ServiceProcess 'frontend'
            Wait-Ready $frontend {
                $page=Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$($ports.frontend)/" -TimeoutSec 60
                $health=Invoke-RestMethod -Uri "http://127.0.0.1:$($ports.frontend)/dataTesting-core/api/where-prior/health" -TimeoutSec 5
                $page.StatusCode -eq 200 -and $health.status -eq 'READY'
            } 'frontend'
            # Transactional official flow also checks that the local datasource actually works.
            $canvas=@{id='portable-startup-check';elements=@();links=@();execution=@{flowId='@cn.edu.whu/FLOW_ADD_ABS';params=@{num1=-8;num2=3}}} | ConvertTo-Json -Depth 8 -Compress
            $body=@{flowId='@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN';params=@{structure=$canvas}} | ConvertTo-Json -Depth 5 -Compress
            $result=Invoke-RestMethod -Uri "http://127.0.0.1:$($ports.frontend)/dataTesting-core/api/engine/flow" -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 15
            if ($result.data.value.result -ne '5.0') { throw 'Official flow check failed; see logs/backend.out.log.' }
            $url="http://127.0.0.1:$($ports.frontend)"
            @("Open this address in your browser:",$url,"LLM enabled: $([bool]$EnableLlm)","Stop services: double-click STOP.cmd.") | Set-Content -LiteralPath "$root/OPEN-ME.txt" -Encoding UTF8
            @{ready=$true;url=$url;officialFlowResult='5.0';llmEnabled=[bool]$EnableLlm;ports=$ports;checkedAt=(Get-Date).ToString('o')} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$root/run/readiness.json" -Encoding UTF8
            Write-Host ''; Write-Host "SUCCESS. Open: $url" -ForegroundColor Green
            Write-Host 'Page + proxy + official backend + local database passed. No experiment started.'
            Write-Host 'Close this window freely. Use STOP.cmd to stop services.'
            if ($OpenBrowser) { Start-Process $url }
        } catch {
            $failure=$_
            if (Test-Path -LiteralPath $stateFile) { Stop-Stack }
            throw $failure
        }
    }
}

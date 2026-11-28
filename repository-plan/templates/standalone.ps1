param(
    [ValidateSet('up','down','status','unpack','worker-frontend','worker-backend','worker-database')]
    [string]$Action = 'up',
    [int]$Port = 0,
    [switch]$EnableLlm,
    [string]$EnvironmentFile
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$config = Get-Content -Raw -LiteralPath "$root/standalone.json" | ConvertFrom-Json
$stateRoot = "$root/.standalone"
$stateFile = "$stateRoot/processes.json"
$portsFile = "$stateRoot/ports.json"
$shell = "$env:SystemRoot/System32/WindowsPowerShell/v1.0/powershell.exe"
$java = "$stateRoot/java/bin/java.exe"
$node = "$stateRoot/node/node.exe"
$database = "$stateRoot/database"

function Listening([int]$Number) {
    $client = New-Object Net.Sockets.TcpClient
    try { return $client.ConnectAsync('127.0.0.1', $Number).Wait(300) -and $client.Connected }
    catch { return $false } finally { $client.Dispose() }
}
function Unpack-Bundles {
    $null = New-Item -ItemType Directory -Force -Path "$stateRoot/logs"
    foreach ($bundle in $config.bundles) {
        $file = Join-Path $root $bundle.file
        if (-not (Test-Path -LiteralPath $file)) { throw "Missing $($bundle.file). Download this repository's complete LFS objects first: git lfs pull" }
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant() -ne $bundle.sha256) {
            throw "Incomplete or changed $($bundle.file). Run git lfs pull; do not run an LFS pointer as a program."
        }
        if ([IO.Path]::GetExtension($file) -eq '.jar') { continue }
        $stamp = Join-Path $stateRoot ($bundle.id + '.ready')
        if (Test-Path -LiteralPath $stamp) {
            if ((Get-Content -Raw -LiteralPath $stamp).Trim() -ne $bundle.sha256) { throw "Bundle version changed: $($bundle.id). Preserve the old .standalone directory before starting a new version." }
            if (-not (Test-Path -LiteralPath (Join-Path $root $bundle.probe))) { throw "Incomplete extracted bundle: $($bundle.id). Preserve the partial .standalone directory before retrying." }
            continue
        }
        $tar = Get-Command tar.exe -ErrorAction SilentlyContinue
        if ($tar) {
            & $tar.Source -xf $file -C $root
            if ($LASTEXITCODE -ne 0) { throw "Could not extract $($bundle.file). Use a short writable path." }
        } else {
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            [IO.Compression.ZipFile]::ExtractToDirectory($file, $root)
        }
        if (-not (Test-Path -LiteralPath (Join-Path $root $bundle.probe))) { throw "Bundle probe missing: $($bundle.probe)" }
        Set-Content -LiteralPath $stamp -Value $bundle.sha256 -Encoding ASCII
    }
    if ($config.component -eq 'frontend') {
        $prefix = [IO.Path]::GetFullPath($root).TrimEnd('\') + '\'
        foreach ($entry in (Get-Content -Raw -LiteralPath "$root/dependency-links.json" | ConvertFrom-Json)) {
            $link = [IO.Path]::GetFullPath((Join-Path $root $entry.link))
            $target = [IO.Path]::GetFullPath((Join-Path $root $entry.target))
            if (-not $link.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) -or -not $target.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { throw 'Dependency link outside this repository.' }
            if (-not (Test-Path -LiteralPath $target)) { throw "Missing local dependency: $($entry.target)" }
            if (Test-Path -LiteralPath $link) {
                $item = Get-Item -Force -LiteralPath $link
                if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected ordinary directory: $($entry.link)" }
                $actual = [IO.Path]::GetFullPath([string]@($item.Target)[0])
                if (-not $actual.Equals($target, [StringComparison]::OrdinalIgnoreCase)) { throw "Dependency link points outside its expected local target: $($entry.link)" }
            } else {
                $null = New-Item -ItemType Directory -Force -Path (Split-Path -Parent $link)
                $null = New-Item -ItemType Junction -Path $link -Target $target
            }
        }
        if (-not (Test-Path -LiteralPath "$root/node_modules/next/dist/bin/next")) { throw 'Next dependency link was not restored.' }
    }
}
function Tracked($Entry) {
    $process = Get-Process -Id $Entry.pid -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().Ticks.ToString() -eq $Entry.startTicks) { return $process }
    return $null
}
function Stop-Component {
    if (-not (Test-Path -LiteralPath $stateFile)) { Write-Host 'No registered service.'; return }
    $state = Get-Content -Raw -LiteralPath $stateFile | ConvertFrom-Json
    $items = @($state.processes)
    $remaining = @()
    for ($i = $items.Count - 1; $i -ge 0; $i--) {
        $entry = $items[$i]
        $process = Tracked $entry
        if (-not $process) { continue }
        if ($entry.name -eq 'database') {
            $ports = Get-Content -Raw -LiteralPath $portsFile | ConvertFrom-Json
            & "$database/bin/mysql.exe" --no-defaults --protocol=TCP --host=127.0.0.1 "--port=$($ports.database)" --user=root --execute=SHUTDOWN 2>$null
            $null = $process.WaitForExit(10000)
        }
        if (-not $process.HasExited) {
            & taskkill.exe /PID $entry.pid /T /F | Out-Null
            $null = $process.WaitForExit(10000)
        }
        if (-not $process.HasExited) { $remaining += $entry }
    }
    if ($remaining.Count) {
        @{processes = $remaining} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $stateFile -Encoding UTF8
        throw 'Some registered processes remain. Run STOP again with the same Windows account.'
    }
    Remove-Item -LiteralPath $stateFile
    Write-Host 'Stopped. Local data and logs retained.'
}
function Start-Worker([string]$Name) {
    $arguments = @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + $PSCommandPath + '"'),'-Action',"worker-$Name")
    if ($EnableLlm -and $Name -eq 'backend') { $arguments += '-EnableLlm' }
    if ($EnvironmentFile -and $Name -eq 'backend') { $arguments += @('-EnvironmentFile',('"' + $EnvironmentFile + '"')) }
    $process = Start-Process -FilePath $shell -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$stateRoot/logs/$Name.out.log" -RedirectStandardError "$stateRoot/logs/$Name.err.log"
    $script:entries += @{name = $Name; pid = $process.Id; startTicks = $process.StartTime.ToUniversalTime().Ticks.ToString()}
    @{processes = @($script:entries)} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $stateFile -Encoding UTF8
    return $process
}
function Wait-Ready($Process, [scriptblock]$Probe, [string]$Name) {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    while ($watch.Elapsed.TotalSeconds -lt 180) {
        $Process.Refresh()
        if ($Process.HasExited) { throw "$Name exited. Inspect .standalone/logs/$Name.*.log" }
        try { if (& $Probe) { Write-Host "$Name ready."; return } } catch { }
        Start-Sleep -Milliseconds 500
    }
    throw "$Name timed out. Inspect .standalone/logs/$Name.*.log"
}

if ($Action.StartsWith('worker-')) {
    $ports = Get-Content -Raw -LiteralPath $portsFile | ConvertFrom-Json
    $env:PATH = "$stateRoot/node;$stateRoot/java/bin;$env:PATH"
    if ($Action -eq 'worker-frontend') {
        $env:NEXT_TELEMETRY_DISABLED = '1'
        $env:NEXT_PUBLIC_API_BASE_URL = ''
        $env:NODE_ENV = 'development'
        Set-Location $root
        & $node './node_modules/next/dist/bin/next' dev --hostname 127.0.0.1 --port $ports.service
    } elseif ($Action -eq 'worker-database') {
        & "$database/bin/mysqld.exe" --no-defaults "--basedir=$database" "--datadir=$stateRoot/data/mysql" "--port=$($ports.database)" --bind-address=127.0.0.1 --console
    } else {
        $source = @{url = "jdbc:mysql://127.0.0.1:$($ports.database)/rsi_standalone?useSSL=false&serverTimezone=UTC"; username = 'root'; password = ''}
        $env:SPRING_APPLICATION_JSON = @{spring = @{datasource = @{url = $source.url; username = 'root'; password = ''; druid = $source}; cache = @{type = 'none'}}; eureka = @{client = @{enabled = $false}}} | ConvertTo-Json -Depth 6 -Compress
        $env:WHERE_PRIOR_ALLOW_LLM = if ($EnableLlm) { 'true' } else { 'false' }
        if ($EnableLlm) {
            if (-not $EnvironmentFile) { $EnvironmentFile = "$root/.env" }
            $values = @{}
            foreach ($line in Get-Content -LiteralPath $EnvironmentFile) {
                $line = $line.Trim()
                if ($line -and -not $line.StartsWith('#') -and $line.Contains('=')) {
                    $parts = $line.Split('=',2)
                    $values[$parts[0].Trim().ToLowerInvariant()] = $parts[1].Trim().Trim('"').Trim("'")
                }
            }
            $env:WHERE_PRIOR_BASE_URL = $values['base_url']
            $env:WHERE_PRIOR_MODEL = $values['model']
            $env:WHERE_PRIOR_API_KEY = if ($values.ContainsKey('api_key')) { $values['api_key'] } else { $values['apikey'] }
            if (-not $env:WHERE_PRIOR_BASE_URL -or -not $env:WHERE_PRIOR_API_KEY -or -not $env:WHERE_PRIOR_MODEL) { throw 'Complete base_url, api_key and model in the backend .env.' }
        }
        & $java '-Dfile.encoding=UTF-8' -jar "$root/bundled/core-starter.jar" --spring.profiles.active=dev "--server.port=$($ports.service)" --server.address=127.0.0.1
    }
    exit $LASTEXITCODE
}

switch ($Action) {
    'unpack' { Unpack-Bundles; Write-Host 'Local bundles ready. No service or experiment started.' }
    'down' { Stop-Component }
    'status' {
        if (Test-Path -LiteralPath $stateFile) {
            $state = Get-Content -Raw -LiteralPath $stateFile | ConvertFrom-Json
            foreach ($entry in $state.processes) { Write-Host "$($entry.name): running=$([bool](Tracked $entry))" }
        } else { Write-Host 'Stopped.' }
    }
    'up' {
        Unpack-Bundles
        if (Test-Path -LiteralPath $stateFile) { throw 'Registered state exists. Run STOP.cmd or inspect STATUS.cmd before restarting.' }
        if (-not $Port) { $Port = if ($config.component -eq 'frontend') {3000} else {30845} }
        if ($Port -lt 1 -or $Port -gt 65535) { throw 'Port must be between 1 and 65535.' }
        if (Listening $Port) { throw "Port $Port is occupied. Use -Port or stop its owner." }
        $ports = @{service = $Port; database = 40846}
        if ($config.component -eq 'backend' -and (Listening $ports.database)) { throw 'Local database port 40846 is occupied. Stop the other local base instance first.' }
        if ($EnableLlm -and $config.component -eq 'backend') {
            if (-not $EnvironmentFile) { $EnvironmentFile = "$root/.env" }
            if (-not (Test-Path -LiteralPath $EnvironmentFile)) { throw 'Copy model.env.example to .env in this backend repository and fill the provider settings.' }
            $EnvironmentFile = (Resolve-Path -LiteralPath $EnvironmentFile).Path
        }
        $ports | ConvertTo-Json | Set-Content -LiteralPath $portsFile -Encoding UTF8
        $script:entries = @()
        try {
            if ($config.component -eq 'frontend') {
                $frontend = Start-Worker 'frontend'
                Wait-Ready $frontend { (Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port" -TimeoutSec 30).StatusCode -eq 200 } 'frontend'
            } else {
                $data = "$stateRoot/data/mysql"
                if (-not (Test-Path -LiteralPath "$data/mysql")) {
                    if ((Test-Path -LiteralPath $data) -and @(Get-ChildItem -LiteralPath $data -Force).Count) { throw 'Partial database initialization found; preserve it before retrying.' }
                    $null = New-Item -ItemType Directory -Force -Path "$stateRoot/data"
                    $install = Start-Process -FilePath "$database/bin/mysql_install_db.exe" -ArgumentList @(('"--datadir=' + $data + '"'),"--port=$($ports.database)") -WindowStyle Hidden -Wait -PassThru `
                        -RedirectStandardOutput "$stateRoot/logs/database-install.out.log" -RedirectStandardError "$stateRoot/logs/database-install.err.log"
                    if ($install.ExitCode -ne 0) { throw 'Database initialization failed. See .standalone/logs/database-install.*.log' }
                }
                $dbProcess = Start-Worker 'database'
                Wait-Ready $dbProcess { Listening $ports.database } 'database'
                & "$database/bin/mysql.exe" --no-defaults --protocol=TCP --host=127.0.0.1 "--port=$($ports.database)" --user=root '--execute=CREATE DATABASE IF NOT EXISTS rsi_standalone CHARACTER SET utf8mb4'
                if ($LASTEXITCODE -ne 0) { throw 'Could not initialize the local schema.' }
                $backend = Start-Worker 'backend'
                Wait-Ready $backend { (Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/where-prior/health" -TimeoutSec 3).status -eq 'READY' } 'backend'
            }
            Write-Host "SUCCESS: $($config.component) http://127.0.0.1:$Port"
            Write-Host 'Only this component was started. No experiment or model call was started.'
        } catch {
            $failure = $_
            if (Test-Path -LiteralPath $stateFile) { Stop-Component }
            throw $failure
        }
    }
}

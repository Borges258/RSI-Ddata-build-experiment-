Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Find-ReproTool([string]$Override, [string[]]$Candidates, [string]$Command) {
    if ($Override) {
        if (-not (Test-Path -LiteralPath $Override)) { throw "Missing configured tool: $Override" }
        return (Resolve-Path -LiteralPath $Override).Path
    }
    foreach ($candidate in $Candidates) {
        if (Test-Path -LiteralPath $candidate) { return (Resolve-Path -LiteralPath $candidate).Path }
    }
    if ($Command) {
        $found = Get-Command $Command -ErrorAction SilentlyContinue
        if ($found) { return $found.Source }
    }
    return $null
}

function Get-ReproConfig {
    $root = Split-Path -Parent $PSScriptRoot
    $cache = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.cache/codex-runtimes/codex-primary-runtime/dependencies'
    $node = Find-ReproTool $env:REPRO_NODE @("$root/RSI/rsi-data-platform/.standalone/node/node.exe", 'C:/Program Files/nodejs/node.exe', "$cache/node/bin/node.exe") 'node'
    $python = Find-ReproTool $env:REPRO_PYTHON @("$cache/python/python.exe") 'python'
    $java = Find-ReproTool $env:REPRO_JAVA @("$root/RSI/rsi-data-spring-boot/.standalone/java/bin/java.exe", "$root/tools/jdk8/bin/java.exe") 'java'
    $playwright = if ($env:REPRO_PLAYWRIGHT) { $env:REPRO_PLAYWRIGHT } else { "$PSScriptRoot/.runtime/browser/node_modules/playwright" }
    $edge = Find-ReproTool $env:REPRO_BROWSER @('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe') ''
    $maria = if ($env:REPRO_MARIADB) { $env:REPRO_MARIADB } else { "$root/audit/2026-11-28/merge/local-db/bin" }
    return [pscustomobject]@{
        Root = $root; Node = $node; Python = $python; Java = $java
        Playwright = $playwright; Browser = $edge; Maria = $maria
        Shell = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
        Backend = "$root/RSI/rsi-data-spring-boot"; Platform = "$root/RSI/rsi-data-platform"
        Runtime = "$PSScriptRoot/.runtime"; EnvFile = "$root/.env"
    }
}

function Assert-ReproFiles($config) {
    if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use PowerShell 7 (pwsh); see reproduce/README.md.' }
    if (-not $config.Node -or -not $config.Python -or -not $config.Java -or -not $config.Browser) {
        throw 'Node, Python, Java 8 or Edge missing. See reproduce/README.md and REPRO_* overrides.'
    }
    foreach ($path in @(
        "$($config.Playwright)/package.json", "$($config.Maria)/bin/mysqld.exe",
        "$($config.Maria)/bin/mysql.exe", "$($config.Maria)/bin/mysql_install_db.exe",
        "$($config.Backend)/core-starter/target/core-starter-1.0.0-executable.jar",
        "$($config.Platform)/node_modules/next/dist/bin/next",
        "$($config.Platform)/node_modules/typescript/package.json",
        "$($config.Platform)/node_modules/@horsecoder/flow/package.json",
        "$($config.Platform)/node_modules/@horsecoder/visual-core/dist/index.js",
        "$($config.Root)/RSI/rsi-data-visual/dist/index.js"
    )) {
        if (-not (Test-Path -LiteralPath $path)) { throw "Required dependency missing: $path (see reproduce/README.md)" }
    }
    & $config.Python -B -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
    if ($LASTEXITCODE -ne 0) { throw 'Python version check failed' }
    $javaVersion = (& $config.Java -version 2>&1 | Out-String)
    if ($javaVersion -notmatch 'version "1\.8\.') { throw 'The backend requires Java 8; set REPRO_JAVA.' }
    & $config.Node -e 'const [major,minor]=process.versions.node.split(".").map(Number);if(major<20||(major===20&&minor<9))process.exit(1)'
    if ($LASTEXITCODE -ne 0) { throw 'Use the verified Node 24 runtime (Next requires Node 20.9+).' }
}

function Test-ReproPort([int]$Port) {
    $client = [Net.Sockets.TcpClient]::new()
    try { return $client.ConnectAsync('127.0.0.1', $Port).Wait(500) -and $client.Connected }
    catch { return $false }
    finally { $client.Dispose() }
}

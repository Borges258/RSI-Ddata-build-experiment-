param(
    [ValidateSet('up','down','status','unpack')][string]$Action='up',
    [switch]$EnableLlm
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$shell="$env:SystemRoot/System32/WindowsPowerShell/v1.0/powershell.exe"
$backend=Join-Path $root 'RSI/rsi-data-spring-boot'
$frontend=Join-Path $root 'RSI/rsi-data-platform'
function Component([string]$Directory,[string]$Operation,[switch]$Model) {
    $options=@('-NoProfile','-ExecutionPolicy','Bypass','-File',"$Directory/standalone.ps1",'-Action',$Operation)
    if ($Model) { $options+=@('-EnableLlm','-EnvironmentFile',"$root/.env") }
    & $shell @options
    if ($LASTEXITCODE -ne 0) { throw "$Operation failed: $Directory" }
}
switch ($Action) {
    'down' {
        Component $frontend 'down'
        Component $backend 'down'
    }
    'status' {
        Component $backend 'status'
        Component $frontend 'status'
    }
    'unpack' {
        Component $backend 'unpack'
        Component $frontend 'unpack'
        # The unchanged experiment runner fingerprints the exact running JAR here.
        $jar="$backend/core-starter/target/core-starter-1.0.0-executable.jar"
        if (Test-Path -LiteralPath $jar) {
            if ((Get-FileHash -LiteralPath $jar).Hash -ne (Get-FileHash -LiteralPath "$backend/bundled/core-starter.jar").Hash) {
                throw 'Preserve the existing target JAR before using the bundled release; its hash differs.'
            }
        } else {
            $null=New-Item -ItemType Directory -Force -Path (Split-Path -Parent $jar)
            Copy-Item -LiteralPath "$backend/bundled/core-starter.jar" -Destination $jar
        }
    }
    'up' {
        if ($EnableLlm -and -not (Test-Path -LiteralPath "$root/.env")) { throw 'Copy reproduce/model.env.example to root .env and fill your model settings first. See Requirement.md.' }
        & $PSCommandPath -Action unpack
        Component $backend 'up' -Model:$EnableLlm
        try { Component $frontend 'up' }
        catch {
            $failure=$_
            Component $backend 'down'
            throw $failure
        }
        $health=Invoke-RestMethod -Uri 'http://127.0.0.1:3000/dataTesting-core/api/where-prior/health' -TimeoutSec 15
        if ($health.status -ne 'READY') { throw 'Frontend proxy health failed. Inspect component logs.' }
        Write-Host 'READY: http://127.0.0.1:3000'
        Write-Host 'Services are ready. Click Run to execute ten WHERE examples. No experiment has been started.'
    }
}

# Optional source rebuild using the preserved private Maven cache; does not start services or experiments.
. "$PSScriptRoot/common.ps1"
$config = Get-ReproConfig
$maven = Find-ReproTool $env:REPRO_MAVEN @("$($config.Root)/归档/tools/apache-maven-3.9.9/bin/mvn.cmd") 'mvn'
if (-not $maven -or -not $config.Java) { throw 'Maven 3.9.9 and Java 8 are required.' }
$env:JAVA_HOME = Split-Path -Parent (Split-Path -Parent $config.Java)
$env:PATH = "$env:JAVA_HOME/bin;$env:PATH"
$null = New-Item -ItemType Directory -Force -Path $config.Runtime
$settings = "$($config.Runtime)/maven-offline-settings.xml"
$repository = [Security.SecurityElement]::Escape((Join-Path $config.Root '.m2/repository').Replace('\', '/'))
$template = Get-Content -Raw -LiteralPath "$($config.Root)/audit/2026-11-28/merge/maven-offline-settings.xml"
$template = $template -replace '<localRepository>.*?</localRepository>', "<localRepository>$repository</localRepository>"
Set-Content -LiteralPath $settings -Value $template -Encoding utf8
Push-Location $config.Backend
try {
    & $maven -o -s $settings clean verify
    if ($LASTEXITCODE -ne 0) { throw 'Offline reactor build failed. Preserve the cache or obtain authorized private repository access; see README.' }
} finally { Pop-Location }

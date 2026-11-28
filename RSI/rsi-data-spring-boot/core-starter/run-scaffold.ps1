param([Alias('Profile')][ValidateSet('dev')][string]$SpringProfile='dev', [int]$Port=30845, [string]$EnvironmentFile, [switch]$EnableLlm)
& (Join-Path (Split-Path -Parent $PSScriptRoot) 'standalone.ps1') -Action up -Port $Port -EnvironmentFile $EnvironmentFile -EnableLlm:$EnableLlm

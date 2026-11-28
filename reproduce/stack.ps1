param([ValidateSet('up','down','status','check')][string]$Action='check',[switch]$EnableLlm)
$ErrorActionPreference='Stop'
$operation=if ($Action -eq 'check') {'unpack'} else {$Action}
& (Join-Path (Split-Path -Parent $PSScriptRoot) 'project.ps1') -Action $operation -EnableLlm:$EnableLlm

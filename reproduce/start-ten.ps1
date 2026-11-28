Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# Services start here; the browser Run button is the only experiment start action.
& "$PSScriptRoot/stack.ps1" -Action up -EnableLlm
Write-Host 'Open the original page and click Run to start the ten prepared WHERE examples.'
Start-Process 'http://127.0.0.1:3000'

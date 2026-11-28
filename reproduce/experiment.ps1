param(
    [Parameter(Mandatory)][string]$RunId,
    [ValidateSet('formal', 'return')][string]$Cohort = 'formal',
    [switch]$Execute,
    [ValidateSet('E0', 'E1', 'E2', 'E3')][string[]]$Arms,
    [int]$Limit = 0,
    [ValidateRange(1, 4)][int]$Concurrency = 2,
    [string]$Model = 'gpt-5.6-sol',
    [string]$PlatformUrl = 'http://127.0.0.1:3000',
    [switch]$RetryInflight
)
. "$PSScriptRoot/common.ps1"
$config = Get-ReproConfig
if (-not $config.Python -or -not $config.Node) { throw 'Python 3.11+ and Node are required. See reproduce/README.md.' }
$options = @('-B', "$($config.Backend)/scripts/run-where-experiment.py", $Cohort,
    '--run-id', $RunId, '--node', $config.Node, '--model', $Model,
    '--platform-url', $PlatformUrl, '--concurrency', $Concurrency.ToString())
if ($Arms) { $options += '--arms'; $options += $Arms }
if ($PSBoundParameters.ContainsKey('Limit')) {
    if ($Limit -lt 1) { throw 'Limit must be positive when specified.' }
    $options += @('--limit', $Limit.ToString())
}
if ($RetryInflight) { $options += '--retry-inflight' }
if ($Execute) {
    if (-not $config.Browser -or -not (Test-Path -LiteralPath "$($config.Playwright)/package.json")) {
        throw 'Configure an installed Edge/Chromium and Playwright using REPRO_BROWSER/REPRO_PLAYWRIGHT.'
    }
    $options += @('--playwright-module', $config.Playwright, '--browser-executable', $config.Browser, '--execute')
    Write-Host 'Explicit execution selected. Live arms use the real browser frontend and official backend.'
} else { Write-Host 'Offline preflight only: no services, browser, model calls or result writes.' }
& $config.Python @options
exit $LASTEXITCODE

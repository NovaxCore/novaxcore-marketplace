[CmdletBinding(DefaultParameterSetName = 'Preview')]
param(
    [Parameter(ParameterSetName = 'Preview')][switch]$Check,
    [Parameter(Mandatory, ParameterSetName = 'Publish')][ValidatePattern('^[0-9a-f]{16}$')][string]$Push,
    [ValidateRange(1, 2147483647)][int]$PR,
    [string]$Repo = (Get-Location).Path,
    [string]$Config
)

$ErrorActionPreference = 'Stop'
$arguments = @('-B', (Join-Path $PSScriptRoot 'sync_pr_stack.py'), '--repo', $Repo)
if ($Config) { $arguments += @('--config', $Config) }
if ($PR) { $arguments += @('--pr', "$PR") }
if ($Push) { $arguments += @('--push', $Push) } else { $arguments += '--check' }

if (Get-Command python -CommandType Application -ErrorAction SilentlyContinue) {
    & python @arguments
} else {
    & python3 @arguments
}
exit $LASTEXITCODE

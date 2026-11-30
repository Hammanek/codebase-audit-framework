[CmdletBinding()]
param(
    [switch]$Apply,
    [switch]$WhatIf,
    [switch]$Uninstall,
    [string]$ConfigRoot = (Join-Path $env:USERPROFILE '.config\opencode'),
    [int]$TestFailureAfterWrites = -1,
    [ValidateSet('FileCommit', 'AfterFiles', 'StateCommit')]
    [string]$TestFailurePhase = 'FileCommit',
    [switch]$TestModifyAgentsAfterPlan,
    [switch]$TestModifyAgentsDuringLockedRead,
    [switch]$TestContinueAfterLockedReadWrite,
    [switch]$TestModifyPayloadDuringDelete,
    [switch]$TestModifyStateAfterPlan,
    [switch]$TestModifyBaselineAfterPlan,
    [switch]$TestModifyRollbackCreateDuringDelete,
    [switch]$TestCreateUnexpectedDirectoryAfterPlan,
    [switch]$TestFailRollback,
    [switch]$TestCreateReparseAfterPlan,
    [string]$TestRoot = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$engine = Join-Path $PSScriptRoot 'install_opencode.py'
$arguments = @($engine)
if ($Apply) { $arguments += '--apply' }
if ($WhatIf) { $arguments += '--what-if' }
if ($Uninstall) { $arguments += '--uninstall' }
$arguments += @('--config-root', $ConfigRoot)
if ($TestFailureAfterWrites -ge 0) {
    $arguments += @('--test-failure-after-writes', $TestFailureAfterWrites.ToString())
}
$arguments += @('--test-failure-phase', $TestFailurePhase)
if ($TestModifyAgentsAfterPlan) { $arguments += '--test-modify-agents-after-plan' }
if ($TestModifyAgentsDuringLockedRead) { $arguments += '--test-modify-agents-during-locked-read' }
if ($TestContinueAfterLockedReadWrite) { $arguments += '--test-continue-after-locked-read-write' }
if ($TestModifyPayloadDuringDelete) { $arguments += '--test-modify-payload-during-delete' }
if ($TestModifyStateAfterPlan) { $arguments += '--test-modify-state-after-plan' }
if ($TestModifyBaselineAfterPlan) { $arguments += '--test-modify-baseline-after-plan' }
if ($TestModifyRollbackCreateDuringDelete) { $arguments += '--test-modify-rollback-create-during-delete' }
if ($TestCreateUnexpectedDirectoryAfterPlan) { $arguments += '--test-create-unexpected-directory-after-plan' }
if ($TestFailRollback) { $arguments += '--test-fail-rollback' }
if ($TestCreateReparseAfterPlan) { $arguments += '--test-create-reparse-after-plan' }
if ($TestRoot) { $arguments += @('--test-root', $TestRoot) }

try {
    & python -B @arguments
    exit $LASTEXITCODE
}
catch {
    [Console]::Error.WriteLine("Installer engine could not start: $($_.Exception.Message)")
    exit 2
}

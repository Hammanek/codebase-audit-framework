Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script:RepositoryRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$script:TestParent = Join-Path ([IO.Path]::GetTempPath()) 'opencode'
$script:Passed = 0
$script:Failed = 0
$script:Skipped = 0

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw "ASSERT: $Message" }
}

function Read-Hash {
    param([string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToUpperInvariant()
}

function New-TestSandbox {
    $name = 'caf-installer-test-' + [guid]::NewGuid().ToString('N') + ' space-' + [char]0x11b
    $testRoot = Join-Path $script:TestParent $name
    New-Item -ItemType Directory -Path $testRoot -Force | Out-Null
    $configRoot = Join-Path $testRoot 'config space'
    $sourceRoot = Join-Path $testRoot 'source space'
    foreach ($directory in @(
        '.opencode/skills', 'rules', 'scripts', 'tests'
    )) {
        New-Item -ItemType Directory -Path (Join-Path $sourceRoot $directory) -Force | Out-Null
    }

    Copy-Item -LiteralPath (Join-Path $script:RepositoryRoot '.opencode/skills/codebase-audit') -Destination (Join-Path $sourceRoot '.opencode/skills/codebase-audit') -Recurse
    Copy-Item -LiteralPath (Join-Path $script:RepositoryRoot 'rules/00_global_rules.md') -Destination (Join-Path $sourceRoot 'rules/00_global_rules.md')
    Copy-Item -LiteralPath (Join-Path $script:RepositoryRoot 'rules/01_core_protocol.md') -Destination (Join-Path $sourceRoot 'rules/01_core_protocol.md')
    Copy-Item -LiteralPath (Join-Path $script:RepositoryRoot 'rules/02_universal_rules.md') -Destination (Join-Path $sourceRoot 'rules/02_universal_rules.md')
    foreach ($file in @('AGENTS.md', 'README.md', 'opencode.json', 'framework.json')) {
        Copy-Item -LiteralPath (Join-Path $script:RepositoryRoot $file) -Destination (Join-Path $sourceRoot $file)
    }
    $installer = Join-Path $script:RepositoryRoot 'scripts/install-opencode.ps1'
    Assert-True (Test-Path -LiteralPath $installer -PathType Leaf) "Installer does not exist: $installer"
    Copy-Item -LiteralPath $installer -Destination (Join-Path $sourceRoot 'scripts/install-opencode.ps1')
    $engine = Join-Path $script:RepositoryRoot 'scripts/install_opencode.py'
    Assert-True (Test-Path -LiteralPath $engine -PathType Leaf) "Installer engine does not exist: $engine"
    Copy-Item -LiteralPath $engine -Destination (Join-Path $sourceRoot 'scripts/install_opencode.py')
    foreach ($file in @('__init__.py', 'framework_support.py', 'write_framework_manifest.py')) {
        Copy-Item -LiteralPath (Join-Path $script:RepositoryRoot "tests/$file") -Destination (Join-Path $sourceRoot "tests/$file")
    }
    return @{
        TestRoot = $testRoot
        ConfigRoot = $configRoot
        SourceRoot = $sourceRoot
        Installer = Join-Path $sourceRoot 'scripts/install-opencode.ps1'
    }
}

function Invoke-Installer {
    param($Sandbox, [string[]]$Arguments)
    # Native expected-error streams must become data; ExitCode is asserted by each test.
    $ErrorActionPreference = 'Continue'
    $allArguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $Sandbox.Installer) + $Arguments
    $lines = @(& powershell.exe @allArguments 2>&1 | ForEach-Object { "$_" })
    $exitCode = $LASTEXITCODE
    return @{ ExitCode = $exitCode; Output = ($lines -join "`n") }
}

function Assert-NoFileChanges {
    param($Sandbox, [byte[]]$AgentsBefore, [string]$ConfigHashBefore)
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $Sandbox.ConfigRoot '.codebase-audit-framework'))) 'Preview created managed state'
    if ($null -ne $ConfigHashBefore) {
        Assert-True ((Read-Hash (Join-Path $Sandbox.ConfigRoot 'opencode.jsonc')) -eq $ConfigHashBefore) 'Unrelated JSONC changed'
    }
    if ($null -ne $AgentsBefore) {
        $current = [IO.File]::ReadAllBytes((Join-Path $Sandbox.ConfigRoot 'AGENTS.md'))
        Assert-True ([Convert]::ToBase64String($current) -eq [Convert]::ToBase64String($AgentsBefore)) 'Unrelated AGENTS changed'
    }
}

function Remove-TestSandbox {
    param($TestRoot)
    $full = [IO.Path]::GetFullPath($TestRoot)
    $expectedParent = [IO.Path]::GetFullPath($script:TestParent).TrimEnd('\') + '\'
    Assert-True ($full.StartsWith($expectedParent, [StringComparison]::OrdinalIgnoreCase)) 'Refusing sandbox cleanup outside approved parent'
    $leaf = Split-Path -Leaf $full
    Assert-True ($leaf.StartsWith('caf-installer-test-', [StringComparison]::Ordinal)) 'Refusing cleanup outside owned test prefix'
    if (Test-Path -LiteralPath $full) { Remove-Item -LiteralPath $full -Recurse -Force }
}

function Invoke-Test {
    param([string]$Name, [scriptblock]$Body)
    try {
        & $Body
        $script:Passed++
        Write-Output "[PASS] $Name"
    }
    catch {
        if ($_.Exception.Message.StartsWith('__SKIP__')) {
            $script:Skipped++
            Write-Output "[SKIP] $Name :: $($_.Exception.Message.Substring(8))"
        }
        else {
            $script:Failed++
            Write-Output "[FAIL] $Name :: $($_.Exception.Message)"
            Write-Output "  at $($_.InvocationInfo.PositionMessage)"
        }
    }
}

Invoke-Test 'Default and WhatIf remain side-effect free' {
    $s = New-TestSandbox
    try {
        $null = New-Item -ItemType Directory -Path $s.ConfigRoot -Force
        $agentsBefore = [Text.Encoding]::UTF8.GetBytes("User text without final newline")
        [IO.File]::WriteAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'), $agentsBefore)
        $jsonc = [Text.Encoding]::UTF8.GetBytes('// user comment' + "`r`n" + '{"model":"KEEP-SENTINEL", "custom": false}')
        [IO.File]::WriteAllBytes((Join-Path $s.ConfigRoot 'opencode.jsonc'), $jsonc)
        $configHashBefore = Read-Hash (Join-Path $s.ConfigRoot 'opencode.jsonc')

        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot)
        Assert-True ($result.ExitCode -eq 0) "Default preview failed: $($result.Output)"
        Assert-True ($result.Output.Contains('PREVIEW')) 'Preview mode not identified'
        Assert-True ($result.Output.Contains('AGENTS.md')) 'Preview did not include managed AGENTS action'
        Assert-True (-not (Test-Path -LiteralPath (Join-Path $s.ConfigRoot 'skills'))) 'Preview created skills directory'
        Assert-NoFileChanges $s $agentsBefore $configHashBefore

        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-WhatIf')
        Assert-True ($result.ExitCode -eq 0) "WhatIf failed: $($result.Output)"
        Assert-NoFileChanges $s $agentsBefore $configHashBefore
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Uninstall')
        Assert-True ($result.ExitCode -eq 0) "Uninstall preview failed: $($result.Output)"
        Assert-NoFileChanges $s $agentsBefore $configHashBefore

        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply', '-WhatIf')
        Assert-True ($result.ExitCode -ne 0) 'Apply and WhatIf were accepted together'
        Assert-True ($result.Output.Contains('cannot be combined')) 'Conflicting flags did not provide exact diagnostic'
        Assert-NoFileChanges $s $agentsBefore $configHashBefore
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Unmanaged skill collision and invalid source abort before mutation' {
    $s = New-TestSandbox
    try {
        New-Item -ItemType Directory -Path (Join-Path $s.ConfigRoot 'skills/codebase-audit') -Force | Out-Null
        [IO.File]::WriteAllText((Join-Path $s.ConfigRoot 'skills/codebase-audit/UserFile.txt'), 'keep')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Unmanaged same-name skill was adopted'
        Assert-True ($result.Output.Contains('unmanaged')) 'Collision diagnostic missing'
        Assert-True ([IO.File]::ReadAllText((Join-Path $s.ConfigRoot 'skills/codebase-audit/UserFile.txt')) -eq 'keep') 'Unmanaged target was removed'
        Assert-True (-not (Test-Path -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework'))) 'Collision created state or backups'

        [IO.File]::WriteAllText((Join-Path $s.SourceRoot 'framework.json'), '{invalid')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Invalid source manifest accepted'
        Assert-True (-not (Test-Path -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework'))) 'Invalid source created state'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

function Write-UnrelatedConfig {
    param($Sandbox, [byte[]]$Agents)
    $null = New-Item -ItemType Directory -Path $Sandbox.ConfigRoot -Force
    if ($null -eq $Agents) { $Agents = [Text.Encoding]::UTF8.GetBytes('User-owned baseline without final newline') }
    [IO.File]::WriteAllBytes((Join-Path $Sandbox.ConfigRoot 'AGENTS.md'), $Agents)
    $jsoncBytes = [Text.Encoding]::UTF8.GetPreamble() + [Text.Encoding]::UTF8.GetBytes('// KEEP-COMMENT' + "`r`n" + '{"model":"KEEP-SENTINEL", "mcp":{"custom":true}}')
    [IO.File]::WriteAllBytes((Join-Path $Sandbox.ConfigRoot 'opencode.jsonc'), $jsoncBytes)
    [IO.File]::WriteAllBytes((Join-Path $Sandbox.ConfigRoot 'opencode.json'), [Text.Encoding]::UTF8.GetBytes('{"unrelated":42}'))
}

function Read-State {
    param($Sandbox)
    return Get-Content -LiteralPath (Join-Path $Sandbox.ConfigRoot '.codebase-audit-framework/state.json') -Raw -Encoding UTF8 | ConvertFrom-Json
}

function Test-PayloadMatches {
    param($Sandbox)
    $manifest = Get-Content -LiteralPath (Join-Path $Sandbox.SourceRoot 'framework.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $prefix = '.opencode/skills/codebase-audit/'
    $expected = @{}
    foreach ($entry in $manifest.files.psobject.Properties) {
        $relative = $entry.Name.Substring($prefix.Length)
        $path = Join-Path $Sandbox.ConfigRoot ('skills/codebase-audit/' + $relative)
        Assert-True (Test-Path -LiteralPath $path -PathType Leaf) "Missing payload: $relative"
        Assert-True ((Read-Hash $path) -eq $entry.Value.ToUpperInvariant()) "Payload hash mismatch: $relative"
        $expected[$relative] = $true
    }
    $installed = @(Get-ChildItem -LiteralPath (Join-Path $Sandbox.ConfigRoot 'skills/codebase-audit') -Recurse -File)
    Assert-True ($installed.Count -eq $expected.Count) "Unexpected extra or missing payload files: $($installed.Count) vs $($expected.Count)"
}

function Test-AgentsBlock {
    param($Sandbox, [byte[]]$Baseline)
    $path = Join-Path $Sandbox.ConfigRoot 'AGENTS.md'
    $bytes = [IO.File]::ReadAllBytes($path)
    Assert-True ($bytes.Length -ge $Baseline.Length) 'AGENTS is shorter than unmanaged baseline'
    $actualPrefix = New-Object byte[] $Baseline.Length
    [Buffer]::BlockCopy($bytes, 0, $actualPrefix, 0, $Baseline.Length)
    Assert-True ([Convert]::ToBase64String($actualPrefix) -eq [Convert]::ToBase64String($Baseline)) 'Unmanaged AGENTS prefix changed'
    $text = [Text.Encoding]::UTF8.GetString($bytes)
    Assert-True (([regex]::Matches($text, 'codebase-audit-framework:begin ')).Count -eq 1) 'Managed begin marker count is not one'
    Assert-True (([regex]::Matches($text, 'codebase-audit-framework:end')).Count -eq 1) 'Managed end marker count is not one'
    Assert-True ($text.Contains('Framework revision: 2.0.0')) 'Revision marker missing'
    Assert-True ($text.Contains('@codebase-audit')) 'Skill invocation missing'
    foreach ($rule in @('00_global_rules.md', '01_core_protocol.md', '02_universal_rules.md')) {
        Assert-True ($text.Contains("Managed source: rules/$rule")) "Rule not embedded: $rule"
    }
}

function Test-NoDirectory {
    param($Path)
    Assert-True (-not (Test-Path -LiteralPath $Path)) "Unexpected directory: $Path"
}

Invoke-Test 'Fresh Apply, idempotent replay, uninstall preview and fresh reinstall' {
    $s = New-TestSandbox
    try {
        Write-UnrelatedConfig $s ([Text.Encoding]::UTF8.GetBytes('Unrelated original AGENTS text without final newline'))
        $agentsBaseline = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))
        $jsoncBefore = Read-Hash (Join-Path $s.ConfigRoot 'opencode.jsonc')
        $jsonBefore = Read-Hash (Join-Path $s.ConfigRoot 'opencode.json')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -eq 0) "Fresh apply failed: $($result.Output)"
        Test-PayloadMatches $s
        Test-AgentsBlock $s $agentsBaseline
        Assert-True ((Read-State $s).status -eq 'INSTALLED') 'State not committed'
        $agentsAfter = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))
        $stateHash = Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')
        $backups = @(Get-ChildItem -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework/backups') -Directory)
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -eq 0) "Idempotent replay failed: $($result.Output)"
        Assert-True ($result.Output.Contains('No managed') -or $result.Output.Contains('unchanged')) 'No-op was not recognized'
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))) -eq [Convert]::ToBase64String($agentsAfter)) 'Replay changed AGENTS'
        Assert-True ((Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')) -eq $stateHash) 'Replay rewrote state'
        $afterBackups = @(Get-ChildItem -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework/backups') -Directory)
        Assert-True ($afterBackups.Count -eq $backups.Count) 'Replay created a backup transaction'

        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Uninstall')
        Assert-True ($result.ExitCode -eq 0) "Uninstall preview failed: $($result.Output)"
        Test-PayloadMatches $s
        Assert-True ((Read-State $s).status -eq 'INSTALLED') 'Preview uninstalled state'
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Uninstall', '-Apply')
        Assert-True ($result.ExitCode -eq 0) "Apply uninstall failed: $($result.Output)"
        Assert-True ((Read-State $s).status -eq 'UNINSTALLED') 'Uninstall state not recorded'
        Assert-True (Test-Path -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework/backups')) 'Backups were not retained'
        Test-NoDirectory (Join-Path $s.ConfigRoot 'skills/codebase-audit')
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))) -eq [Convert]::ToBase64String($agentsBaseline)) 'Uninstall did not restore exact baseline bytes'
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -eq 0) "Fresh reinstall failed: $($result.Output)"
        Test-PayloadMatches $s
        Test-AgentsBlock $s $agentsBaseline
        Assert-True ((Read-State $s).status -eq 'INSTALLED') 'Fresh reinstall did not return to installed state'
        Assert-True ((Read-Hash (Join-Path $s.ConfigRoot 'opencode.jsonc')) -eq $jsoncBefore) 'JSONC sentinel changed'
        Assert-True ((Read-Hash (Join-Path $s.ConfigRoot 'opencode.json')) -eq $jsonBefore) 'JSON sentinel changed'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'BOM, CRLF, LF and no-final-newline baselines round trip exactly' {
    $encodings = @(
        @{ Name = 'crlf'; Bytes = [Text.Encoding]::UTF8.GetBytes("alpha`r`nbeta`r`n") },
        @{ Name = 'lf'; Bytes = [Text.Encoding]::UTF8.GetBytes("alpha`nbeta`n") },
        @{ Name = 'bom-no-newline'; Bytes = ([Text.Encoding]::UTF8.GetPreamble() + [Text.Encoding]::UTF8.GetBytes('user-no-ending-newline')) }
    )
    foreach ($case in $encodings) {
        $s = New-TestSandbox
        try {
            Write-UnrelatedConfig $s $case.Bytes
            $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
            Assert-True ($result.ExitCode -eq 0) "Apply $($case.Name) failed: $($result.Output)"
            Test-AgentsBlock $s $case.Bytes
            $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
            Assert-True ($result.ExitCode -eq 0) "Replay $($case.Name) failed: $($result.Output)"
            Test-AgentsBlock $s $case.Bytes
            $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Uninstall', '-Apply')
            Assert-True ($result.ExitCode -eq 0) "Uninstall $($case.Name) failed: $($result.Output)"
            Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))) -eq [Convert]::ToBase64String($case.Bytes)) "Round-trip changed $($case.Name) baseline"
        }
        finally { Remove-TestSandbox $s.TestRoot }
    }
}

function Complete-FreshFixture {
    param($Sandbox)
    $baseline = [Text.Encoding]::UTF8.GetBytes('Test-owned baseline without final newline')
    Write-UnrelatedConfig $Sandbox $baseline
    $result = Invoke-Installer $Sandbox @('-ConfigRoot', $Sandbox.ConfigRoot, '-Apply')
    Assert-True ($result.ExitCode -eq 0) "Fixture install failed: $($result.Output)"
    Test-PayloadMatches $Sandbox
    Test-AgentsBlock $Sandbox $baseline
    return $baseline
}

function Invoke-SourceManifestGeneration {
    param($Sandbox)
    $writer = Join-Path $Sandbox.SourceRoot 'tests/write_framework_manifest.py'
    $originalErrorPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $null = & python -B $writer $Sandbox.SourceRoot 2>&1
    $status = $LASTEXITCODE
    $ErrorActionPreference = $originalErrorPreference
    Assert-True ($status -eq 0) "Test source manifest generation failed"
}

function Add-StalePayloadForTest {
    param($Sandbox)
    $relative = '.opencode/skills/codebase-audit/references/installer-test-stale.md'
    [IO.File]::WriteAllText((Join-Path $Sandbox.SourceRoot $relative), 'Installer-owned stale fixture')
    Invoke-SourceManifestGeneration $Sandbox
    $result = Invoke-Installer $Sandbox @('-ConfigRoot', $Sandbox.ConfigRoot, '-Apply')
    Assert-True ($result.ExitCode -eq 0) "Stale fixture install failed: $($result.Output)"
    Remove-Item -LiteralPath (Join-Path $Sandbox.SourceRoot $relative)
    Invoke-SourceManifestGeneration $Sandbox
    return Join-Path $Sandbox.ConfigRoot 'skills/codebase-audit/references/installer-test-stale.md'
}

Invoke-Test 'Missing managed file and AGENTS block are repaired; modified/extra content aborts' {
    $s = New-TestSandbox
    try {
        $baseline = Complete-FreshFixture $s
        Remove-Item -LiteralPath (Join-Path $s.ConfigRoot 'skills/codebase-audit/references/04_vykon.md')
        [IO.File]::WriteAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'), $baseline)
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -eq 0) "Missing managed repair failed: $($result.Output)"
        Test-PayloadMatches $s
        Test-AgentsBlock $s $baseline
        Assert-True ($result.Output.Contains('repair-managed-file')) 'Missing file not recognized as repairable managed loss'

        $path = Join-Path $s.ConfigRoot 'skills/codebase-audit/SKILL.md'
        $ownedBefore = [IO.File]::ReadAllBytes($path)
        [IO.File]::AppendAllText($path, 'local edit')
        $stateBefore = Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')
        $agentsBefore = Read-Hash (Join-Path $s.ConfigRoot 'AGENTS.md')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Modified managed file was overwritten'
        Assert-True ([IO.File]::ReadAllText($path).EndsWith('local edit')) 'Modified file was not preserved'
        [IO.File]::WriteAllBytes($path, $ownedBefore)

        $extra = Join-Path $s.ConfigRoot 'skills/codebase-audit/UserNote.txt'
        [IO.File]::WriteAllText($extra, 'user local note')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Unexpected extra target was authorized'
        Assert-True ([IO.File]::ReadAllText($extra) -eq 'user local note') 'Extra target was removed'
        Remove-Item -LiteralPath $extra

        $agents = Join-Path $s.ConfigRoot 'AGENTS.md'
        $content = [IO.File]::ReadAllText($agents)
        [IO.File]::WriteAllText($agents, ($content.Replace('begin revision=2.0.0', 'begin revision=2.0.0-user')), [Text.UTF8Encoding]::new($false))
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Modified managed block was adopted'
        Assert-True ([IO.File]::ReadAllText($agents).Contains('2.0.0-user')) 'User block edit was overwritten'
        [IO.File]::WriteAllBytes($agents, $baseline)
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -eq 0) "Repair after corrected missing block failed: $($result.Output)"
        $agentsHash = Read-Hash $agents
        $stateBeforeFinalDrift = Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')
        [IO.File]::AppendAllText($agents, 'new unrelated text')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Unrelated AGENTS drift was overwritten'
        Assert-True ([IO.File]::ReadAllText($agents).EndsWith('new unrelated text')) 'Unrelated AGENTS drift not preserved'
        Assert-True ((Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')) -eq $stateBeforeFinalDrift) 'AGENTS drift changed installed state'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Expected stale is removable, modified-stale and unexpected-extra fail closed' {
    $s = New-TestSandbox
    try {
        $baseline = Complete-FreshFixture $s
        $stale = Add-StalePayloadForTest $s
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -eq 0) "Expected stale upgrade failed: $($result.Output)"
        Test-NoDirectory $stale
        Test-PayloadMatches $s
        Test-AgentsBlock $s $baseline

        $stale = Add-StalePayloadForTest $s
        [IO.File]::AppendAllText($stale, 'local-stale-edit')
        $stateHash = Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Modified stale was deleted despite drift'
        Assert-True ([IO.File]::ReadAllText($stale).EndsWith('local-stale-edit')) 'Modified stale bytes changed'
        Assert-True ((Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')) -eq $stateHash) 'Modified-stale changed state'

        # Restore exact previously-owned stale bytes, then validate unrelated extra independently.
        Remove-Item -LiteralPath $stale
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -eq 0) "Cleanup after stale fixture failed: $($result.Output)"
        $extra = Join-Path $s.ConfigRoot 'skills/codebase-audit/UserOnly.md'
        [IO.File]::WriteAllText($extra, 'not installer-owned')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Unexpected extra was deleted in update'
        Assert-True ([IO.File]::ReadAllText($extra) -eq 'not installer-owned') 'Unexpected extra changed'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Inconsistent ownership, state revision and uninstall drift abort completely' {
    $s = New-TestSandbox
    try {
        $baseline = Complete-FreshFixture $s
        $statePath = Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json'
        $agentPath = Join-Path $s.ConfigRoot 'AGENTS.md'
        $stateBytes = [IO.File]::ReadAllBytes($statePath)
        $agentsBytes = [IO.File]::ReadAllBytes($agentPath)
        Remove-Item -LiteralPath $statePath
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Managed artifacts without state were adopted'
        [IO.File]::WriteAllBytes($statePath, $stateBytes)
        Remove-Item -LiteralPath $agentPath
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Uninstall', '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Uninstall removed some state despite missing AGENTS'
        Test-PayloadMatches $s
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes($statePath)) -eq [Convert]::ToBase64String($stateBytes)) 'Abort changed state file'
        [IO.File]::WriteAllBytes($agentPath, $agentsBytes)

        $state = Read-State $s
        $state.status = 'UNINSTALLED'
        [IO.File]::WriteAllText($statePath, ($state | ConvertTo-Json -Depth 10), [Text.UTF8Encoding]::new($false))
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'UNINSTALLED state with residual artifacts was accepted'
        $state = Read-State $s
        $state.status = 'INSTALLED'
        $state.revision = '999.0.0'
        [IO.File]::WriteAllText($statePath, ($state | ConvertTo-Json -Depth 10), [Text.UTF8Encoding]::new($false))
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Unexpected state revision was accepted'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

function New-TestJunction {
    param([string]$Link, [string]$Target)
    $null = New-Item -ItemType Directory -Path $Target -Force
    try {
        $null = New-Item -ItemType Junction -Path $Link -Target $Target
    }
    catch {
        throw "__SKIP__Cannot create local reparse fixture on this filesystem: $($_.Exception.Message)"
    }
    Assert-True ((Get-Item -LiteralPath $Link -Force).Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) 'Fixture is not a reparse point'
}

Invoke-Test 'Injected FileCommit, AfterFiles and StateCommit failures restore all bytes' {
    foreach ($phase in @('FileCommit', 'AfterFiles', 'StateCommit')) {
        $s = New-TestSandbox
        try {
            $baseline = Complete-FreshFixture $s
            $payload = Join-Path $s.ConfigRoot 'skills/codebase-audit/SKILL.md'
            $payloadBefore = [IO.File]::ReadAllBytes($payload)
            $agentBefore = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))
            $stateBefore = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json'))
            $stateSourceF = Join-Path $s.SourceRoot '.opencode/skills/codebase-audit/SKILL.md'
            [IO.File]::AppendAllText($stateSourceF, "`n`nInstaller fixture change for rollback`n")
            [IO.File]::AppendAllText((Join-Path $s.SourceRoot 'rules/00_global_rules.md'), "`r`nFixture policy change`r`n")
            Invoke-SourceManifestGeneration $s
            $result = Invoke-Installer $s @(
                '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
                '-TestFailureAfterWrites', '1', '-TestFailurePhase', $phase
            )
            Assert-True ($result.ExitCode -ne 0) "$phase unexpectedly committed"
            Assert-True ($result.Output.Contains('TEST-HOOK')) "$phase injection was not reached: $($result.Output)"
            Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes($payload)) -eq [Convert]::ToBase64String($payloadBefore)) "$phase payload not restored"
            Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))) -eq [Convert]::ToBase64String($agentBefore)) "$phase AGENTS not restored"
            Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json'))) -eq [Convert]::ToBase64String($stateBefore)) "$phase state not restored"
            $journal = @(Get-ChildItem -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework/transactions') -File | ForEach-Object { Get-Content $_.FullName -Raw -Encoding UTF8 | ConvertFrom-Json } | Where-Object { $_.status -eq 'ROLLED_BACK' })
            $journalStatus = @(Get-ChildItem -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework/transactions') -File | ForEach-Object { (Get-Content $_.FullName -Raw -Encoding UTF8 | ConvertFrom-Json).status })
            Assert-True ($journal.Count -eq 1) "$phase did not retain Rolled_Back journal. Process: $($result.Output). Journals: $($journalStatus -join ',')"
        }
        finally { Remove-TestSandbox $s.TestRoot }
    }
}

Invoke-Test 'Fresh rollback restores absent state and uninstall rollback restores removed files' {
    $s = New-TestSandbox
    try {
        Write-UnrelatedConfig $s ([Text.Encoding]::UTF8.GetBytes('Fresh absent-state baseline'))
        $agentsBefore = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestFailureAfterWrites', '2', '-TestFailurePhase', 'FileCommit'
        )
        Assert-True ($result.ExitCode -ne 0) 'Fresh injected failure committed'
        Assert-True ($result.Output.Contains('phase=FileCommit')) 'Fresh failure hook was not reached'
        Test-NoDirectory (Join-Path $s.ConfigRoot 'skills/codebase-audit')
        Test-NoDirectory (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))) -eq [Convert]::ToBase64String($agentsBefore)) 'Fresh rollback changed original AGENTS'
        Assert-True (Test-Path -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework/backups')) 'Fresh rollback removed recovery backups'
    }
    finally { Remove-TestSandbox $s.TestRoot }

    $s = New-TestSandbox
    try {
        $baseline = Complete-FreshFixture $s
        $agentBefore = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))
        $stateBefore = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json'))
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Uninstall', '-Apply', '-TestRoot', $s.TestRoot,
            '-TestFailureAfterWrites', '2', '-TestFailurePhase', 'FileCommit'
        )
        Assert-True ($result.ExitCode -ne 0) 'Uninstall injected failure committed'
        Assert-True ($result.Output.Contains('TEST-HOOK')) 'Uninstall failure hook not reached'
        Test-PayloadMatches $s
        Test-AgentsBlock $s $baseline
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))) -eq [Convert]::ToBase64String($agentBefore)) 'Uninstall rollback modified AGENTS'
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json'))) -eq [Convert]::ToBase64String($stateBefore)) 'Uninstall rollback modified original INSTALLED state'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Rollback conflict preserves later write and blocks next Apply' {
    $s = New-TestSandbox
    try {
        Write-UnrelatedConfig $s ([Text.Encoding]::UTF8.GetBytes('Rollback conflict baseline'))
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestFailureAfterWrites', '2', '-TestFailurePhase', 'FileCommit',
            '-TestFailRollback'
        )
        Assert-True ($result.ExitCode -ne 0) 'Injected rollback conflict was reported as successful'
        Assert-True ($result.Output.Contains('rollback conflict sentinel written')) 'Rollback conflict injection was not reached'
        Assert-True ($result.Output.Contains('later content preserved')) 'Rollback conflict was not diagnosed'
        $modified = @(Get-ChildItem -LiteralPath (Join-Path $s.ConfigRoot 'skills/codebase-audit') -Recurse -File | Where-Object { [IO.File]::ReadAllText($_.FullName).EndsWith('LATER-USER-CONTENT') })
        Assert-True ($modified.Count -eq 1) 'Later external content was overwritten during rollback'
        $journals = @(Get-ChildItem -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework/transactions') -File)
        Assert-True ($journals.Count -ge 1) 'Rollback conflict did not retain journal'
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Next Apply did not block after rollback conflict'
        Assert-True ($result.Output.Contains('Unfinished transaction') -or $result.Output.Contains('ROLLBACK_CONFLICT')) 'Next invocation lacked fail-closed state diagnostic'
        Assert-True ($modified.Count -eq 1 -and [IO.File]::ReadAllText($modified[0].FullName).EndsWith('LATER-USER-CONTENT')) 'Next invocation overwrote conflict sentinel'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'AGENTS changed between planning and commit is never overwritten' {
    $s = New-TestSandbox
    try {
        $baseline = Complete-FreshFixture $s
        $agentsBefore = Read-Hash (Join-Path $s.ConfigRoot 'AGENTS.md')
        $payloadBefore = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'skills/codebase-audit/SKILL.md'))
        $stateSourceF = Join-Path $s.SourceRoot '.opencode/skills/codebase-audit/SKILL.md'
        [IO.File]::AppendAllText($stateSourceF, "`n`nSource for race precondition check")
        Invoke-SourceManifestGeneration $s
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestModifyAgentsAfterPlan', '-TestFailurePhase', 'FileCommit'
        )
        Assert-True ($result.ExitCode -ne 0) 'Plan-to-commit race overwrote AGENTS'
        Assert-True ($result.Output.Contains('TEST-HOOK: modified AGENTS')) 'AGENTS race hook not reached'
        $changed = [IO.File]::ReadAllText((Join-Path $s.ConfigRoot 'AGENTS.md'))
        Assert-True ($changed.EndsWith("TEST-SENTINEL-AFTER-PLAN`n")) 'Later AGENTS sentinel was lost'
        Assert-True ($changed.Contains('Test-owned baseline')) 'Original unrelated AGENTS baseline was lost'
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'skills/codebase-audit/SKILL.md'))) -eq [Convert]::ToBase64String($payloadBefore)) 'Race rollback did not restore original payload'
        Assert-True ((Read-Hash (Join-Path $s.ConfigRoot 'AGENTS.md')) -ne $agentsBefore) 'Test did not actually change AGENTS'
        $json = Read-State $s
        Assert-True ($json.status -eq 'INSTALLED') 'Pre-existing INSTALLED state disappeared during race rollback'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Existing reparse parent and backup junction cannot redirect writes' {
    $s = New-TestSandbox
    try {
        $outside = Join-Path $s.TestRoot 'outside-sentinel'
        $null = New-Item -ItemType Directory -Path $outside -Force
        $sentinelPath = Join-Path $outside 'keep.bin'
        [IO.File]::WriteAllBytes($sentinelPath, [Text.Encoding]::ASCII.GetBytes('keep-outside'))
        $before = Read-Hash $sentinelPath
        $parent = Join-Path $s.TestRoot 'reparse-parent'
        New-TestJunction $parent $outside
        $s.ConfigRoot = Join-Path $parent 'not-yet-created-config'
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'ConfigRoot below reparse parent was accepted'
        Assert-True ((Read-Hash $sentinelPath) -eq $before) 'Outside sentinel changed under reparse parent'
        $result = Invoke-Installer $s @(
            '-ConfigRoot', (Join-Path $s.TestRoot 'config space'), '-Apply',
            '-TestRoot', $s.TestRoot, '-TestCreateReparseAfterPlan'
        )
        if ($result.ExitCode -ne 0 -and $result.Output.Contains('REPARSE_FIXTURE_UNSUPPORTED')) {
            throw '__SKIP__The generated backup junction could not be created on this host'
        }
        Assert-True ($result.ExitCode -ne 0) 'Backup reparse injected after planning redirected write'
        Assert-True ($result.Output.Contains('TEST-HOOK: reparse created')) "Backup reparse injection not reached: exit=$($result.ExitCode), output=$($result.Output)"
        Assert-True ((Read-Hash $sentinelPath) -eq $before) 'Outside sentinel changed under backup reparse'
    }
    finally {
        foreach ($link in @((Join-Path $s.TestRoot 'reparse-parent'), (Join-Path $s.TestRoot 'config space/.codebase-audit-framework/backups'))) {
            if (Test-Path -LiteralPath $link) { [IO.Directory]::Delete($link) }
        }
        Remove-TestSandbox $s.TestRoot
    }
}

Invoke-Test 'Root path guard and guarded test hook cannot escape their sandbox' {
    $s = New-TestSandbox
    try {
        $result = Invoke-Installer $s @('-ConfigRoot', 'C:\', '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Filesystem drive root allowed as ConfigRoot'
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestFailRollback')
        Assert-True ($result.ExitCode -ne 0) 'Test failure hook accepted without TestRoot'
        Assert-True (-not (Test-Path -LiteralPath (Join-Path $s.ConfigRoot '.codebase-audit-framework'))) 'Guard rejected but still created state'
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestFailureAfterWrites', '1', '-TestRoot', (Join-Path $s.TestRoot 'not-config-parent'))
        Assert-True ($result.ExitCode -ne 0) 'Test hook accepted containment escape'
        Assert-True ($result.Output.Contains('TestRoot')) 'Containment diagnostic missing'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Absent and empty AGENTS baselines remain distinct after uninstall' {
    foreach ($hasEmptyBaseline in @($false, $true)) {
        $s = New-TestSandbox
        try {
            $null = New-Item -ItemType Directory -Path $s.ConfigRoot -Force
            $agents = Join-Path $s.ConfigRoot 'AGENTS.md'
            if ($hasEmptyBaseline) { [IO.File]::WriteAllBytes($agents, (New-Object byte[] 0)) }
            $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
            Assert-True ($result.ExitCode -eq 0) "Install with hasEmptyBaseline=$hasEmptyBaseline failed: $($result.Output)"
            Test-PayloadMatches $s
            Test-AgentsBlock $s (New-Object byte[] 0)
            $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Uninstall', '-Apply')
            Assert-True ($result.ExitCode -eq 0) "Uninstall empty baseline=$hasEmptyBaseline failed: $($result.Output)"
            Assert-True ((Read-State $s).status -eq 'UNINSTALLED') 'Uninstall did not retain safe state'
            Test-NoDirectory (Join-Path $s.ConfigRoot 'skills/codebase-audit')
            Assert-True ((Test-Path -LiteralPath $agents) -eq $hasEmptyBaseline) 'Absent versus existing-empty AGENTS file was not preserved'
            if ($hasEmptyBaseline) { Assert-True ((Get-Item -LiteralPath $agents).Length -eq 0) 'Empty AGENTS baseline gained bytes' }
        }
        finally { Remove-TestSandbox $s.TestRoot }
    }
}

Invoke-Test 'Unsupported AGENTS encoding aborts before changes' {
    $s = New-TestSandbox
    try {
        $null = New-Item -ItemType Directory -Path $s.ConfigRoot -Force
        $agents = Join-Path $s.ConfigRoot 'AGENTS.md'
        $utf16 = [Text.Encoding]::Unicode.GetPreamble() + [Text.Encoding]::Unicode.GetBytes('Do not rewrite')
        [IO.File]::WriteAllBytes($agents, $utf16)
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'UTF-16 input was silently accepted'
        Assert-True ($result.Output.Contains('UTF-16')) 'Unsupported encoding diagnostic missing'
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes($agents)) -eq [Convert]::ToBase64String($utf16)) 'Unsupported AGENTS was modified'
        Test-NoDirectory (Join-Path $s.ConfigRoot '.codebase-audit-framework')
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Unmanifested source file aborts before Apply' {
    $s = New-TestSandbox
    try {
        Write-UnrelatedConfig $s ([Text.Encoding]::UTF8.GetBytes('Unrelated source proof baseline'))
        [IO.File]::WriteAllText((Join-Path $s.SourceRoot '.opencode/skills/codebase-audit/references/unlisted-source.md'), 'not reviewed in manifest')
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'An unlisted source file was accepted as valid ownership evidence'
        Assert-True ($result.Output.Contains('unlisted-source.md')) 'Source extra filename was not diagnosed'
        Test-NoDirectory (Join-Path $s.ConfigRoot 'skills')
        Test-NoDirectory (Join-Path $s.ConfigRoot '.codebase-audit-framework')
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'A write after expected-byte verification cannot silently replace AGENTS' {
    $s = New-TestSandbox
    try {
        $baseline = Complete-FreshFixture $s
        $agentPath = Join-Path $s.ConfigRoot 'AGENTS.md'
        $agentBefore = [IO.File]::ReadAllBytes($agentPath)
        $sourceFile = Join-Path $s.SourceRoot 'rules/00_global_rules.md'
        [IO.File]::AppendAllText($sourceFile, "`n`nAdditional rule for locked verification")
        Invoke-SourceManifestGeneration $s
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestFailurePhase', 'FileCommit', '-TestModifyAgentsDuringLockedRead'
        )
        Assert-True ($result.ExitCode -ne 0) 'The write-time race was silently accepted'
        Assert-True ($result.Output.Contains('TEST-HOOK: after-expected-read')) 'Locked verification hook was not reached: ' + $result.Output
        Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes($agentPath)) -eq [Convert]::ToBase64String($agentBefore)) 'Expected build left original AGENTS body modified during locked verification'
        Test-PayloadMatches $s
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Appending after verification survives a shrinking AGENTS replacement' {
    $s = New-TestSandbox
    try {
        $null = Complete-FreshFixture $s
        $agentsBefore = [IO.File]::ReadAllBytes((Join-Path $s.ConfigRoot 'AGENTS.md'))
        $rulePath = Join-Path $s.SourceRoot 'rules/00_global_rules.md'
        $originalRuleLength = (Get-Item -LiteralPath $rulePath).Length
        [IO.File]::WriteAllText($rulePath, "# Reduced fixture rule`n")
        Invoke-SourceManifestGeneration $s
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestModifyAgentsDuringLockedRead', '-TestContinueAfterLockedReadWrite'
        )
        Assert-True ($result.ExitCode -ne 0) 'Shrinking replacement silently discarded a concurrent append'
        Assert-True ($result.Output.Contains('after-expected-read')) "Shrinking race hook was not reached: $($result.Output)"
        $agentsPath = Join-Path $s.ConfigRoot 'AGENTS.md'
        $current = [IO.File]::ReadAllText($agentsPath)
        if ($result.Output.Contains('blocked concurrent writer')) {
            Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes($agentsPath)) -eq [Convert]::ToBase64String($agentsBefore)) 'Blocked concurrent write still changed AGENTS'
        }
        else {
            Assert-True ($current.EndsWith("LATER-WRITE-AFTER-EXPECTED-READ`n")) 'An allowed later append did not survive'
        }
        Assert-True ($current.Contains('Test-owned baseline')) 'The unrelated AGENTS baseline was lost'
        Assert-True ($originalRuleLength -gt 100) 'Fixture did not shrink a substantial managed block section'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'A concurrent payload write cannot be silently deleted by uninstall' {
    $s = New-TestSandbox
    try {
        $null = Complete-FreshFixture $s
        $stateBefore = Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')
        $payload = Join-Path $s.ConfigRoot 'skills/codebase-audit/SKILL.md'
        $payloadBefore = [IO.File]::ReadAllBytes($payload)
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Uninstall', '-Apply', '-TestRoot', $s.TestRoot,
            '-TestModifyPayloadDuringDelete'
        )
        Assert-True ($result.ExitCode -ne 0) 'Uninstall silently deleted a concurrent payload write'
        if ($result.Output.Contains('blocked concurrent delete writer')) {
            Assert-True ([Convert]::ToBase64String([IO.File]::ReadAllBytes($payload)) -eq [Convert]::ToBase64String($payloadBefore)) 'Blocked delete writer still changed the payload'
            Test-PayloadMatches $s
        }
        else {
            Assert-True ($result.Output.Contains('payload changed immediately before delete')) "Delete race hook was not reached: $($result.Output)"
            Assert-True ([IO.File]::ReadAllText($payload).EndsWith("LATER-WRITE-BEFORE-DELETE`n")) 'Later payload content was lost during delete'
        }
        Assert-True ((Read-Hash (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json')) -eq $stateBefore) 'Delete race changed installed state'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'State changed after planning is preserved and aborts commit' {
    $s = New-TestSandbox
    try {
        $null = Complete-FreshFixture $s
        $statePath = Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json'
        $stateBefore = [IO.File]::ReadAllBytes($statePath)
        [IO.File]::AppendAllText((Join-Path $s.SourceRoot 'rules/00_global_rules.md'), "`nState race fixture`n")
        Invoke-SourceManifestGeneration $s
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestModifyStateAfterPlan'
        )
        Assert-True ($result.ExitCode -ne 0) 'Late state change was accepted as replacement input'
        Assert-True ($result.Output.Contains('modified state between plan and commit')) "State race hook was not reached: $($result.Output)"
        $current = [IO.File]::ReadAllBytes($statePath)
        $expected = $stateBefore + [Text.Encoding]::UTF8.GetBytes("`nLATE-STATE-CHANGE`n")
        Assert-True ([Convert]::ToBase64String($current) -eq [Convert]::ToBase64String($expected)) 'Late state bytes were overwritten'
        Test-PayloadMatches $s
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'AGENTS baseline changed after planning is preserved and aborts commit' {
    $s = New-TestSandbox
    try {
        $null = Complete-FreshFixture $s
        $baselinePath = Join-Path $s.ConfigRoot '.codebase-audit-framework/agents-base/prefix.bin'
        $baselineBefore = [IO.File]::ReadAllBytes($baselinePath)
        [IO.File]::AppendAllText((Join-Path $s.SourceRoot 'rules/00_global_rules.md'), "`nBaseline race fixture`n")
        Invoke-SourceManifestGeneration $s
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestModifyBaselineAfterPlan'
        )
        Assert-True ($result.ExitCode -ne 0) 'Late baseline change was accepted as replacement input'
        Assert-True ($result.Output.Contains('modified baseline between plan and commit')) "Baseline race hook was not reached: $($result.Output)"
        $current = [IO.File]::ReadAllBytes($baselinePath)
        $expected = $baselineBefore + [Text.Encoding]::UTF8.GetBytes("`nLATE-BASELINE-CHANGE`n")
        Assert-True ([Convert]::ToBase64String($current) -eq [Convert]::ToBase64String($expected)) 'Late baseline bytes were overwritten'
        Test-PayloadMatches $s
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'An empty unmanaged skill root is not adopted' {
    $s = New-TestSandbox
    try {
        $skillRoot = Join-Path $s.ConfigRoot 'skills/codebase-audit'
        $null = New-Item -ItemType Directory -Path $skillRoot -Force
        $result = Invoke-Installer $s @('-ConfigRoot', $s.ConfigRoot, '-Apply')
        Assert-True ($result.ExitCode -ne 0) 'Empty unmanaged skill root was adopted'
        Assert-True ($result.Output.Contains('unmanaged')) "Empty-root collision lacked diagnostic: $($result.Output)"
        Assert-True (Test-Path -LiteralPath $skillRoot -PathType Container) 'Empty unmanaged root was removed'
        Test-NoDirectory (Join-Path $s.ConfigRoot '.codebase-audit-framework')
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Unexpected empty skill directories block Apply and uninstall' {
    foreach ($operation in @('Apply', 'Uninstall')) {
        $s = New-TestSandbox
        try {
            $null = Complete-FreshFixture $s
            $extraDirectory = Join-Path $s.ConfigRoot 'skills/codebase-audit/references/user-local-empty'
            $null = New-Item -ItemType Directory -Path $extraDirectory
            $arguments = @('-ConfigRoot', $s.ConfigRoot, '-Apply')
            if ($operation -eq 'Uninstall') { $arguments += '-Uninstall' }
            $result = Invoke-Installer $s $arguments
            Assert-True ($result.ExitCode -ne 0) "$operation ignored an unexpected empty directory"
            Assert-True ($result.Output.Contains('directory')) "$operation lacked extra-directory diagnostic: $($result.Output)"
            Assert-True (Test-Path -LiteralPath $extraDirectory -PathType Container) "$operation removed an unexpected empty directory"
            Test-PayloadMatches $s
        }
        finally { Remove-TestSandbox $s.TestRoot }
    }
}

Invoke-Test 'Rollback of a newly created file cannot delete a later write' {
    $s = New-TestSandbox
    try {
        Write-UnrelatedConfig $s ([Text.Encoding]::UTF8.GetBytes('Rollback delete race baseline'))
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestFailureAfterWrites', '2', '-TestFailurePhase', 'FileCommit',
            '-TestModifyRollbackCreateDuringDelete'
        )
        Assert-True ($result.ExitCode -ne 0) 'Rollback delete race unexpectedly committed'
        $match = [regex]::Match($result.Output, 'rollback-created-delete target=([^\s]+)')
        Assert-True $match.Success "Rollback delete race hook was not reached: $($result.Output)"
        $remaining = @(Get-ChildItem -LiteralPath (Join-Path $s.ConfigRoot 'skills/codebase-audit') -Recurse -File -Filter $match.Groups[1].Value -ErrorAction SilentlyContinue)
        Assert-True ($remaining.Count -eq 1) 'Rollback deleted the concurrently modified newly-created file'
        if ($result.Output.Contains('blocked rollback-created-file writer')) {
            Assert-True ($result.Output.Contains('rollback conflicts')) 'Blocked writer did not leave fail-closed rollback evidence'
        }
        else {
            Assert-True ($result.Output.Contains('rollback-created file changed after verification')) 'Allowed late-write diagnostic is missing'
            Assert-True ([IO.File]::ReadAllText($remaining[0].FullName).EndsWith("LATER-WRITE-DURING-ROLLBACK-DELETE`n")) 'Later rollback-delete content was lost'
        }
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'An unexpected empty directory created after planning survives pruning' {
    $s = New-TestSandbox
    try {
        Write-UnrelatedConfig $s ([Text.Encoding]::UTF8.GetBytes('Late empty directory baseline'))
        $late = Join-Path $s.ConfigRoot 'skills/codebase-audit/references/late-empty'
        $result = Invoke-Installer $s @(
            '-ConfigRoot', $s.ConfigRoot, '-Apply', '-TestRoot', $s.TestRoot,
            '-TestCreateUnexpectedDirectoryAfterPlan'
        )
        Assert-True ($result.ExitCode -ne 0) 'Pruning silently removed a late unexpected directory'
        Assert-True ($result.Output.Contains('unexpected empty directory created')) "Directory race hook was not reached: $($result.Output)"
        Assert-True (Test-Path -LiteralPath $late -PathType Container) 'Late unexpected directory was removed'
    }
    finally { Remove-TestSandbox $s.TestRoot }
}

Invoke-Test 'Backslash traversal in installed ownership cannot escape ConfigRoot' {
    foreach ($operation in @('Apply', 'Uninstall')) {
        $s = New-TestSandbox
        try {
            $null = Complete-FreshFixture $s
            $sentinel = Join-Path $s.TestRoot 'outside-sentinel.bin'
            [IO.File]::WriteAllBytes($sentinel, [Text.Encoding]::ASCII.GetBytes('outside-must-survive'))
            $skillRoot = Join-Path $s.ConfigRoot 'skills/codebase-audit'
            Remove-Item -LiteralPath $skillRoot -Recurse -Force
            $state = Read-State $s
            $state.installed_manifest = [pscustomobject]@{
                'x\..\..\..\..\outside-sentinel.bin' = ('0' * 64)
            }
            [IO.File]::WriteAllText(
                (Join-Path $s.ConfigRoot '.codebase-audit-framework/state.json'),
                ($state | ConvertTo-Json -Depth 10), [Text.UTF8Encoding]::new($false)
            )
            $arguments = @('-ConfigRoot', $s.ConfigRoot, '-Apply')
            if ($operation -eq 'Uninstall') { $arguments += '-Uninstall' }
            $result = Invoke-Installer $s $arguments
            Assert-True ($result.ExitCode -ne 0) "$operation accepted an escaping installed ownership path: $($result.Output)"
            Assert-True ([IO.File]::ReadAllText($sentinel) -eq 'outside-must-survive') "$operation modified the outside sentinel"
        }
        finally { Remove-TestSandbox $s.TestRoot }
    }
}

if ($script:Failed -gt 0 -or $script:Skipped -gt 0) {
    Write-Output "[FAIL] Installer suite: $($script:Passed) passed, $($script:Failed) failed, $($script:Skipped) skipped"
    exit 1
}
Write-Output "[OK] Installer suite: $($script:Passed) passed, $($script:Skipped) skipped"
exit 0

# Tests bw.ps1's hold mechanics without the vault: loads its functions, serves a fake key,
# and checks ping, session and lock on a test pipe. Run: pwsh holdtest.ps1 serve | client
param([string]$Mode)
$src = Join-Path $PSScriptRoot 'bw.ps1'
$ast = [Management.Automation.Language.Parser]::ParseFile($src, [ref]$null, [ref]$null)
foreach ($f in $ast.FindAll({ $args[0] -is [Management.Automation.Language.FunctionDefinitionAst] }, $true)) {
    Invoke-Expression $f.Extent.Text
}
# Always the test pipe: a fake key must never be served on the real pipe, where every agent's bw.ps1 would take it.
$PipeName = 'bw-hold-test-' + [Environment]::UserName
$script:Held = $false; $IdleHours = 0.01
if ($Mode -eq 'serve') {
    function bw { }   # no real bw lock in the test
    $env:BW_SESSION = 'FAKE-KEY-123'
    Serve-Hold
} else {
    "exists: $(Hold-Exists)"
    "ping: $((Send-Hold @{ op = 'ping' }) | ConvertTo-Json -Compress)"
    $s = Send-Hold @{ op = 'session' }
    "session ok: $($s.ok), key matches: $($s.session -eq 'FAKE-KEY-123')"
    "lock: $((Send-Hold @{ op = 'lock' }) | ConvertTo-Json -Compress)"
    Start-Sleep 1
    "exists after lock: $(Hold-Exists)"
}


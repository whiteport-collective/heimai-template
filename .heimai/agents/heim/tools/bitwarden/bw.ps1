# bw.ps1: Bitwarden for agents. A secret goes from the clipboard (or a hidden prompt)
# into the vault, and from the vault into a command. Never through the chat, argv or a file.
#
#   bw.ps1 status                                    locked / unlocked / unauthenticated (no unlock)
#   bw.ps1 list   [-Name <search>]                   item names only
#   bw.ps1 fields -Name <item>                       which parts an item has (username, password, #fields), never values
#   bw.ps1 new    -Name <item> [-Username] [-Url] [-Notes] [-Pattern <regex>] [-Prompt] [-Empty]
#   bw.ps1 set    -Name <item> [-Pattern <regex>] [-Prompt]
#   bw.ps1 run    -Name <item>[#field][;<item>…] -Env <VAR>[;<VAR>…] [-UserEnv <VAR>[;<VAR>…]] -- <command> [args]   (one unlock for all)
#   bw.ps1 trash  -Name <item>                       move the item to Bitwarden's trash (restorable for 30 days), never a hard delete
#   bw.ps1 lock
#   bw.ps1 hold   [-IdleHours <h>]                   unlock once in a window that stays open (see below)
#
#   -Window   run in a new PowerShell window (paste works there), wait, return its exit code.
#   -Prompt   read the value from a hidden prompt instead of the clipboard.
#   -Empty    (new) create the item without a password; the person pastes it into Bitwarden.
#   -Stdin    (new) take the item from a program: one JSON object on stdin,
#             {"password": "...", "username": "...", "fields": {"name": "value", ...}}, fields saved hidden.
#             For keys a program receives (a GitHub App from a manifest, 2026-11-21). Needs a held vault,
#             since stdin is the program's and no password can be typed.
#
# The master password is read with a hidden prompt and handed to `bw unlock --passwordenv`
# for that call only. The session key lives in this process and dies with it; the vault is
# locked at the end of every command. The value is read from the clipboard, which is then
# cleared. Item JSON goes to `bw create` / `bw edit` on stdin, never as an argument.
#
# hold: the person types the master password once, in a window that stays open (Mårten, 2026-11-14:
# a password box per command "is torture"). The window keeps the session key and hands it, over a
# named pipe only this Windows user can open, to every later bw.ps1 call on the computer. Those calls
# then neither ask nor lock; the key never reaches the chat, argv or a file, and the command a run
# starts gets the secrets but not the key. The vault locks when the window is closed, on
# `bw.ps1 lock`, or after -IdleHours (default 8) without a call.
#
# Exit codes: 0 ok · 1 not logged in or not unlocked · 2 item missing or ambiguous
#             3 empty or invalid value · 4 item already exists · 5 command failed
param(
    [Parameter(Position = 0, Mandatory)]
    [ValidateSet('status', 'list', 'fields', 'new', 'set', 'run', 'trash', 'lock', 'hold')]
    [string]$Command,
    [string]$Name,
    [string]$Username,
    [string]$Url,
    [string]$Notes,
    [string]$Pattern,
    [string]$Env,
    [string]$UserEnv,
    [switch]$Prompt,
    [switch]$Empty,
    [switch]$Stdin,
    [switch]$Window,
    [switch]$Hold,
    [double]$IdleHours = 8,
    [Parameter(ValueFromRemainingArguments)]
    [string[]]$Rest
)
$ErrorActionPreference = 'Stop'

function Quote([string]$s) { '"' + ($s -replace '"', '\"') + '"' }

# bw writes UTF-8. Windows PowerShell reads a program's output in the console code page unless told,
# so "Mårten" and "—" in an item name came back garbled and no item matched (2026-11-12).
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# ── The held vault: one named pipe per Windows user ──
$PipeName = 'bw-hold-' + [Environment]::UserName
$script:Held = $false

function Hold-Exists { [IO.Directory]::GetFiles('\\.\pipe\') -contains "\\.\pipe\$PipeName" }

function Send-Hold([hashtable]$req) {
    # One request, one answer. A busy holder (another call) is waited for, up to two minutes.
    if (-not (Hold-Exists)) { return $null }
    $c = [IO.Pipes.NamedPipeClientStream]::new('.', $PipeName, [IO.Pipes.PipeDirection]::InOut)
    try {
        $c.Connect(120000)
        $utf8 = [Text.UTF8Encoding]::new($false)
        $w = [IO.StreamWriter]::new($c, $utf8); $w.AutoFlush = $true
        $r = [IO.StreamReader]::new($c, $utf8)
        $w.WriteLine(($req | ConvertTo-Json -Compress))
        $line = $r.ReadLine()
        if ($line) { return ($line | ConvertFrom-Json) }
    } catch { return $null }
    finally { $c.Dispose() }
}

if ($Command -eq 'hold' -and -not $Hold) {
    # hold always runs in its own window, and this call returns once the window holds the vault.
    if ((Hold-Exists) -and (Send-Hold @{ op = 'ping' })) { Write-Host 'The vault is already held open.'; exit 0 }
    $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes(
        "& '$($PSCommandPath -replace "'", "''")' hold -Hold -IdleHours $IdleHours; exit `$LASTEXITCODE"))
    $p = Start-Process (Get-Process -Id $PID).Path -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', $enc) -PassThru
    for ($i = 0; $i -lt 600; $i++) {
        Start-Sleep -Milliseconds 500
        if ((Hold-Exists) -and (Send-Hold @{ op = 'ping' })) { Write-Host 'The vault is held open. Close the window or run bw.ps1 lock to lock it.'; exit 0 }
        if ($p.HasExited) { Write-Host 'The window closed without the vault being unlocked.'; exit 1 }
    }
    Write-Host 'No password in five minutes. The window stays open; run the command again once the vault is unlocked.'; exit 1
}

if ($Window -and $Command -ne 'status' -and $Command -ne 'lock' -and (Hold-Exists)) {
    # The vault is held: run, list, set and new need no password window. new and set still need a
    # window for the clipboard or the hidden prompt, so only run and list skip it.
    if ($Command -in 'run', 'list', 'fields') { $Window = $false }
}
if ($Stdin) {
    # The value comes from the program piping into this call, which a new window cannot see.
    if ($Command -ne 'new') { Write-Host '-Stdin works with new only.'; exit 5 }
    if (-not ((Hold-Exists) -and (Send-Hold @{ op = 'ping' }))) { Write-Host '-Stdin needs a held vault. Run first: bw.ps1 hold'; exit 1 }
    $Window = $false
}

if ($Window) {
    # The window runs this script through -Command and `&`: with -File, PowerShell takes the `--`
    # before the command for a parameter and the window closes at once (2026-11-12, deploying the glass).
    $sq = { param($s) "'" + ($s -replace "'", "''") + "'" }
    $parts = @('&', (& $sq $PSCommandPath), $Command, '-Hold')
    foreach ($k in 'Name', 'Username', 'Url', 'Notes', 'Pattern', 'Env', 'UserEnv') {
        if ($PSBoundParameters.ContainsKey($k)) { $parts += "-$k"; $parts += (& $sq $PSBoundParameters[$k]) }
    }
    if ($Prompt) { $parts += '-Prompt' }
    if ($Empty) { $parts += '-Empty' }
    if ($Rest) { $parts += '--'; $parts += ($Rest | ForEach-Object { & $sq $_ }) }
    $parts += '; exit $LASTEXITCODE'
    # The command goes Base64-encoded, so no quoting is lost on the way to the new window.
    $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($parts -join ' '))
    # The same PowerShell this runs in: pwsh (7) where it is installed, else Windows PowerShell.
    $p = Start-Process (Get-Process -Id $PID).Path -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', $enc) -Wait -PassThru
    exit $p.ExitCode
}

function Done([int]$code, [string]$msg) {
    if ($msg) { Write-Host $msg }
    if ($Hold) { Write-Host 'The window closes in five seconds.'; Start-Sleep -Seconds 5 }
    exit $code
}

function Status { ((bw status 2>$null) | ConvertFrom-Json).status }

function Unlock {
    # A held vault first: the key from the window, no password, and no lock afterwards.
    $h = Send-Hold @{ op = 'session' }
    if ($h -and $h.ok -and $h.session) {
        $env:BW_SESSION = $h.session; $h = $null; $script:Held = $true
        # A key the window still holds can be dead: another `bw unlock` or `bw lock` on the computer ends it.
        # bw then asks for the password on every call and lists nothing, so say it (2026-11-24, an empty list).
        if ((Status) -ne 'unlocked') { Remove-Item Env:BW_SESSION -ErrorAction SilentlyContinue; Done 1 'The held vault''s key no longer works (another unlock or lock ended it). Close the "Bitwarden held open" window and run bw.ps1 hold again.' }
        bw sync 2>$null | Out-Null
        return
    }
    $st = Status
    if ($st -eq 'unauthenticated') { Done 1 'Not logged in to Bitwarden. Run first: bw login' }
    $sec = Read-Host 'Bitwarden master password (hidden)' -AsSecureString
    $env:BW_TOOL_PW = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    try { $env:BW_SESSION = (bw unlock --passwordenv BW_TOOL_PW --raw 2>$null) }
    finally { Remove-Item Env:BW_TOOL_PW -ErrorAction SilentlyContinue; $sec = $null }
    if (-not $env:BW_SESSION) { Done 1 'Bitwarden was not unlocked (wrong password?).' }
    bw sync 2>$null | Out-Null
}

function Lock {
    # A held vault stays open: this call only forgets the key. `bw lock` would end the window's session too.
    if (-not $script:Held) { bw lock 2>$null | Out-Null }
    Remove-Item Env:BW_SESSION -ErrorAction SilentlyContinue
}

function New-HoldServer {
    # Only this Windows user may open the pipe.
    $sec = [IO.Pipes.PipeSecurity]::new()
    $me = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $sec.AddAccessRule([IO.Pipes.PipeAccessRule]::new($me, [IO.Pipes.PipeAccessRights]::FullControl, [Security.AccessControl.AccessControlType]::Allow))
    $dir = [IO.Pipes.PipeDirection]::InOut; $mode = [IO.Pipes.PipeTransmissionMode]::Byte; $opt = [IO.Pipes.PipeOptions]::Asynchronous
    if ('System.IO.Pipes.NamedPipeServerStreamAcl' -as [type]) {
        return [IO.Pipes.NamedPipeServerStreamAcl]::Create($PipeName, $dir, 1, $mode, $opt, 0, 0, $sec)
    }
    return [IO.Pipes.NamedPipeServerStream]::new($PipeName, $dir, 1, $mode, $opt, 0, 0, $sec)
}

function Serve-Hold {
    $host.UI.RawUI.WindowTitle = 'Bitwarden held open'
    $idle = [TimeSpan]::FromHours($IdleHours); $last = Get-Date; $calls = 0
    Write-Host ''
    Write-Host 'The vault is unlocked and held open for the agents on this computer.' -ForegroundColor Green
    Write-Host "Close the window (or run bw.ps1 lock) to lock it. It also locks after $IdleHours hours without use."
    $utf8 = [Text.UTF8Encoding]::new($false)
    try {
        while ($true) {
            $srv = New-HoldServer
            try {
                $t = $srv.WaitForConnectionAsync()
                while (-not $t.Wait(30000)) {
                    if (((Get-Date) - $last) -gt $idle) { Write-Host "No use for $IdleHours hours: locking."; return }
                }
                $r = [IO.StreamReader]::new($srv, $utf8); $w = [IO.StreamWriter]::new($srv, $utf8); $w.AutoFlush = $true
                $req = $r.ReadLine() | ConvertFrom-Json
                switch ($req.op) {
                    'ping'    { $w.WriteLine((@{ ok = $true; calls = $calls; idleMinutes = [int]((Get-Date) - $last).TotalMinutes } | ConvertTo-Json -Compress)) }
                    'session' { $calls++; $last = Get-Date
                                Write-Host "$(Get-Date -Format 'HH:mm') key handed to a bw.ps1 call ($calls)"
                                $w.WriteLine((@{ ok = $true; session = $env:BW_SESSION } | ConvertTo-Json -Compress)) }
                    'lock'    { $w.WriteLine((@{ ok = $true } | ConvertTo-Json -Compress)); Write-Host 'Locking on request.'; return }
                    default   { $w.WriteLine((@{ ok = $false; error = "unknown: $($req.op)" } | ConvertTo-Json -Compress)) }
                }
            } catch { Write-Host "Error in a call: $($_.Exception.Message)" }
            finally { $srv.Dispose() }
        }
    } finally {
        bw lock 2>$null | Out-Null
        Remove-Item Env:BW_SESSION -ErrorAction SilentlyContinue
        Write-Host 'Bitwarden locked.'
        Start-Sleep -Seconds 3
    }
}

function Norm([string]$s) {
    # NFC, one kind of dash, and every space alike (a hard space around the dash hid an item, 2026-11-12).
    (($s.Normalize([Text.NormalizationForm]::FormC) -replace '[‐-―-]', '-') -replace '[\s ​﻿]+', ' ').Trim()
}

function Find-Item([string]$n) {
    # Search on the plain-ASCII start of the name and compare normalised: an "å" stored decomposed
    # (NFD, as a Mac writes it) or another dash never matched exactly (2026-11-12).
    $search = ($n -split '[^\x20-\x7E]')[0].Trim(); if (-not $search) { $search = $n }
    # ForEach-Object unrolls the array: Windows PowerShell's ConvertFrom-Json passes it as one object,
    # so every name was compared at once and several ids went to bw get (2026-11-12).
    $all = @((bw list items --search $search 2>$null) | ConvertFrom-Json | ForEach-Object { $_ })
    $hits = @($all | Where-Object { (Norm $_.name) -eq (Norm $n) })
    if (-not $hits.Count) {
        # Names only, never values: so a miss can be explained without opening the vault again.
        "$(Get-Date -Format s) '$n' not found; items matching '$search': $(($all | ForEach-Object { $_.name }) -join ' | ')" |
            Add-Content (Join-Path $env:TEMP 'bw-find.log') -Encoding UTF8
    }
    if ($hits.Count -gt 1) { Lock; Done 2 "There are $($hits.Count) items named '$n'. Rename one of them in Bitwarden." }
    if ($hits.Count -eq 1) { return $hits[0] }
    return $null
}

function Read-Value {
    if ($Prompt) {
        $s = Read-Host 'Paste the value (hidden)' -AsSecureString
        $v = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
    } else {
        $v = Get-Clipboard -Raw
        Set-Clipboard -Value $null
    }
    if ($v) { $v = $v.Trim() }
    if (-not $v) { Lock; Done 3 'No value. Copy it first (or run with -Prompt).' }
    if ($Pattern -and $v -notmatch $Pattern) { Lock; Done 3 "The value does not match the pattern $Pattern. Nothing saved." }
    return $v
}

function Save-Json($obj, [string[]]$bwArgs) {
    $json = $obj | ConvertTo-Json -Depth 10 -Compress
    $enc = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
    $out = $enc | bw @bwArgs 2>$null
    $json = $null; $enc = $null
    return $out
}

function Need-Name { if (-not $Name) { Done 5 "-Name is needed for '$Command'." } }

switch ($Command) {
    'status' { if (Send-Hold @{ op = 'ping' }) { Write-Host 'held' } else { Write-Host (Status) }; exit 0 }
    'lock'   { if (Send-Hold @{ op = 'lock' }) { Done 0 'Bitwarden locked (the window that held the vault closes).' }; Lock; Done 0 'Bitwarden locked.' }
    'hold'   {
        # Here inside the window (-Hold): unlock once, then serve until closed, locked or idle.
        if ((Hold-Exists) -and (Send-Hold @{ op = 'ping' })) { Done 0 'The vault is already held open in another window.' }
        Unlock
        Serve-Hold
        exit 0
    }
}

if ($Command -notin 'list', 'hold') { Need-Name }

Unlock
try {
    switch ($Command) {
        'list' {
            $listArgs = @('list', 'items'); if ($Name) { $listArgs += @('--search', $Name) }
            $items = @((bw @listArgs 2>$null) | ConvertFrom-Json | ForEach-Object { $_ })
            $items | ForEach-Object { $_.name } | Sort-Object | ForEach-Object { Write-Host $_ }
            Done 0 ''
        }
        'fields' {
            # Which parts an item has, never their values: so 'Item#field' in run can be written without guessing (2026-11-15).
            $found = Find-Item $Name
            if (-not $found) { Lock; Done 2 "Posten '$Name' finns inte." }
            $l = $found.login
            if ($l.username) { Write-Host 'username (-UserEnv)' }
            if ($l.password) { Write-Host 'password (-Env)' }
            foreach ($f in @($found.fields)) { if ($f.name) { Write-Host "#$($f.name)" } }
            Done 0 ''
        }
        'new' {
            if (Find-Item $Name) { Lock; Done 4 "The item '$Name' already exists. Use: bw.ps1 set -Name '$Name'" }
            $fields = @()
            if ($Stdin) {
                $in = [Console]::In.ReadToEnd() | ConvertFrom-Json
                $value = $in.password
                if ($in.username) { $Username = $in.username }
                if ($in.fields) {
                    $fields = @($in.fields.PSObject.Properties | Where-Object { $null -ne $_.Value } |
                        ForEach-Object { [ordered]@{ name = $_.Name; value = [string]$_.Value; type = 1 } })   # 1 = hidden
                }
                $in = $null
                if (-not $value -and -not $fields.Count) { Lock; Done 3 'Nothing to save on stdin.' }
                if ($Pattern -and $value -notmatch $Pattern) { Lock; Done 3 "The value does not match the pattern $Pattern. Nothing saved." }
            } else {
                $value = if ($Empty) { $null } else { Read-Value }
            }
            $item = [ordered]@{
                type = 1; name = $Name; notes = $Notes; favorite = $false; reprompt = 0
                login = [ordered]@{
                    username = $Username; password = $value
                    uris = @(if ($Url) { [ordered]@{ uri = $Url; match = $null } })
                }
                fields = $fields
            }
            $created = Save-Json $item @('create', 'item')
            $value = $null; $item = $null; $fields = $null
            if (-not $created) { Lock; Done 5 "Bitwarden did not create the item '$Name'." }
            Lock; Done 0 $(if ($Stdin) { "The item '$Name' was created from stdin." } elseif ($Empty) { "The item '$Name' was created without a password. Paste it into Bitwarden." } else { "The item '$Name' was created. The clipboard is cleared." })
        }
        'set' {
            $found = Find-Item $Name
            if (-not $found) { Lock; Done 2 "The item '$Name' does not exist. Use: bw.ps1 new -Name '$Name'" }
            $value = Read-Value
            $full = (bw get item $found.id 2>$null) | ConvertFrom-Json
            if (-not $full.login) { $full | Add-Member -NotePropertyName login -NotePropertyValue ([pscustomobject]@{ username = $null; password = $null; uris = @() }) }
            $full.login.password = $value
            $saved = Save-Json $full @('edit', 'item', $found.id)
            $value = $null; $full = $null
            if (-not $saved) { Lock; Done 5 "Bitwarden did not save '$Name'." }
            Lock; Done 0 "New value saved in '$Name' (the old one is in the item history). The clipboard is cleared."
        }
        'trash' {
            # A revoked key's item goes to the trash, never a hard delete: `bw delete` without --permanent
            # keeps it restorable for 30 days (2026-11-23, the keys that lived in Supabase).
            $found = Find-Item $Name
            if (-not $found) { Lock; Done 2 "The item '$Name' does not exist." }
            bw delete item $found.id 2>$null | Out-Null
            if ($LASTEXITCODE -ne 0) { Lock; Done 5 "Bitwarden did not move '$Name' to the trash." }
            Lock; Done 0 "'$Name' is in Bitwarden's trash (restorable for 30 days)."
        }
        'run' {
            if (-not $Env -or -not $Rest) { Lock; Done 5 'run needs -Env <VAR> and a command after --.' }
            # Every key the job needs in one unlock: -Name 'A;B' -Env 'X;Y', pair by pair, so the person
            # types the master password once for a whole deploy, never once per key (Mårten, 2026-11-12).
            $names = @($Name -split ';' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
            $vars = @($Env -split ';' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
            if ($names.Count -ne $vars.Count) { Lock; Done 5 "run: $($names.Count) items but $($vars.Count) variables." }
            # Empty places are kept, so -UserEnv ';CLIENT_ID' takes the username from the second item only.
            $uvars = @(if ($UserEnv) { $UserEnv -split ';' | ForEach-Object { $_.Trim() } })   # @() outside: one name stays a list, not a string
            if ($uvars.Count -and $uvars.Count -ne $names.Count) { Lock; Done 5 "run: $($names.Count) items but $($uvars.Count) -UserEnv." }
            for ($i = 0; $i -lt $names.Count; $i++) {
                # 'Item#field' takes a custom field instead of the password (a Google refresh token, 2026-11-15).
                $item, $field = $names[$i] -split '#', 2
                $found = Find-Item $item
                if (-not $found) { Lock; Done 2 "The item '$item' does not exist." }
                if ($field) {
                    $value = @($found.fields | Where-Object { $_.name -eq $field })[0].value
                    if (-not $value) { Lock; Done 2 "The item '$item' has no field '$field'." }
                    Set-Item "Env:$($vars[$i])" $value; $value = $null
                } else {
                    Set-Item "Env:$($vars[$i])" $found.login.password   # the item already holds it; no second bw call
                }
                # -UserEnv: the item's username too, for secrets that come in pairs (Cloudflare Access: Client ID + Secret)
                if ($uvars.Count -and $uvars[$i]) { Set-Item "Env:$($uvars[$i])" $found.login.username }   # bw get username came back empty (2026-11-15)
            }
            Lock   # a held vault is not locked, but the key leaves this process before the command starts
            $exe, $cmdArgs = $Rest
            & $exe @cmdArgs
            $code = $LASTEXITCODE
            foreach ($v in $vars) { Remove-Item "Env:$v" -ErrorAction SilentlyContinue }
            foreach ($v in $uvars) { if ($v) { Remove-Item "Env:$v" -ErrorAction SilentlyContinue } }
            exit $code
        }
    }
}
finally {
    Lock
}

# Compiles the DLL and puts it in natives\Nightfarer. This computer's folders (user name included) are stripped from the result.
#   .\native\build.ps1            -> version to distribute
#   .\native\build.ps1 -Trial     -> with the test commands
param([switch]$Trial)
$cargo = if ($env:CARGO_HOME) { $env:CARGO_HOME } else { Join-Path $env:USERPROFILE '.cargo' }
$rustup = if ($env:RUSTUP_HOME) { $env:RUSTUP_HOME } else { Join-Path $env:USERPROFILE '.rustup' }
$env:CARGO_ENCODED_RUSTFLAGS = @("$cargo=cargo", "$rustup=rustup", "$PSScriptRoot=nightfarer" | ForEach-Object { "--remap-path-prefix=$_" }) -join [char]0x1f
Push-Location $PSScriptRoot
try {
    if ($Trial) { cargo build --release --offline --features trial } else { cargo build --release --offline }
    if ($LASTEXITCODE) { throw 'compilation failed' }
    $dll = Join-Path $PSScriptRoot 'target\release\nightfarer.dll'
    $text = [Text.Encoding]::GetEncoding(28591).GetString([IO.File]::ReadAllBytes($dll))
    if ($text.Contains($env:USERPROFILE) -or $text.Contains($PSScriptRoot)) { throw 'the DLL still contains a folder of this computer' }
    Copy-Item $dll (Join-Path $PSScriptRoot '..\natives\Nightfarer\nightfarer.dll') -ErrorAction Stop
    Write-Host "DLL compiled$(if ($Trial) { ' (trial)' })."
} finally { Pop-Location; Remove-Item Env:CARGO_ENCODED_RUSTFLAGS }

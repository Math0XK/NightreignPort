# Compile la DLL et la pose dans natives\Nightfarer. Les dossiers de cet ordinateur (nom d'utilisateur compris) sont retires du fichier produit.
#   .\native\build.ps1            -> version a distribuer
#   .\native\build.ps1 -Essai     -> avec les commandes d'essai
param([switch]$Essai)
$cargo = if ($env:CARGO_HOME) { $env:CARGO_HOME } else { Join-Path $env:USERPROFILE '.cargo' }
$rustup = if ($env:RUSTUP_HOME) { $env:RUSTUP_HOME } else { Join-Path $env:USERPROFILE '.rustup' }
$env:CARGO_ENCODED_RUSTFLAGS = @("$cargo=cargo", "$rustup=rustup", "$PSScriptRoot=nightfarer" | ForEach-Object { "--remap-path-prefix=$_" }) -join [char]0x1f
Push-Location $PSScriptRoot
try {
    if ($Essai) { cargo build --release --offline --features essai } else { cargo build --release --offline }
    if ($LASTEXITCODE) { throw 'compilation impossible' }
    $dll = Join-Path $PSScriptRoot 'target\release\nightfarer.dll'
    $text = [Text.Encoding]::GetEncoding(28591).GetString([IO.File]::ReadAllBytes($dll))
    if ($text.Contains($env:USERPROFILE) -or $text.Contains($PSScriptRoot)) { throw 'la DLL contient encore un dossier de cet ordinateur' }
    Copy-Item $dll (Join-Path $PSScriptRoot '..\natives\Nightfarer\nightfarer.dll') -ErrorAction Stop
    Write-Host "DLL compilee$(if ($Essai) { ' (essai)' })."
} finally { Pop-Location; Remove-Item Env:CARGO_ENCODED_RUSTFLAGS }

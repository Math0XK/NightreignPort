# The mod's window: checks the computer, builds the mod with tools\install.py, then starts it with 2-play.bat. Opened by 1-install.bat.
#   -Probe   -> only says (exit code) whether this computer can show it
#   -Shot    -> draws a page into a picture instead of opening it (for the author): -Shot page1.png -Page 1 -Language fr [-Fake state.json]
param([switch]$Probe, [string]$Shot, [int]$Page = 0, [string]$Language, [string]$Fake)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase, System.Windows.Forms, System.Web.Extensions
if ($Probe) { exit 0 }
. (Join-Path (Split-Path $PSScriptRoot -Parent) 'common.ps1')
Set-Location $ModRoot
$read = { param($name) [IO.File]::ReadAllText((Join-Path $PSScriptRoot $name)) }
$texts = (& $read 'text.json') | ConvertFrom-Json
$w = [Windows.Markup.XamlReader]::Parse((& $read 'window.xaml'))
$ui = @{}; [regex]::Matches((& $read 'window.xaml'), 'x:Name="([A-Z]\w+)"') | ForEach-Object { $n = $_.Groups[1].Value; $ui[$n] = $w.FindName($n) }

$my = @{ choices = Get-Choices; page = 1; state = $null; checking = $null; checked = [datetime]::MinValue; build = $null; look = $null; news = $null; clean = $null; quiet = $true; settled = $false }
$my.lang = if ($Language) { $Language } elseif ($my.choices.language) { $my.choices.language } elseif ([Globalization.CultureInfo]::CurrentUICulture.TwoLetterISOLanguageName -eq 'fr') { 'fr' } else { 'en' }      # Windows' language, until the player chooses
$updater = Join-Path $PSScriptRoot 'updates.ps1'; $canLook = Test-Path $updater      # absent from the version for Nexus Mods
$minutes = 14                                                                      # what the build took on the author's computer

function T($key) { $s = $texts.($my.lang).$key; if ($null -eq $s) { $s = $key }; if ($args.Count) { $s -f $args } else { $s } }
function Show($name, $yes) { $ui[$name].Visibility = if ($yes) { 'Visible' } else { 'Collapsed' } }
function Ask($text, $buttons = 'OK', $icon = 'Information') { [Windows.MessageBox]::Show($w, $text, 'Nightreign Port', $buttons, $icon) }
# A hidden program whose answer is read later, by the clock below: the window never freezes.
function Start-Quiet($file, $arguments) {
    $i = New-Object Diagnostics.ProcessStartInfo $file, $arguments
    $i.UseShellExecute = $false; $i.CreateNoWindow = $true; $i.WorkingDirectory = $ModRoot; $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true
    $i.StandardOutputEncoding = $i.StandardErrorEncoding = New-Object Text.UTF8Encoding $false
    $i.EnvironmentVariables['PYTHONIOENCODING'] = 'utf-8'; $i.EnvironmentVariables['PYTHONUNBUFFERED'] = '1'
    [Diagnostics.Process]::Start($i)
}
function Start-Script($path) { $p = Start-Quiet 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -File `"$path`""; @{ process = $p; out = $p.StandardOutput.ReadToEndAsync(); err = $p.StandardError.ReadToEndAsync() } }

# The title screen's logo and Nightreign's cover, from the pictures Steam keeps on this computer. As in tools\title.py, nothing of the games comes with the mod.
function Get-Picture($app, $name, $width, $height) {
    foreach ($p in Get-SteamLibraries) {
        foreach ($f in Get-ChildItem "$p\appcache\librarycache\$app" -Recurse -Filter $name -ErrorAction SilentlyContinue) {
            $i = New-Object Windows.Media.Imaging.BitmapImage; $i.BeginInit(); $i.CacheOption = 'OnLoad'; $i.UriSource = $f.FullName; $i.EndInit()
            if ($i.PixelWidth -eq $width -and $i.PixelHeight -eq $height) { return $i }
        }
    }
}
try {
    $ui.Cover.Source = Get-Picture 2622380 'library_hero.jpg' 1920 620
    $one = Get-Picture 1245620 'logo.png' 640 98; $two = Get-Picture 2622380 'logo.png' 640 124
    if ($one -and $two) {
        $ui.Logo1.Source = $one; $ui.Logo2.Source = New-Object Windows.Media.Imaging.CroppedBitmap $two, (New-Object Windows.Int32Rect 0, 49, 640, 75)      # without the small "ELDEN RING" above
        Show 'Logo1' $true; Show 'Logo2' $true; Show 'Word1' $false; Show 'Word2' $false
    }
} catch { }

# ---------------------------------------------------------------- texts and pages
function Set-Texts {
    foreach ($l in @('English', 'en'), @('French', 'fr')) { $ui[$l[0]].Foreground = if ($my.lang -eq $l[1]) { '#F0DBAC' } else { '#B4B5BC' }; $ui[$l[0]].FontWeight = if ($my.lang -eq $l[1]) { 'SemiBold' } else { 'Normal' } }
    $ui.Version.Text = T 'version' (Get-ModVersion)
    foreach ($k in 'H1', 'S1', 'P1', 'P2', 'P3', 'Foot') { $ui[$k].Text = T $k.ToLower() }
    $ui.Again.Content = T 'again'; $ui.Stop.Content = T 'stop'; $ui.Retry.Content = T 'retry'; $ui.Back.Content = T 'back'; $ui.NewsGo.Content = T 'see'
    $ui.UpdatesName.Text = T 'updates'; $ui.UpdatesNote.Text = T 'updatesnote'; $ui.LookNow.Content = T 'looknow'; $ui.Settings.Content = T 'settings'; $ui.Report.Content = T 'report'
    if ($my.build -and $my.build.failed) { $ui.H2.Text = T 'h2bad'; $ui.S2.Text = T 's2bad' } else { $ui.H2.Text = T 'h2'; $ui.S2.Text = T 's2' }
    Set-Rows; Set-Play; Set-Page $my.page
}
function Set-Page([int]$n) {
    $my.page = $n
    foreach ($k in 1..3) {
        Show "Page$k" ($k -eq $n); $b = $ui["Go$k"]; $b.Content = T "go$k"
        $b.Foreground = if ($k -eq $n) { '#F3F0E8' } else { '#9A9CA5' }; $b.BorderBrush = if ($k -eq $n) { '#DDBE80' } else { 'Transparent' }
    }
    $busy = $my.build -and -not $my.build.failed
    $ui.Go1.IsEnabled = -not $busy; $ui.Go2.IsEnabled = [bool]$my.build; $ui.Go3.IsEnabled = -not $busy -and $my.state -and $my.state.built -ne 'no'
}

# ---------------------------------------------------------------- 1. get ready
function New-Row($name, $good, $note, $act, $label) {      # $good: yes, no, wait, or maybe (missing but not needed)
    $sign, $tint = switch ($good) { 'yes' { 0xE73E, '#86ACEC' } 'no' { 0xE783, '#F0917C' } 'wait' { 0xE712, '#9A9CA5' } default { 0xE738, '#9A9CA5' } }
    [pscustomobject]@{ Name = $name; Note = $note; Sign = [string][char]$sign; Tint = $tint; Act = $act; Label = $label; Show = $(if ($act) { 'Visible' } else { 'Collapsed' }); Good = $good }
}
function Set-Rows {
    $s = $my.state
    $ui.GamesList.ItemsSource = $ui.ToolsList.ItemsSource = $ui.CoopList.ItemsSource = $null
    if (-not $s) { $ui.Left.Text = T 'looking'; $ui.Build.IsEnabled = $false; $ui.Build.Content = T 'build'; return }
    $list = foreach ($g in 'er', 'nr') {
        $x = $s.$g; $name = (T $g) + $(if ($x.version) { "  $($x.version)" })
        switch ($x.state) {
            'missing' { New-Row $name 'no' (T 'nogame') "pick:$g" (T 'choose') }
            'old' { New-Row $name 'no' (T 'oldgame' $x.version $x.wanted) $(if (-not $x.steam) { "pick:$g" }) (T 'choose') }
            'new' { New-Row $name 'no' (T 'newgame' $x.version $x.wanted) 'open:https://github.com/Math0XK/NightreignPort/releases' (T 'versions') }
            default { New-Row $name 'yes' $(if ($x.steam) { T 'steam' $x.path } else { T 'hand' $x.path }) $(if (-not $x.steam) { "pick:$g" }) (T 'choose') }
        }
    }
    $tool = { param($key, $site) $x = $s.$key; if ($x.state -eq 'ok') { New-Row (T $key) 'yes' $(if ($x.version) { T 'have' $x.version } else { T 'installed' }) } else { New-Row (T $key) 'no' $(if ($x.state -eq 'old') { T "old$key" $x.version } else { T "no$key" }) "open:$site" (T 'site') } }
    $more = @(& $tool 'python' 'https://www.python.org/downloads/windows/')
    if ($s.python.state -ne 'ok') { $more += New-Row (T 'modules') 'wait' (T 'waitpython') } elseif (@($s.python.modules).Count) { $more += New-Row (T 'modules') 'no' (T 'nomodules' ($s.python.modules -join ', ')) 'modules' (T 'copy') } else { $more[0].Note = T 'withmodules' $s.python.version }
    $more += & $tool 'node' 'https://nodejs.org/en/download'
    $more += & $tool 'me3' 'https://github.com/garyttierney/me3/releases'
    if ($s.space -lt 20) { $more += New-Row (T 'space') 'no' (T 'noroom' $s.space) }
    $c = $s.seamless
    $coop = if ($c.here -and $c.password) { New-Row (T 'seamless') 'yes' (T 'ready') 'password' (T 'setpass') } elseif ($c.here) { New-Row (T 'seamless') 'maybe' (T 'nopass') 'password' (T 'setpass') }
        elseif ($c.game) { New-Row (T 'seamless') 'maybe' (T 'ingame') 'bring' (T 'bring') } else { New-Row (T 'seamless') 'maybe' (T 'nocoop') 'open:https://www.nexusmods.com/eldenring/mods/510' (T 'site') }
    $ui.GamesList.ItemsSource = @($list); $ui.ToolsList.ItemsSource = @($more); $ui.CoopList.ItemsSource = @($coop)
    $todo = @(@($list) + @($more) | Where-Object { $_.Good -ne 'yes' -and $_.Good -ne 'wait' }).Count
    $ui.Left.Text = if ($todo -gt 1) { T 'leftn' $todo } elseif ($todo) { T 'left1' } else { T 'left0' $minutes }
    $ui.Build.Content = T $(if ($s.built -eq 'no') { 'build' } else { 'rebuild' }); $ui.Build.IsEnabled = -not $todo -and -not $my.clean -and -not ($my.build -and -not $my.build.failed)
}
function Start-Check { if (-not $my.checking) { $my.checking = Start-Script (Join-Path $PSScriptRoot 'check.ps1'); $ui.Left.Text = T 'looking'; $ui.Again.IsEnabled = $false } }
function Receive-Check($json) {
    $my.state = $json | ConvertFrom-Json; $my.checking = $null; $my.checked = Get-Date; $ui.Again.IsEnabled = $true
    if (-not $my.settled) { $my.settled = $true; $my.page = if ($my.state.built -eq 'no') { 1 } else { 3 } }      # first look: a mod already built opens on Play
    Set-Texts
}
function Invoke-Act($act) {
    switch -Regex ($act) {
        '^open:(.+)' { Start-Process $Matches[1] }
        '^pick:(.+)' {
            $g = $Matches[1]; $d = New-Object Windows.Forms.FolderBrowserDialog; $d.ShowNewFolderButton = $false; $d.Description = T 'pick' (T $g) $Games[$g].exe
            if ($d.ShowDialog() -ne 'OK') { return }
            $found = Resolve-Game $g $d.SelectedPath
            if (-not $found) { [void](Ask (T 'wrong' (T $g) $Games[$g].exe) 'OK' 'Warning'); return }
            $my.choices[$g] = $found; Save-Choices $my.choices; Start-Check
        }
        '^modules' {      # the player runs it: this window installs nothing by itself
            [Windows.Clipboard]::SetText("`"$($my.state.python.exe)`" -m pip install $($my.state.python.modules -join ' ')")
            Start-Process cmd.exe -ArgumentList '/k title Nightreign Port' -WorkingDirectory $env:USERPROFILE; [void](Ask (T 'copied'))
        }
        '^password' { Start-Process notepad.exe "`"$(Join-Path $ModRoot 'natives\SeamlessCoop\ersc_settings.ini')`"" }
        '^bring' { Copy-Item -LiteralPath "$($my.state.er.path)\SeamlessCoop" (Join-Path $ModRoot 'natives') -Recurse; Start-Check }
    }
}

# ---------------------------------------------------------------- 2. build
function Start-Build {
    $a = "tools\install.py --progress"
    foreach ($g in 'er', 'nr') { $a += " --$g `"$($my.state.$g.path)`"" }
    $p = Start-Quiet $my.state.python.exe $a
    $my.build = @{ process = $p; line = $p.StandardOutput.ReadLineAsync(); err = $p.StandardError.ReadToEndAsync(); from = 0.0; to = 0.0; took = 1.0; since = Get-Date; start = Get-Date; step = ''; waiting = $false; failed = $false; share = 0.0 }
    Show 'Working' $true; Show 'Trouble' $false; Show 'Stop' $true; Show 'Retry' $false; Show 'Back' $false; Set-Page 2; Set-Texts
}
function Read-Build {
    $b = $my.build
    while ($b.line.IsCompleted -and $null -ne $b.line.Result) {
        $l = $b.line.Result; $b.line = $b.process.StandardOutput.ReadLineAsync()
        if ($l -match '^@ ([\d.]+) ([\d.]+) ([\d.]+) (.+)$') {
            $n = [Globalization.CultureInfo]::InvariantCulture; $b.from = [double]::Parse($Matches[1], $n); $b.to = [double]::Parse($Matches[2], $n); $b.took = [double]::Parse($Matches[3], $n); $b.step = $Matches[4]; $b.since = Get-Date; $b.waiting = $false
        } elseif ($l -match '^\[WAITING\]') { $b.waiting = $true }
    }
    if ($b.line.IsCompleted -and $b.process.HasExited -and $b.err.IsCompleted) {
        if ($b.process.ExitCode) {
            $b.failed = $true; $ui.Why.Text = $b.err.Result.Trim() -replace '^\[FAILED\]\s*', ''; if (-not $ui.Why.Text) { $ui.Why.Text = "install.py: $($b.process.ExitCode)" }
            Show 'Working' $false; Show 'Trouble' $true; Show 'Stop' $false; Show 'Retry' $true; Show 'Back' $true; Set-Texts
        } else { $my.build = $null; $my.state.built = 'yes'; $my.page = 3; Set-Texts; Start-Check }
        [void]$w.Activate(); return
    }
    Show-Progress
}
function Show-Progress {      # between two steps, the bar moves on by itself, ever slower, and never past the end of the step
    $b = $my.build; $past = ((Get-Date) - $b.since).TotalSeconds / [math]::Max($b.took, 1); $b.share = $b.from + ($b.to - $b.from) * [math]::Min(0.97, $(if ($past -lt 0.8) { $past } else { 1 - 0.2 * [math]::Exp(-($past - 0.8) * 5) }))
    $ui.Share.Text = '{0:0} %' -f [math]::Floor($b.share * 100); $ui.Bar.Width = $b.share * $ui.Bar.Parent.ActualWidth
    $name, $count = $b.step -split ' (?=\()', 2; $ui.Step.Text = if ($b.waiting) { T 'waiting' } elseif ($name) { (T "step:$name") + $(if ($count) { " $count" }) } else { ' ' }
    $spent = ((Get-Date) - $b.start).TotalMinutes; $left = if ($b.share -gt 0.12) { $spent / $b.share * (1 - $b.share) } else { $minutes * (1 - $b.share) }
    $ui.Time.Text = if ($left -lt 0.7) { T 'soon' ([math]::Floor($spent)) } else { T 'time' ([math]::Floor($spent)) ([math]::Ceiling($left)) }
}
function Stop-Build { & taskkill.exe /F /T /PID $my.build.process.Id 2>$null | Out-Null; $my.build = $null      # install.py and the tools it started
    $half = Join-Path $ModRoot '_work\new'; if (Test-Path $half) { $my.clean = Start-Process cmd.exe -ArgumentList "/c rd /s /q `"$half`"" -WindowStyle Hidden -PassThru }      # several GB, erased behind the scenes
}

# ---------------------------------------------------------------- 3. play
function Set-Play {
    $s = $my.state; $ok = $s -and $s.built -eq 'yes'; $coop = $s -and $s.seamless.here -and $s.seamless.password
    $ui.H3.Text = T $(if ($ok) { 'h3' } else { 'h3old' }); $ui.S3.Text = T $(if ($ok) { 's3' } else { 's3old' })
    $ui.Play.Content = T $(if (-not $ok) { 'rebuild' } elseif ($coop) { 'playcoop' } else { 'play' }); $ui.Alone.Content = T 'alone'; Show 'Alone' ($ok -and $coop)
    $ui.Mode.Text = if (-not $ok) { '' } else { T $(if ($coop) { 'modecoop' } elseif ($s.seamless.here) { 'modepass' } else { 'modesolo' }) }
    Show 'UpdatesRow' $canLook; Show 'LookNow' $canLook; $my.quiet = $true; $ui.Updates.IsChecked = [bool]$my.choices.updates; $my.quiet = $false
    if ($my.news) { $ui.NewsText.Text = T $my.news.state $my.news.latest; Show 'News' $true; Show 'NewsGo' ($my.news.state -eq 'newer') }
}
function Start-Game([bool]$solo) { Start-Process cmd.exe -ArgumentList "/c `"`"$(Join-Path $ModRoot '2-play.bat')`"$(if ($solo) { ' -Solo' })`"" -WorkingDirectory $ModRoot; $w.WindowState = 'Minimized' }
function Start-Look([bool]$asked) { if ($canLook -and -not $my.look) { $my.look = Start-Script $updater; $my.look.asked = $asked; $ui.LookNow.IsEnabled = $false } }

# ---------------------------------------------------------------- the hands and the clock
function Stop-Badly($e) { try { New-Item -ItemType Directory -Force (Join-Path $ModRoot '_work') | Out-Null; [IO.File]::WriteAllText((Join-Path $ModRoot '_work\window-error.txt'), "$e`n$($e.ScriptStackTrace)") } catch { }; [void](Ask "$(T 'broken')`n`n$e" 'OK' 'Warning') }
$ui.Go1.Add_Click({ Set-Page 1; Start-Check }); $ui.Go2.Add_Click({ Set-Page 2 }); $ui.Go3.Add_Click({ Set-Page 3 })
$ui.Again.Add_Click({ Start-Check }); $ui.Build.Add_Click({ try { Start-Build } catch { Stop-Badly $_ } }); $ui.Retry.Add_Click({ try { Start-Build } catch { Stop-Badly $_ } })
$ui.Back.Add_Click({ $my.build = $null; Set-Page 1; Set-Texts; Start-Check })
$ui.Stop.Add_Click({ if ((Ask (T 'surestop') 'YesNo' 'Question') -eq 'Yes' -and $my.build) { Stop-Build; Set-Page 1; Set-Texts; Start-Check } })
$ui.Play.Add_Click({ try { if ($my.state.built -eq 'yes') { Start-Game $false } else { Set-Page 1; Start-Check } } catch { Stop-Badly $_ } }); $ui.Alone.Add_Click({ Start-Game $true })
$ui.Settings.Add_Click({ Start-Process notepad.exe "`"$(Join-Path $ModRoot 'natives\Nightfarer\nightfarer.ini')`"" }); $ui.Report.Add_Click({ Start-Process (Join-Path $ModRoot '3-report.bat') -WorkingDirectory $ModRoot })
$ui.LookNow.Add_Click({ Start-Look $true }); $ui.NewsGo.Add_Click({ Start-Process $my.news.url })
$flip = { if (-not $my.quiet) { $my.choices.updates = [bool]$ui.Updates.IsChecked; Save-Choices $my.choices; if ($my.choices.updates) { Start-Look $true } } }
$ui.Updates.Add_Checked($flip); $ui.Updates.Add_Unchecked($flip)
function Set-Language($to) { $my.lang = $my.choices.language = $to; Save-Choices $my.choices; Set-Texts }
$ui.English.Add_Click({ Set-Language 'en' }); $ui.French.Add_Click({ Set-Language 'fr' })
$rows = [Windows.RoutedEventHandler] { param($s, $e) $act = $e.OriginalSource.Tag; if ($act) { try { Invoke-Act $act } catch { Stop-Badly $_ } } }
foreach ($l in 'GamesList', 'ToolsList', 'CoopList') { $ui[$l].AddHandler([Windows.Controls.Primitives.ButtonBase]::ClickEvent, $rows) }
$ui.Small.Add_Click({ $w.WindowState = 'Minimized' }); $ui.Quit.Add_Click({ $w.Close() })
$w.Add_MouseLeftButtonDown({ try { $w.DragMove() } catch { } })
# Back from a website or an installer: look again without being asked.
$w.Add_Activated({ if ($my.page -eq 1 -and $my.state -and ((Get-Date) - $my.checked).TotalSeconds -gt 3) { Start-Check } })
$w.Add_Closing({ param($s, $e) if ($my.build -and -not $my.build.failed) { if ((Ask (T 'surestop') 'YesNo' 'Question') -eq 'Yes') { if ($my.build) { Stop-Build } } else { $e.Cancel = $true } } })
$clock = New-Object Windows.Threading.DispatcherTimer; $clock.Interval = [timespan]::FromMilliseconds(200)
$clock.Add_Tick({ try {
    if ($my.checking -and $my.checking.out.IsCompleted) { $o = $my.checking.out.Result; if ($o.Trim()) { Receive-Check $o } else { $e = $my.checking.err.Result; $my.checking = $null; $ui.Again.IsEnabled = $true; throw $e } }
    if ($my.look -and $my.look.out.IsCompleted) { $asked = $my.look.asked; $r = $my.look.out.Result | ConvertFrom-Json; $my.look = $null; $ui.LookNow.IsEnabled = $true; if ($r -and ($asked -or $r.state -eq 'newer')) { $my.news = $r; Set-Play } }
    if ($my.clean -and $my.clean.HasExited) { $my.clean = $null; Set-Rows }
    if ($my.build -and -not $my.build.failed) { Read-Build }
} catch { $clock.Stop(); Stop-Badly $_; $clock.Start() } })

if ($Shot) {      # a picture of one page, with a state given in a file: nothing is started
    if ($Fake) { $f = [IO.File]::ReadAllText((Resolve-Path $Fake)); $my.settled = $true; $my.page = $Page; Receive-Check $f; if ($my.state.news) { $my.news = $my.state.news; Set-Play } } else { Set-Texts; if ($Page) { Set-Page $Page } }
    if ($my.state.failed) { $my.build = @{ failed = $true }; $ui.Why.Text = $my.state.failed; Show 'Working' $false; Show 'Trouble' $true; Show 'Stop' $false; Show 'Retry' $true; Show 'Back' $true; Set-Texts }
    $body = $w.Content; $w.Content = $null; $body.Resources = $w.Resources; [Windows.Documents.TextElement]::SetFontFamily($body, $w.FontFamily); [Windows.Documents.TextElement]::SetFontSize($body, 14); [Windows.Documents.TextElement]::SetForeground($body, $w.Foreground); $body.Background = $w.Background
    $size = New-Object Windows.Size 860, 780; $lay = { $body.Measure($size); $body.Arrange((New-Object Windows.Rect $size)); $body.UpdateLayout() }; & $lay
    if ($Page -eq 2 -and -not $my.state.failed) { $my.build = @{ from = 0.41; to = 0.47; took = 45; since = (Get-Date).AddSeconds(-20); start = (Get-Date).AddMinutes(-6); step = 'Other outfits (25/50)'; waiting = $false; share = 0 }; Show-Progress; Set-Page 2; & $lay }
    $body.Dispatcher.Invoke([action] { }, 'ApplicationIdle')
    $img = New-Object Windows.Media.Imaging.RenderTargetBitmap 1720, 1560, 192, 192, ([Windows.Media.PixelFormats]::Pbgra32); $img.Render($body)
    $enc = New-Object Windows.Media.Imaging.PngBitmapEncoder; $enc.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($img)); $f = [IO.File]::Create((Join-Path (Get-Location) $Shot)); $enc.Save($f); $f.Close(); exit 0
}
$w.Height = [math]::Min($w.Height, [Windows.SystemParameters]::WorkArea.Height)      # small screens, or large letters
Set-Texts; Start-Check; if ($my.choices.updates) { Start-Look $false }
$clock.Start()
[void]$w.ShowDialog(); $clock.Stop()

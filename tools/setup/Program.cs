// Nightreign Port's window: checks the computer, builds the mod with tools\install.py, changes its settings, and starts it with scripts\2-play.bat.
// Read by tools\setup\window.ps1 each time the window opens: the mod holds no program of its own for it. It installs nothing and never goes online:
// the optional search for a new version is in updates.ps1, which the Nexus Mods version leaves out.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Table = System.Collections.Generic.Dictionary<string, object>;

/// One line of the first page.
public class Row {
    public string Name { get; set; } public string Note { get; set; } public string Sign { get; set; } public string Tint { get; set; }
    public string Act { get; set; } public string Label { get; set; } public bool Todo;
    public Visibility Show { get { return Act == null ? Visibility.Collapsed : Visibility.Visible; } }
}

/// One setting of nightfarer.ini. Kind: 's' switch, 'n' number from 0 to 3, 'k' keyboard key. Missing: what the mod does when the line is not there.
class Option {
    public string Name, Default, Missing; public char Kind; public bool Shared;
    public Option(string name, char kind, string value, string missing, bool shared) { Name = name; Kind = kind; Default = value; Missing = missing; Shared = shared; }
}

/// nightfarer.ini: only the value changes, the comments and the order stay.
class Settings {
    readonly string file;
    public Settings(string path) { file = path; }
    static Regex Line(string name) { return new Regex(@"^([ \t]*" + name + @"[ \t]*=[ \t]*)([^;\r\n]*?)([ \t]*)(;[^\r\n]*)?(?=\r?$)", RegexOptions.Multiline); }
    string Text() { return File.Exists(file) ? File.ReadAllText(file) : ""; }
    public string Get(Option o) {
        var m = Line(o.Name).Matches(Text()); if (m.Count == 0) return o.Missing;
        var v = m[m.Count - 1].Groups[2].Value.Trim();      // like the mod, the last line wins
        return o.Kind == 's' ? (v == "1" ? "yes" : v == "0" ? "no" : v) : v;
    }
    public void Set(string name, string value) {
        var text = Text(); var line = Line(name);
        if (line.IsMatch(text)) text = line.Replace(text, m => {
            var comment = m.Groups[4].Value; int width = m.Groups[2].Length + m.Groups[3].Length;
            return m.Groups[1].Value + (comment == "" ? value : value.PadRight(Math.Max(width, value.Length + 1)) + comment);
        });
        else { var end = text.Contains("\r\n") || text == "" ? "\r\n" : "\n"; text += (text == "" || text.EndsWith("\n") ? "" : end) + name + " = " + value + end; }
        Directory.CreateDirectory(Path.GetDirectoryName(file)); File.WriteAllText(file, text, new UTF8Encoding(false));
    }
}

class Build {
    public Process Process; public double From, To, Took = 1, Share; public DateTime Since = DateTime.Now, Start = DateTime.Now; public string Step = "", File = ""; public bool Waiting, Failed;
}

public class Program {
    const string Releases = "https://github.com/Math0XK/NightreignPort/releases";
    const int Minutes = 14;                     // what the build took on the author's computer
    static string Root;                         // the mod's folder, given by window.ps1
    static readonly JavaScriptSerializer Json = new JavaScriptSerializer();
    static string In(string path) { return Path.Combine(Root, path); }
    /// Windows' own programs, by their full path: by name alone, Windows would first run one of the same name left in the mod's folder.
    static string Sys(string name) { return Path.Combine(Environment.SystemDirectory, name); }
    static readonly string Shell = Sys(@"WindowsPowerShell\v1.0\powershell.exe");

    readonly Window w; readonly Table texts, choices; readonly Settings settings = new Settings(In(@"natives\Nightfarer\nightfarer.ini"));
    readonly string choicesFile = In("_settings.json"), updater = In(@"tools\setup\updates.ps1");
    readonly DispatcherTimer clock = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(200) };
    string lang; int page = 1; Table state, news; bool checking, looking, cleaning, settled, quiet; DateTime seen; Build build; Option waited;

    static readonly string[][] Groups = {      // left column, then right column
        new[] { "move", "climbing", "sprint", "fall_damage", "quick_rest" },
        new[] { "heroes", "revive", "ultimate_invincibility", "carried_spells", "armor_scaling", "infinite_arrows", "unlimited_spirits" },
        new[] { "world", "nightreign_boss_scaling", "relics", "grail_relic_slots", "gauges" },
        new[] { "own", "skill_key", "ultimate_key", "nightreign_title_music", "welcome_message", "log" } };
    static readonly Dictionary<string, Option> Options = new[] {
        new Option("climbing", 's', "yes", "yes", true), new Option("sprint", 's', "yes", "yes", true), new Option("fall_damage", 's', "no", "no", true), new Option("quick_rest", 's', "yes", "no", true),
        new Option("revive", 's', "yes", "yes", true), new Option("ultimate_invincibility", 's', "yes", "yes", true), new Option("carried_spells", 's', "yes", "yes", true),
        new Option("armor_scaling", 's', "yes", "yes", true), new Option("infinite_arrows", 's', "yes", "yes", true), new Option("unlimited_spirits", 's', "yes", "yes", true),
        new Option("nightreign_boss_scaling", 's', "yes", "yes", true), new Option("relics", 's', "yes", "yes", true), new Option("grail_relic_slots", 'n', "3", "3", true), new Option("gauges", 's', "yes", "yes", true),
        new Option("skill_key", 'k', "T", "T", false), new Option("ultimate_key", 'k', "G", "G", false), new Option("nightreign_title_music", 's', "yes", "no", false),
        new Option("welcome_message", 's', "yes", "yes", false), new Option("log", 's', "yes", "no", false) }.ToDictionary(o => o.Name);

    // ---------------------------------------------------------------- start
    [DllImport("user32.dll")] static extern bool AllowSetForegroundWindow(int process);
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] static extern int SetCurrentProcessExplicitAppUserModelID(string name);

    public static int Start(string root, string[] args) {
        Root = root;
        if (!File.Exists(In(@"tools\install.py")) || !File.Exists(In(@"scripts\2-play.bat"))) {      // opened inside the ZIP, or moved out of its folder
            Box(null, "Please extract the whole ZIP into a folder first, then open NightreignPort.bat from there.\n\nVeuillez d'abord extraire tout le ZIP dans un dossier, puis ouvrir NightreignPort.bat depuis celui-ci.", MessageBoxButton.OK, MessageBoxImage.Information);
            return 1;
        }
        bool first; var name = "NightreignPort-" + Root.ToLowerInvariant().Replace('\\', '/');
        using (new Mutex(true, name, out first)) using (var call = new EventWaitHandle(false, EventResetMode.AutoReset, name + "/call")) {      // one window per folder: two builds would spoil each other
            if (!first) { AllowSetForegroundWindow(-1); call.Set(); return 0; }      // the window already open comes forward
            try { new Program().Run(args, call); return 0; }
            catch (Exception e) { Note(e); Box(null, "This window could not be opened. Run \"python tools\\install.py\" in the mod's folder to build the mod, then scripts\\2-play.bat to play.\n\n" + e.Message, MessageBoxButton.OK, MessageBoxImage.Warning); return 1; }
        }
    }
    static string Beside(string name) { return In(@"tools\setup\" + name); }
    static void Note(Exception e) { try { Directory.CreateDirectory(In("_work")); File.WriteAllText(In(@"_work\window-error.txt"), e.ToString()); } catch { } }

    Program() {
        texts = Json.Deserialize<Table>(File.ReadAllText(Beside("text.json"))); w = (Window)XamlReader.Parse(File.ReadAllText(Beside("window.xaml")));
        choices = new Table { { "er", "" }, { "nr", "" }, { "updates", false }, { "language", "" } };
        try { foreach (var c in Json.Deserialize<Table>(File.ReadAllText(choicesFile))) if (choices.ContainsKey(c.Key) && c.Value != null && c.Value.GetType() == choices[c.Key].GetType()) choices[c.Key] = c.Value; } catch { }
        lang = (string)choices["language"];      // Windows' language, until the player chooses
        if (!texts.ContainsKey(lang)) lang = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "fr" ? "fr" : "en";
        try { w.Icon = BitmapFrame.Create(new Uri(Beside("icon.ico")), BitmapCreateOptions.None, BitmapCacheOption.OnLoad); } catch { }
        w.Height = Math.Min(w.Height, SystemParameters.WorkArea.Height);      // small screens, or large letters
        Pictures(); MakeSettings(); Hands();
    }
    void Run(string[] args, WaitHandle call) {
        SetCurrentProcessExplicitAppUserModelID("Math0XK.NightreignPort");      // its own icon in the taskbar, not PowerShell's
        var app = new Application(); app.DispatcherUnhandledException += (s, e) => { e.Handled = true; Broken(e.Exception); };
        SetTexts();
#if TRIAL
        if (args.Length > 0) { Trial(args); if (args[0] == "shot") return; }
#endif
        clock.Tick += (s, e) => { if (build != null && !build.Failed) Progress(); if (call.WaitOne(0)) { if (w.WindowState == WindowState.Minimized) w.WindowState = WindowState.Normal; w.Activate(); } };
        w.Loaded += (s, e) => { clock.Start(); Check(); if ((bool)choices["updates"]) Look(false); };      // not before: the answers must come back to the window's thread
        app.Run(w);
    }

    // ---------------------------------------------------------------- small tools
    T El<T>(string name) where T : class { return (T)w.FindName(name); }
    Button B(string name) { return El<Button>(name); }
    void Say(string name, string text) { El<TextBlock>(name).Text = text; }
    void Show(string name, bool yes) { El<UIElement>(name).Visibility = yes ? Visibility.Visible : Visibility.Collapsed; }
    string T(string key, params object[] a) { object s; if (!((Table)texts[lang]).TryGetValue(key, out s)) s = key; return a.Length > 0 ? string.Format((string)s, a) : (string)s; }
    static object Get(Table t, params string[] path) { object o = t; foreach (var k in path) { var d = o as Table; if (d == null || !d.TryGetValue(k, out o)) return null; } return o; }
    static string Str(Table t, params string[] path) { return Convert.ToString(Get(t, path), CultureInfo.InvariantCulture); }
    static bool Yes(Table t, params string[] path) { return Get(t, path) as bool? == true; }
    static Brush Tint(string color) { return (Brush)new BrushConverter().ConvertFromString(color); }
    void SaveChoices() { File.WriteAllText(choicesFile, Json.Serialize(choices), new UTF8Encoding(false)); }
    void Open(string what, string arguments = "") { Process.Start(new ProcessStartInfo(what, arguments) { WorkingDirectory = Root, UseShellExecute = true }); }
    MessageBoxResult Ask(string text, MessageBoxButton b = MessageBoxButton.OK, MessageBoxImage i = MessageBoxImage.Information) { return Box(w, text, b, i); }
    static MessageBoxResult Box(Window over, string text, MessageBoxButton b, MessageBoxImage i) {
#if TRIAL
        File.AppendAllText(In("asked.txt"), text + "\r\n"); return MessageBoxResult.Yes;
#else
        return over != null && over.IsLoaded ? MessageBox.Show(over, text, "Nightreign Port", b, i) : MessageBox.Show(text, "Nightreign Port", b, i);
#endif
    }
    void Broken(Exception e) { Note(e); Ask(T("broken") + "\n\n" + e.Message, MessageBoxButton.OK, MessageBoxImage.Warning); }
    bool Building { get { return build != null && !build.Failed; } }

    /// A hidden program whose answer is awaited: the window never freezes.
    static Process Quiet(string file, string arguments) {
        var i = new ProcessStartInfo(file, arguments) { UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Root, RedirectStandardOutput = true, RedirectStandardError = true, StandardOutputEncoding = new UTF8Encoding(false), StandardErrorEncoding = new UTF8Encoding(false) };
        // A program installed while the window is open is not yet in this process's PATH: the build must find the same ones as check.ps1.
        i.EnvironmentVariables["Path"] = Environment.GetEnvironmentVariable("Path", EnvironmentVariableTarget.Machine) + ";" + Environment.GetEnvironmentVariable("Path", EnvironmentVariableTarget.User);
        i.EnvironmentVariables["NoDefaultCurrentDirectoryInExePath"] = "1"; i.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8"; i.EnvironmentVariables["PYTHONUNBUFFERED"] = "1"; return Process.Start(i);
    }
    static async Task<Table> Script(string path) {
        using (var p = Quiet(Shell, "-NoProfile -ExecutionPolicy Bypass -File \"" + path + "\"")) {
            var o = p.StandardOutput.ReadToEndAsync(); var e = p.StandardError.ReadToEndAsync(); await Task.WhenAll(o, e);
            if (o.Result.Trim() == "") throw new Exception(Path.GetFileName(path) + ": " + e.Result.Trim());
            return Json.Deserialize<Table>(o.Result);
        }
    }

    // ---------------------------------------------------------------- texts and pages
    /// The title screen's logo and Nightreign's cover, from the pictures Steam keeps on this computer. As in tools\title.py, nothing of the games comes with the mod.
    static BitmapSource Picture(string app, string name, int width, int height) {
        foreach (var place in new[] { new[] { @"HKEY_CURRENT_USER\Software\Valve\Steam", "SteamPath" }, new[] { @"HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath" } }) {
            var steam = Microsoft.Win32.Registry.GetValue(place[0], place[1], null) as string; if (string.IsNullOrEmpty(steam)) continue;
            var folder = Path.Combine(steam.Replace('/', '\\'), @"appcache\librarycache", app); if (!Directory.Exists(folder)) continue;
            foreach (var f in Directory.GetFiles(folder, name, SearchOption.AllDirectories)) {
                var i = new BitmapImage(); i.BeginInit(); i.CacheOption = BitmapCacheOption.OnLoad; i.UriSource = new Uri(f); i.EndInit();
                if (i.PixelWidth == width && i.PixelHeight == height) return i;
            }
        }
        return null;
    }
    void Pictures() {
        try {
            El<Image>("Cover").Source = Picture("2622380", "library_hero.jpg", 1920, 620);
            var one = Picture("1245620", "logo.png", 640, 98); var two = Picture("2622380", "logo.png", 640, 124); if (one == null || two == null) return;
            El<Image>("Logo1").Source = one; El<Image>("Logo2").Source = new CroppedBitmap(two, new Int32Rect(0, 49, 640, 75));      // without the small "ELDEN RING" above
            Show("Logo1", true); Show("Logo2", true); Show("Word1", false); Show("Word2", false);
        } catch { }
    }
    static string Version() { try { return Regex.Match(File.ReadAllText(In(@"native\Cargo.toml")), "^version = \"(.+?)\"", RegexOptions.Multiline).Groups[1].Value; } catch { return "?"; } }
    void SetTexts() {
        foreach (var l in new[] { "en", "fr" }) { var b = B(l == "en" ? "English" : "French"); b.Foreground = Tint(l == lang ? "#F0DBAC" : "#B4B5BC"); b.FontWeight = l == lang ? FontWeights.SemiBold : FontWeights.Normal; }
        foreach (var k in new[] { "H1", "S1", "P1", "P2", "P3", "H4", "S4", "Foot" }) Say(k, T(k.ToLowerInvariant()));
        foreach (var k in new[] { "Again", "Stop", "Retry", "Back", "LookNow", "Report", "Reset", "OpenFile" }) B(k).Content = T(k.ToLowerInvariant());
        B("NewsGo").Content = T("see"); Say("Version", T("version", Version())); Say("Saved", "");
        bool bad = build != null && build.Failed; Say("H2", T(bad ? "h2bad" : "h2")); Say("S2", T(bad ? "s2bad" : "s2"));
        SetRows(); SetPlay(); SetSettings(); SetPage(page);
    }
    void SetPage(int n) {
        page = n; Waited(null);
        for (int k = 1; k <= 4; k++) {
            Show("Page" + k, k == n); var b = B("Go" + k); b.Content = T("go" + k);
            b.Foreground = Tint(k == n ? "#F3F0E8" : "#9A9CA5"); b.BorderBrush = Tint(k == n ? "#DDBE80" : "Transparent");
        }
        B("Go1").IsEnabled = !Building; B("Go2").IsEnabled = build != null; B("Go3").IsEnabled = !Building && state != null && Str(state, "built") != "no";
    }

    // ---------------------------------------------------------------- 1. get ready
    Row Line(string name, string good, string note, string act = null, string label = null) {      // good: yes, no, wait, or maybe (missing but not needed)
        var look = good == "yes" ? new[] { "\uE73E", "#86ACEC" } : good == "no" ? new[] { "\uE783", "#F0917C" } : good == "wait" ? new[] { "\uE712", "#9A9CA5" } : new[] { "\uE738", "#9A9CA5" };
        return new Row { Name = name, Note = note, Sign = look[0], Tint = look[1], Act = act, Label = label, Todo = good == "no" };
    }
    Row Tool(string key, string site) {
        string s = Str(state, key, "state"), v = Str(state, key, "version");
        return s == "ok" ? Line(T(key), "yes", v == "" ? T("installed") : T("have", v)) : Line(T(key), "no", s == "old" ? T("old" + key, v) : T("no" + key), "open:" + site, T("site"));
    }
    string[] Modules { get { var m = Get(state, "python", "modules") as System.Collections.IEnumerable; return m == null || m is string ? new string[0] : m.Cast<object>().Select(x => Convert.ToString(x)).ToArray(); } }
    void SetRows() {
        List<Row> games = new List<Row>(), tools = new List<Row>(), coop = new List<Row>();
        if (state == null) { Say("Left", T("looking")); B("Build").IsEnabled = false; B("Build").Content = T("build"); }
        else {
            foreach (var g in new[] { "er", "nr" }) {
                string s = Str(state, g, "state"), v = Str(state, g, "version"), wanted = Str(state, g, "wanted"), path = Str(state, g, "path"), name = T(g) + (v == "" ? "" : "  " + v), pick = Yes(state, g, "steam") ? null : "pick:" + g;
                games.Add(s == "missing" ? Line(name, "no", T("nogame"), "pick:" + g, T("choose")) : s == "old" ? Line(name, "no", T("oldgame", v, wanted), pick, T("choose"))
                    : s == "new" ? Line(name, "no", T("newgame", v, wanted), "open:" + Releases, T("versions")) : Line(name, "yes", T(pick == null ? "steam" : "hand", path), pick, T("choose")));
            }
            var python = Tool("python", "https://www.python.org/downloads/windows/"); tools.Add(python);
            if (Str(state, "python", "state") != "ok") tools.Add(Line(T("modules"), "wait", T("waitpython")));
            else if (Modules.Length > 0) tools.Add(Line(T("modules"), "no", T("nomodules", string.Join(", ", Modules)), "modules", T("copy")));
            else python.Note = T("withmodules", Str(state, "python", "version"));
            tools.Add(Tool("node", "https://nodejs.org/en/download")); tools.Add(Tool("me3", "https://github.com/garyttierney/me3/releases"));
            double space = Convert.ToDouble(Get(state, "space"), CultureInfo.InvariantCulture); if (space < 20) tools.Add(Line(T("space"), "no", T("noroom", space)));
            bool here = Yes(state, "seamless", "here"), pass = Yes(state, "seamless", "password");
            coop.Add(here ? Line(T("seamless"), pass ? "yes" : "maybe", T(pass ? "ready" : "nopass"), "password", T("setpass"))
                : Yes(state, "seamless", "game") ? Line(T("seamless"), "maybe", T("ingame"), "bring", T("bring")) : Line(T("seamless"), "maybe", T("nocoop"), "open:https://www.nexusmods.com/eldenring/mods/510", T("site")));
            int todo = games.Concat(tools).Count(r => r.Todo); Say("Left", todo > 1 ? T("leftn", todo) : todo == 1 ? T("left1") : T("left0", Minutes));
            B("Build").Content = T(Str(state, "built") == "no" ? "build" : "rebuild"); B("Build").IsEnabled = todo == 0 && !cleaning && !Building;
        }
        El<ItemsControl>("GamesList").ItemsSource = games; El<ItemsControl>("ToolsList").ItemsSource = tools; El<ItemsControl>("CoopList").ItemsSource = coop;
    }
    async void Check() {
        if (checking) return; checking = true; Say("Left", T("looking")); B("Again").IsEnabled = false;
        try {
            state = await Script(In(@"tools\setup\check.ps1")); seen = DateTime.Now;
            if (!settled) { settled = true; if (page == 1) page = Str(state, "built") == "no" ? 1 : 3; }      // first look: a mod already built opens on Play
            SetRows(); SetPlay(); SetPage(page);
        } catch (Exception e) { Broken(e); } finally { checking = false; B("Again").IsEnabled = true; }
    }
    void Act(string act) {
        if (act.StartsWith("open:")) Open(act.Substring(5));
        else if (act.StartsWith("pick:")) {
            string g = act.Substring(5), exe = g == "er" ? "eldenring.exe" : "nightreign.exe";
            using (var d = new System.Windows.Forms.FolderBrowserDialog { ShowNewFolderButton = false, Description = T("pick", T(g), exe) }) {
                if (d.ShowDialog() != System.Windows.Forms.DialogResult.OK) return;
                var found = new[] { d.SelectedPath, Path.Combine(d.SelectedPath, "Game") }.FirstOrDefault(p => File.Exists(Path.Combine(p, exe)));      // the game's folder, or its Game folder
                if (found == null) { Ask(T("wrong", T(g), exe), MessageBoxButton.OK, MessageBoxImage.Warning); return; }
                choices[g] = found.TrimEnd('\\'); SaveChoices(); Check();
            }
        } else if (act == "modules") {      // the player runs it: this window installs nothing by itself
            Clipboard.SetText("\"" + Str(state, "python", "exe") + "\" -m pip install " + string.Join(" ", Modules));
            Process.Start(new ProcessStartInfo(Sys("cmd.exe"), "/k title Nightreign Port") { WorkingDirectory = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile) }); Ask(T("copied"));
        } else if (act == "password") Open(Sys("notepad.exe"), "\"" + In(@"natives\SeamlessCoop\ersc_settings.ini") + "\"");
        else if (act == "bring") { Copy(Path.Combine(Str(state, "er", "path"), "SeamlessCoop"), In(@"natives\SeamlessCoop")); Check(); }
    }
    static void Copy(string from, string to) {
        Directory.CreateDirectory(to); foreach (var f in Directory.GetFiles(from)) File.Copy(f, Path.Combine(to, Path.GetFileName(f)), true);
        foreach (var d in Directory.GetDirectories(from)) Copy(d, Path.Combine(to, Path.GetFileName(d)));
    }

    // ---------------------------------------------------------------- 2. build
    async void StartBuild() {
        var b = new Build { Process = Quiet(Str(state, "python", "exe"), "tools\\install.py --progress --er \"" + Str(state, "er", "path") + "\" --nr \"" + Str(state, "nr", "path") + "\"") }; build = b;
        Trouble(false); page = 2; SetTexts(); var error = b.Process.StandardError.ReadToEndAsync(); string l; var n = CultureInfo.InvariantCulture;
        while ((l = await b.Process.StandardOutput.ReadLineAsync()) != null) {
            var m = Regex.Match(l, @"^@ ([\d.]+) ([\d.]+) ([\d.]+) (.+)$");
            if (m.Success) { b.From = double.Parse(m.Groups[1].Value, n); b.To = double.Parse(m.Groups[2].Value, n); b.Took = double.Parse(m.Groups[3].Value, n); b.Step = m.Groups[4].Value; b.Since = DateTime.Now; b.Waiting = false; }
            else if (l.StartsWith("~ ")) { var f = l.Split(new[] { ' ' }, 4); if (f.Length == 4) b.File = T("file:" + f[1], (f[2] == "er" || f[2] == "nr" ? T(f[2]) + " · " : f[2] == "mod" ? "Mod · " : "") + f[3]); }
            else if (l.StartsWith("[WAITING]")) b.Waiting = true;
        }
        var why = Regex.Replace((await error).Trim(), @"^\[FAILED\]\s*", ""); await Task.Run(() => b.Process.WaitForExit());
        if (build != b) return;      // stopped by the player
        if (b.Process.ExitCode != 0) { b.Failed = true; El<TextBox>("Why").Text = why == "" ? "install.py: " + b.Process.ExitCode : why; Trouble(true); }
        else { build = null; state["built"] = "yes"; page = 3; Check(); }
        SetTexts(); w.Activate();
    }
    void Trouble(bool yes) { Show("Working", !yes); Show("Stop", !yes); Show("Trouble", yes); Show("Retry", yes); Show("Back", yes); }
    void Progress() {      // between two steps, the bar moves on by itself, ever slower, and never past the end of the step
        var b = build; double past = (DateTime.Now - b.Since).TotalSeconds / Math.Max(b.Took, 1), spent = (DateTime.Now - b.Start).TotalMinutes;
        b.Share = b.From + (b.To - b.From) * Math.Min(0.97, past < 0.8 ? past : 1 - 0.2 * Math.Exp(-(past - 0.8) * 5)); var bar = El<Border>("Bar");
        Say("Share", Math.Floor(b.Share * 100) + " %"); bar.Width = b.Share * ((FrameworkElement)bar.Parent).ActualWidth;
        int at = b.Step.IndexOf(" ("); string name = at < 0 ? b.Step : b.Step.Substring(0, at), count = at < 0 ? "" : b.Step.Substring(at);
        Say("Step", b.Waiting ? T("waiting") : name == "" ? " " : T("step:" + name) + count);
        Say("File", b.Waiting ? "" : b.File);
        double left = b.Share > 0.12 ? spent / b.Share * (1 - b.Share) : Minutes * (1 - b.Share);
        Say("Time", left < 0.7 ? T("soon", Math.Floor(spent)) : T("time", Math.Floor(spent), Math.Ceiling(left)));
    }
    async void StopBuild() {      // install.py and the tools it started
        var b = build; build = null; using (var k = Quiet(Sys("taskkill.exe"), "/F /T /PID " + b.Process.Id)) k.WaitForExit(5000);
        var half = In(@"_work\new"); if (!Directory.Exists(half)) return;
        cleaning = true; var rd = Quiet(Sys("cmd.exe"), "/c rd /s /q \"" + half + "\"");      // several GB, erased behind the scenes
        await Task.Run(() => rd.WaitForExit()); cleaning = false; SetRows();
    }

    // ---------------------------------------------------------------- 3. play
    void SetPlay() {
        bool ok = Str(state, "built") == "yes", here = Yes(state, "seamless", "here"), coop = here && Yes(state, "seamless", "password");
        Say("H3", T(ok ? "h3" : "h3old")); Say("S3", T(ok ? "s3" : "s3old")); B("Play").Content = T(!ok ? "rebuild" : coop ? "playcoop" : "play"); B("Alone").Content = T("alone"); Show("Alone", ok && coop);
        Say("Mode", !ok ? "" : T(coop ? "modecoop" : here ? "modepass" : "modesolo")); Show("LookNow", File.Exists(updater));
        if (news != null) { Say("NewsText", T(Str(news, "state"), Str(news, "latest"))); Show("News", true); Show("NewsGo", Str(news, "state") == "newer"); }
    }
    void StartGame(bool solo) { Process.Start(new ProcessStartInfo(Sys("cmd.exe"), "/c \"\"" + In(@"scripts\2-play.bat") + "\"" + (solo ? " -Solo" : "") + "\"") { WorkingDirectory = Root }); w.WindowState = WindowState.Minimized; }
    async void Look(bool asked) {
        if (looking || !File.Exists(updater)) return; looking = true; B("LookNow").IsEnabled = false; if (asked) Say("Saved", T("asking"));
        try { var r = await Script(updater); if (asked || Str(r, "state") == "newer") { news = r; SetPlay(); if (asked) Say("Saved", T(Str(r, "state"), Str(r, "latest"))); } }
        catch (Exception e) { Broken(e); } finally { looking = false; B("LookNow").IsEnabled = true; }
    }

    // ---------------------------------------------------------------- 4. settings
    readonly Dictionary<string, FrameworkElement> hands = new Dictionary<string, FrameworkElement>(); readonly Dictionary<string, TextBlock> names = new Dictionary<string, TextBlock>();
    readonly Dictionary<string, Border> lines = new Dictionary<string, Border>(); readonly Dictionary<string, TextBlock> heads = new Dictionary<string, TextBlock>();

    /// One line: the name, a sign that calls the explanation, and what changes the value. The explanation shows over the whole line.
    void MakeLine(Panel column, string name, char kind) {
        var label = new TextBlock { VerticalAlignment = VerticalAlignment.Center, TextTrimming = TextTrimming.CharacterEllipsis }; names[name] = label;
        var text = new DockPanel(); var info = new TextBlock { Text = "\uE946", FontFamily = (FontFamily)w.FindResource("Icons"), FontSize = 13, Foreground = Tint("#7F8FAE"), Margin = new Thickness(8, 2, 0, 0), VerticalAlignment = VerticalAlignment.Center };
        text.Children.Add(label); text.Children.Add(info); FrameworkElement hand; UIElement content;
        if (kind == 's') {
            var c = new CheckBox { Style = (Style)w.FindResource("Switch"), Content = text }; hand = c; content = c;
            RoutedEventHandler flip = (s, e) => { if (quiet) return; if (name == "updates") { choices["updates"] = c.IsChecked == true; SaveChoices(); Say("Saved", ""); if (c.IsChecked == true) Look(true); } else Change(name, c.IsChecked == true ? "yes" : "no"); };
            c.Checked += flip; c.Unchecked += flip;
        } else {
            var line = new DockPanel { LastChildFill = true };
            if (kind == 'n') {
                var all = new StackPanel { Orientation = Orientation.Horizontal }; hand = all;
                for (int k = 0; k <= 3; k++) { var v = k.ToString(); var r = new RadioButton { Style = (Style)w.FindResource("Segment"), Content = v, Tag = v, GroupName = name }; AutomationProperties.SetAutomationId(r, name + v); r.Checked += (s, e) => { if (!quiet) Change(name, v); }; all.Children.Add(r); }
            } else { var b = new Button { Style = (Style)w.FindResource("Key") }; hand = b; b.Click += (s, e) => Waited(waited == Options[name] ? null : Options[name]); }
            DockPanel.SetDock(hand, Dock.Right); line.Children.Add(hand); line.Children.Add(text); content = line;
        }
        AutomationProperties.SetAutomationId(hand, name); hands[name] = hand;
        var row = new Border { Child = content, Height = 33, BorderThickness = new Thickness(0, 0, 0, 1), BorderBrush = (Brush)w.FindResource("Line"), Background = Brushes.Transparent };
        ToolTipService.SetInitialShowDelay(row, 250); ToolTipService.SetShowDuration(row, 60000); ToolTipService.SetBetweenShowDelay(row, 0); lines[name] = row; column.Children.Add(row);
    }
    void MakeSettings() {
        for (int g = 0; g < Groups.Length; g++) {
            var column = El<StackPanel>(g < 2 ? "SetLeft" : "SetRight"); var head = new TextBlock { Style = (Style)w.FindResource("Part") }; heads[Groups[g][0]] = head; column.Children.Add(head);
            foreach (var n in Groups[g].Skip(1)) MakeLine(column, n, Options[n].Kind);
        }
        if (File.Exists(updater)) MakeLine(El<StackPanel>("SetRight"), "updates", 's');
    }
    string Word(Option o, string v) { return o.Kind == 's' ? T(v == "yes" ? "on" : "off") : v.ToLowerInvariant() == "none" ? T("nokey") : v.ToUpperInvariant(); }
    void SetSettings() {      // read again from the file: it may have been changed by hand
        quiet = true;
        try {
            foreach (var h in heads) h.Value.Text = T("group:" + h.Key);
            foreach (var n in names) {
                Option o; Options.TryGetValue(n.Key, out o); n.Value.Text = T("set:" + n.Key); var tip = T("tip:" + n.Key);
                var foot = T("bydefault", o == null ? T("off") : Word(o, o.Default)) + (o != null && o.Shared ? "  " + T("shared") : "");
                var box = new StackPanel { MaxWidth = 330 }; box.Children.Add(new TextBlock { Text = n.Value.Text, FontWeight = FontWeights.SemiBold, Margin = new Thickness(0, 0, 0, 4), TextWrapping = TextWrapping.Wrap });
                box.Children.Add(new TextBlock { Text = tip, TextWrapping = TextWrapping.Wrap, LineHeight = 19 }); box.Children.Add(new TextBlock { Text = foot, TextWrapping = TextWrapping.Wrap, Foreground = Tint("#DDBE80"), FontSize = 12.5, Margin = new Thickness(0, 6, 0, 0) });
                lines[n.Key].ToolTip = new ToolTip { Content = box }; AutomationProperties.SetName(hands[n.Key], n.Value.Text); AutomationProperties.SetHelpText(hands[n.Key], tip + " " + foot);
                var v = o == null ? null : settings.Get(o); var hand = hands[n.Key];
                if (o == null) ((CheckBox)hand).IsChecked = (bool)choices["updates"];
                else if (o.Kind == 's') ((CheckBox)hand).IsChecked = v == "yes";
                else if (o.Kind == 'n') foreach (RadioButton r in ((StackPanel)hand).Children) r.IsChecked = (string)r.Tag == v;
                else ((Button)hand).Content = Word(o, v);
            }
        } finally { quiet = false; }
    }
    void Change(string name, string value) { try { settings.Set(name, value); Say("Saved", T("saved")); } catch (Exception e) { Broken(e); } SetSettings(); }
    void Waited(Option o) {      // the next key pressed becomes this setting's
        if (waited != null) ((Button)hands[waited.Name]).Content = Word(waited, settings.Get(waited)); waited = o; if (o == null) return;
        ((Button)hands[o.Name]).Content = T("press"); Say("Saved", T("presshelp"));
    }
    void Pressed(object sender, KeyEventArgs e) {
        if (waited == null) return; e.Handled = true; Take(e.Key == Key.System ? e.SystemKey : e.Key);
    }
    void Take(Key k) {
        string v = null;
        if (k == Key.Escape) { Waited(null); Say("Saved", ""); return; }
        if (k >= Key.A && k <= Key.Z) v = k.ToString(); else if (k >= Key.D0 && k <= Key.D9) v = k.ToString().Substring(1); else if (k >= Key.F1 && k <= Key.F12) v = k.ToString(); else if (k == Key.Delete || k == Key.Back) v = "none";
        if (v == null) { Say("Saved", T("presshelp")); return; }
        var o = waited; var other = Options[o.Name == "skill_key" ? "ultimate_key" : "skill_key"];
        if (v != "none" && settings.Get(other).ToUpperInvariant() == v) { Say("Saved", T("taken", v, T("set:" + other.Name))); return; }
        waited = null; Change(o.Name, v);
    }

    // ---------------------------------------------------------------- the hands
    void On(string name, Action what) { B(name).Click += (s, e) => { try { what(); } catch (Exception x) { Broken(x); } }; }
    void Hands() {
        On("Go1", () => { SetPage(1); Check(); }); On("Go2", () => SetPage(2)); On("Go3", () => SetPage(3)); On("Go4", () => { SetSettings(); Say("Saved", ""); SetPage(4); });
        On("Again", Check); On("Build", StartBuild); On("Retry", StartBuild); On("Back", () => { build = null; page = 1; SetTexts(); Check(); });
        On("Stop", () => { if (Ask(T("surestop"), MessageBoxButton.YesNo, MessageBoxImage.Question) == MessageBoxResult.Yes && Building) { StopBuild(); page = 1; SetTexts(); Check(); } });
        On("Play", () => { if (Str(state, "built") == "yes") StartGame(false); else { SetPage(1); Check(); } }); On("Alone", () => StartGame(true));
        On("Report", () => Process.Start(new ProcessStartInfo(Sys("cmd.exe"), "/c \"\"" + In(@"scripts\3-report.bat") + "\"\"") { WorkingDirectory = Root })); On("LookNow", () => Look(true)); On("NewsGo", () => Open(Str(news, "url")));
        On("OpenFile", () => Open(Sys("notepad.exe"), "\"" + In(@"natives\Nightfarer\nightfarer.ini") + "\""));
        On("Reset", () => { if (Ask(T("surereset"), MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return; foreach (var o in Options.Values) settings.Set(o.Name, o.Default); SetSettings(); Say("Saved", T("saved")); });
        Action<string> speak = to => { lang = to; choices["language"] = to; SaveChoices(); SetTexts(); }; On("English", () => speak("en")); On("French", () => speak("fr"));
        On("Small", () => w.WindowState = WindowState.Minimized); On("Quit", w.Close);
        RoutedEventHandler row = (s, e) => { var b = e.OriginalSource as Button; if (b == null || !(b.Tag is string)) return; try { Act((string)b.Tag); } catch (Exception x) { Broken(x); } };
        foreach (var l in new[] { "GamesList", "ToolsList", "CoopList" }) El<ItemsControl>(l).AddHandler(ButtonBase.ClickEvent, row);
        w.PreviewKeyDown += Pressed; w.MouseLeftButtonDown += (s, e) => { if (e.ButtonState == MouseButtonState.Pressed) w.DragMove(); };
        // back from a website, an installer or Notepad: look again without being asked
        w.Activated += (s, e) => { if (page == 4 && waited == null) SetSettings(); if (page == 1 && state != null && (DateTime.Now - seen).TotalSeconds > 3) Check(); };
        w.Closing += (s, e) => { if (!Building) return; if (Ask(T("surestop"), MessageBoxButton.YesNo, MessageBoxImage.Question) == MessageBoxResult.Yes) { if (Building) StopBuild(); } else e.Cancel = true; };
    }

#if TRIAL
    // For the author's tests: "shot file page language [state.json] [tip]" draws a page into a picture; "away title" opens the window off the screen.
    void Trial(string[] a) {
        if (a[0] == "away") { w.WindowStartupLocation = WindowStartupLocation.Manual; w.Left = -6000; w.ShowActivated = false; w.ShowInTaskbar = false; w.Title = a[1];
            clock.Tick += (s, e) => { var f = In("key.txt"); if (!File.Exists(f)) return; var k = File.ReadAllText(f).Trim(); File.Delete(f); if (waited != null) Take((Key)Enum.Parse(typeof(Key), k)); }; return;
        }
        lang = a[3]; settled = true; page = int.Parse(a[2]); if (a.Length > 4) { state = Json.Deserialize<Table>(File.ReadAllText(a[4])); news = Get(state, "news") as Table; }
        if (Str(state, "failed") != "") { build = new Build { Failed = true }; El<TextBox>("Why").Text = Str(state, "failed"); Trouble(true); }
        else if (page == 2) build = new Build { From = 0.41, To = 0.47, Took = 45, Since = DateTime.Now.AddSeconds(-20), Start = DateTime.Now.AddMinutes(-6), Step = "Other outfits (25/50)", File = T("file:write", "Mod · parts/bd_m_5230.partsbnd.dcx") };
        w.WindowStartupLocation = WindowStartupLocation.Manual; w.Left = -6000; w.ShowActivated = false; w.ShowInTaskbar = false; if (a.Length > 6) w.Height = int.Parse(a[6]);
        SetTexts(); w.Show(); if (Building) Progress(); ToolTip t = null;
        if (a.Length > 5 && a[5] != "-") { t = (ToolTip)lines[a[5]].ToolTip; t.PlacementTarget = lines[a[5]]; t.Placement = PlacementMode.Relative; }
        w.Dispatcher.Invoke(new Action(() => { }), DispatcherPriority.ApplicationIdle); Save(w, a[1]);
        if (t != null) { t.IsOpen = true; w.Dispatcher.Invoke(new Action(() => { }), DispatcherPriority.ApplicationIdle); Save(t, a[1] + ".tip.png"); t.IsOpen = false; }
        w.Close();
    }
    static void Save(FrameworkElement e, string file) {
        var i = new RenderTargetBitmap((int)(e.ActualWidth * 2), (int)(e.ActualHeight * 2), 192, 192, PixelFormats.Pbgra32); i.Render(e);
        var c = new PngBitmapEncoder(); c.Frames.Add(BitmapFrame.Create(i)); using (var f = File.Create(file)) c.Save(f);
    }
#endif
}

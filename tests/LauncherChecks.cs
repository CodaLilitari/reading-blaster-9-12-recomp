// Synthetic fixtures only. Never use a real player, installed folder or disc.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Windows.Controls;
using System.Windows.Threading;
using Window = System.Windows.Window;
using Visibility = System.Windows.Visibility;
using RoutedEventArgs = System.Windows.RoutedEventArgs;
using Workshop;

internal class LauncherChecks {
    static void Assert(bool ok, string what) { if (!ok) throw new InvalidOperationException(what); }
    static void Reject(Action a) {
        try { a(); } catch (IOException) { return; }
        throw new InvalidOperationException("Bad input was accepted");
    }

    static string SaveName(string key) {
        switch (key) {
        case "pa": return "Demo.dat";
        case "rb": return @"RBMPlays\Demo.mys";
        case "voc": return @"Records\1.rec";
        default: return @"game\AB3.INI";
        }
    }

    static void CheckBackup(Library lib, string directory) {
        string play = Path.Combine(directory, "play");
        string leaf = SaveName(lib.Info.key);
        string sample = Path.Combine(play, leaf);
        Directory.CreateDirectory(Path.GetDirectoryName(sample));
        Assert(lib.Snapshot(directory) == null, "Unexpected backup of game files");
        File.WriteAllText(sample, "first");
        ControlChecks(lib, play);
        var first = lib.Snapshot(directory);
        Assert(first != null && lib.Snapshot(directory) == first, "Identical backup duplicated");
        var prior = Path.Combine(lib.Root, "backups", first);
        Assert(File.ReadAllText(Path.Combine(prior, leaf)) == "first", "Save was lost");
        Assert(!File.Exists(Path.Combine(prior, lib.Info.game)), "Player in backup");
        File.WriteAllText(sample, "second");
        lib.Restore(first);
        Assert(File.ReadAllText(sample) == "first" && lib.Backups().Length == 2, "Restore or safety copy failed");
        File.WriteAllText(Path.Combine(prior, leaf), "changed");
        Reject(() => lib.Restore(first));
        Reject(() => lib.Restore(@"..\versions"));
        Assert(File.ReadAllText(sample) == "first", "Corrupt backup changed progress");
    }

    static void DiscAndManifest(Library lib) {
        string sample = Path.Combine(lib.Root, "test.bin");
        File.WriteAllText(sample, "mock input");
        Reject(() => lib.Image(sample));
        lib.Info.size = new FileInfo(sample).Length;
        Reject(() => lib.Image(sample)); // correct size, wrong digest
        lib.Info.sha256 = Library.Hash(sample);
        Assert(lib.Image(sample) == sample, "Matching image rejected");
        if (lib.Info.key == "rb") {
            string cue = Path.ChangeExtension(sample, ".cue");
            string index = "FILE \"test.bin\" BINARY\r\n  TRACK 01 MODE2/2352\r\n    INDEX 01 00:00:00\r\n";
            File.WriteAllText(cue, index);
            Assert(lib.Image(cue) == sample, "Single track not recognized");
            File.WriteAllText(cue, index.Replace("test.bin", @"..\test.bin"));
            Reject(() => lib.Image(cue));
            File.WriteAllText(cue, index + " TRACK 02 AUDIO");
            Reject(() => lib.Image(cue));
        }
        string id = "1234abcdef098765";
        string dir = Path.Combine(lib.Root, "versions", id);
        string folder = Path.Combine(dir, "play");
        Directory.CreateDirectory(folder);
        string pointer = Path.Combine(lib.Root, "current.txt");
        Library.Atomic(pointer, "../bad");
        Reject(() => lib.Current());
        Library.Atomic(pointer, id);
        Assert(!lib.Ready(), "Incomplete library considered ready");
        var manifest = new List<string>();
        foreach (string f in new[]{lib.Info.game, "one", "two", "three", "four"}) {
            string path = Path.Combine(folder, f);
            if (f == lib.Info.game)
                File.Copy(Assembly.GetExecutingAssembly().Location, path);
            else File.WriteAllText(path, "synthetic");
            manifest.Add(Library.Hash(path) + "  " + f);
        }
        string list = Path.Combine(dir, "player.sha256");
        File.WriteAllLines(list, manifest);
        Assert(lib.Current() == dir && lib.Ready(), "Pointer failure");
        lib.Verify(dir);
        File.AppendAllLines(list, new[] { Library.Hash(sample) + @"  ..\..\..\test.bin" });
        Reject(() => lib.Verify(dir));
        File.WriteAllLines(list, manifest);
        CheckBackup(lib, dir);
        File.AppendAllText(Path.Combine(folder, "two"), "altered");
        Reject(() => lib.Verify(dir));
    }

    static void Click(Window window, string id) {
        var b = (Button)window.FindName(id);
        Assert(b.IsEnabled, "Inactive button " + id);
        b.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
    }

    static void WaitForPlayer(Window window) {
        var primary = (Button)window.FindName("Primary");
        var frame = new DispatcherFrame();
        var timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(30) };
        var start = System.Diagnostics.Stopwatch.StartNew();
        timer.Tick += delegate {
            if (primary.IsEnabled || start.Elapsed.TotalSeconds > 12)
                frame.Continue = false;
        };
        timer.Start();
        Dispatcher.PushFrame(frame);
        timer.Stop();
        Assert(primary.IsEnabled, "Launcher did not return after play");
    }

    static void ControlChecks(Library lib, string play) {
        // The window is never shown. Exercise the same handlers as a user,
        // with the test assembly standing in for the compiled game.
        var launcher = new Launcher(lib, true, new Preferences());
        var window = (Window)typeof(Launcher).GetField("win",
            BindingFlags.Instance | BindingFlags.NonPublic).GetValue(launcher);
        var zoom = (ComboBox)window.FindName("Zoom");
        var mix = (ComboBox)window.FindName("Mix");
        var light = (CheckBox)window.FindName("Light");
        var backup = (CheckBox)window.FindName("Backup");
        Assert(zoom.SelectedIndex == 0 && mix.SelectedIndex == 0 && light.IsChecked == false,
               "Expected original settings");
        backup.IsChecked = true;
        Click(window, "Enhanced");
        Assert(zoom.SelectedIndex == 1 && mix.SelectedIndex == 1 && light.IsChecked == true &&
               backup.IsChecked == true, "Enhanced preset");
        Click(window, "Original");
        Assert(zoom.SelectedIndex == 0 && mix.SelectedIndex == 0 && light.IsChecked == false &&
               backup.IsChecked == true, "Original preset changed backup preference");
        Click(window, "Pick");
        Assert(((StackPanel)window.FindName("ManagePage")).Visibility == Visibility.Visible, "Open library");
        Click(window, "Reinstall");
        Assert(((TextBlock)window.FindName("Headline")).Text == "Set up again", "Rebuild page");
        Click(window, "Secondary"); // cancel
        Click(window, "Enhanced");
        mix.SelectedIndex = 2;
        Environment.SetEnvironmentVariable("RAVE_TEST", "test-only");
        Click(window, "Primary");
        WaitForPlayer(window);
        string report = Path.Combine(play, "handoff.txt");
        Assert(File.ReadAllText(report) == "night/light//", "Settings were not passed to the player");
        Assert(lib.Backups().Length == 1, "No automatic backup before play");
        Assert(Preferences.Parse(lib.PreferencesFile).sound == 2, "Custom choice lost");
        if (lib.Info.key == "rb") {
            Click(window, "Original");
            Click(window, "Pick");
            Click(window, "Extras");
            WaitForPlayer(window);
            Assert(File.ReadAllText(report) == "original///--parents", "Parent Tips arguments");
        }
    }

    static void CheckLens() {
        var b = Lens.RegionFor(639, 479, 640, 480, 2);
        Assert(b.right == 640 && b.bottom == 480 && b.left == 460 && b.top == 390, "Bottom right");
        b = Lens.RegionFor(1, 1, 640, 480, 3);
        Assert(b.left == 0 && b.top == 0 && b.right == 120 && b.bottom == 60, "Top left");
        var work = new Rectangle(-1280, 0, 1280, 720);
        foreach (var p in new[] { new Point(-10, 700), new Point(-1210, 18) }) {
            var rect = Lens.Place(work, p, 368, 188);
            Assert(work.Contains(rect) && !rect.Contains(p), "Lens placement");
        }
    }

    [STAThread]
    static int Main(string[] args) {
        try {
            string self = Path.GetFileName(Assembly.GetExecutingAssembly().Location);
            if (self == Edition.Read().game) {
                if (!File.Exists("one") || File.ReadAllText("one") != "synthetic") return 2;
                File.WriteAllText("handoff.txt",
                    Environment.GetEnvironmentVariable("SCHOOL_SOUND") + "/" +
                    Environment.GetEnvironmentVariable("SCHOOL_COLOR") + "/" +
                    Environment.GetEnvironmentVariable("RAVE_TEST") + "/" + String.Join(" ", args));
                return 0;
            }
            SynchronizationContext.SetSynchronizationContext(new DispatcherSynchronizationContext());
            CheckLens();
            foreach (var state in new[] { "setup", "working", "ready" }) {
                if (Workshop.Program.Main(new[] { "--preview", state, state + ".png" }) != 0)
                    throw new IOException("Rendering failed");
            }
            var lib = new Library(Edition.Read(), Path.GetFullPath(args[0]));
            Assert(!Directory.Exists(lib.Root), "Fixture already exists");
            using (lib.Lock()) {
                Reject(() => lib.Lock());
                var p = new Preferences { backup=true, color=true, sound=2, zoom=1 };
                lib.SavePreferences(p);
                var q = Preferences.Parse(lib.PreferencesFile);
                Assert(q.Mix == "night" && q.backup && q.color && q.zoom == 1, "Settings not preserved");
                File.WriteAllText(lib.PreferencesFile, "{\"sound\":3}");
                Assert(Preferences.Parse(lib.PreferencesFile).Mix == "original", "Invalid setting persisted");
                DiscAndManifest(lib);
            }
            Console.WriteLine("Launcher checks passed");
            return 0;
        } catch (Exception e) {
            Console.Error.WriteLine(e);
            return 1;
        }
    }
}

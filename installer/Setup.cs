using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.IO.Compression;
using System.Windows.Forms;

static class Setup {
    const string Version = "2.0.0-beta.2";
    [STAThread] static int Main(string[] args) {
        bool test = args.Length == 1 && args[0] == "--test";
        if (args.Length != 0 && !test) return 2;
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string root = test ? Path.GetFullPath("DEDM test install") :
            Path.Combine(local, "Programs", "DEDM", Version);
        try {
            if (Directory.Exists(root) || File.Exists(root))
                throw new IOException("Destination already exists. No files changed.");
            if (!test && MessageBox.Show("Install DEDM " + Version + " for this user?\n\n" + root +
                "\n\nIncludes Python. Requires WebView2. Media tools download on first use. Adds a Start menu shortcut.",
                "DEDM Setup", MessageBoxButtons.OKCancel) != DialogResult.OK) return 2;
            using (var input = Assembly.GetExecutingAssembly().GetManifestResourceStream("application.zip"))
            using (var zip = new ZipArchive(input, ZipArchiveMode.Read))
                zip.ExtractToDirectory(root);
            var start = new ProcessStartInfo(Path.Combine(root, @"runtime\python.exe"),
                "-I -c \"import webview, yt_dlp, manager, engine, formats, media_tools, bridge, direct, convert_ui\"");
            start.WorkingDirectory = root;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            using (var child = Process.Start(start)) {
                child.WaitForExit();
                if (child.ExitCode != 0) throw new Exception("Runtime verification failed.");
            }
            string menu = test ? root : Environment.GetFolderPath(Environment.SpecialFolder.Programs);
            string link = Path.Combine(menu, "DEDM " + Version + ".lnk");
            if (File.Exists(link)) throw new IOException("Start menu shortcut already exists.");
            dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            dynamic shortcut = shell.CreateShortcut(link);
            shortcut.TargetPath = Path.Combine(root, "DEDM.exe");
            shortcut.WorkingDirectory = root;
            shortcut.Save();
            if (!test) MessageBox.Show("Installed. Open DEDM " + Version + " from Start.\n" + root, "DEDM Setup");
            return 0;
        } catch (Exception ex) {
            string message = ex.Message + "\nInstall location: " + root +
                "\nIf a new installation was interrupted, move its folder aside before retrying.";
            Console.Error.WriteLine(message);
            if (!test) MessageBox.Show(message, "DEDM Setup failed");
            return 1;
        }
    }
}

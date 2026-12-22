using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

static class Setup {
    const string Version = "2.0.0-beta.1";
    static void Run(string exe, string args, string folder) {
        var start = new ProcessStartInfo(exe, args);
        start.WorkingDirectory = folder;
        start.UseShellExecute = false;
        using (var child = Process.Start(start)) {
            child.WaitForExit();
            if (child.ExitCode != 0)
                throw new Exception(Path.GetFileName(exe) + " failed (" + child.ExitCode + ").");
        }
    }

    [STAThread] static int Main(string[] args) {
        bool test = args.Length == 1 && args[0] == "--test";
        if (args.Length != 0 && !test) return 2;
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string root = test ? Path.GetFullPath("DEDM test install") :
            Path.Combine(local, "Programs", "DEDM", Version);
        try {
            if (Directory.Exists(root) || File.Exists(root))
                throw new IOException("Destination already exists. No files changed.");
            string py = Path.Combine(local, @"Programs\Python\Launcher\py.exe");
            if (!File.Exists(py)) py = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "py.exe");
            if (!File.Exists(py)) throw new Exception("Install Python 3.12 x64 with the Python Launcher first.");
            if (!test && MessageBox.Show("Install DEDM " + Version + " for this user?\n\n" + root +
                "\n\nRequires WebView2 and Python 3.12 x64. Python packages will download from PyPI. Adds a Start menu shortcut.",
                "DEDM Setup", MessageBoxButtons.OKCancel) != DialogResult.OK) return 2;
            Run(py, "-3.12 -I -c \"import sys; sys.exit(0 if sys.version_info[:2]==(3,12) and sys.maxsize>2**32 else 1)\"",
                Path.GetDirectoryName(py));
            Directory.CreateDirectory(Path.Combine(root, "extension"));
            var app = Assembly.GetExecutingAssembly();
            foreach (string name in app.GetManifestResourceNames()) {
                string file = Path.Combine(root, name);
                using (var input = app.GetManifestResourceStream(name))
                using (var output = new FileStream(file, FileMode.CreateNew)) input.CopyTo(output);
            }
            Console.WriteLine("Creating a private Python environment...");
            Run(py, "-3.12 -I -m venv .venv", root);
            string python = Path.Combine(root, @".venv\Scripts\python.exe");
            Run(python, "-I -m pip --isolated install --disable-pip-version-check --no-input --require-hashes -r windows.lock", root);
            Run(python, "-I -m pip --isolated check", root);
            Run(python, "-E -s -c \"import webview, yt_dlp, imageio_ffmpeg, manager, engine, bridge, direct\"", root);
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

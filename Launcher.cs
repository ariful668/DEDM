using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
static class Launcher {
    [STAThread] static void Main() {
        var root = AppDomain.CurrentDomain.BaseDirectory;
        var exe = Path.Combine(root, @"runtime\pythonw.exe");
        if (!File.Exists(exe)) exe = Path.Combine(root, @".venv\Scripts\pythonw.exe");
        if (!File.Exists(exe)) {
            MessageBox.Show("Run Setup.cmd in the DEDM folder first.", "DEDM");
            return;
        }
        var start = new ProcessStartInfo(exe, "-E -s DEDM.pyw");
        start.WorkingDirectory = root;
        start.UseShellExecute = false;
        using (var app = Process.Start(start)) {
            app.WaitForExit();
            if (app.ExitCode != 0)
                MessageBox.Show("DEDM could not run. Check WebView2 Runtime and reinstall DEDM.", "DEDM");
        }
    }
}

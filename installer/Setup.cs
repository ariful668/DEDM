using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;

sealed class Setup : Form {
    const string Release = "2.0.0-beta.3";
    const string Product = "DEDM - DE Download Manager";
    readonly Label heading = new Label(), body = new Label();
    readonly TextBox folder = new TextBox();
    readonly Button browse = new Button(), back = new Button(), next = new Button(), cancel = new Button();
    readonly CheckBox desktop = new CheckBox(), launch = new CheckBox();
    readonly ProgressBar progress = new ProgressBar();
    int step;
    string destination;
    int result = 2;

    [STAThread] static int Main(string[] args) {
        if (args.Length != 0) {
            if (args.Length != 1 || args[0] != "--test") return 2;
            try {
                Install(Path.GetFullPath("DEDM test install"), true, false, delegate {});
                return 0;
            } catch (Exception ex) {
                Console.Error.WriteLine(ex.Message);
                return 1;
            }
        }
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        using (var wizard = new Setup()) {
            Application.Run(wizard);
            return wizard.result;
        }
    }

    Setup() {
        Text = Product + " Setup";
        Font = new Font("Segoe UI", 10);
        AutoScaleMode = AutoScaleMode.Dpi;
        AutoScaleDimensions = new SizeF(96, 96);
        ClientSize = new Size(620, 410);
        BackColor = Color.White;
        ForeColor = Color.FromArgb(22, 37, 62);
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        var brand = new Label { Text = "   DEDM     /     Windows x64      " + Release,
            Font = new Font(Font, FontStyle.Bold), BackColor = ForeColor,
            ForeColor = Color.FromArgb(135, 247, 222), TextAlign = ContentAlignment.MiddleLeft };
        Place(brand, 0, 0, 620, 54);
        heading.Font = new Font("Segoe UI", 17, FontStyle.Bold);
        Place(heading, 28, 76, 570, 46);
        Place(body, 31, 130, 555, 90);
        folder.ReadOnly = true;
        folder.Text = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                   "Programs", "DEDM", Release);
        Place(folder, 32, 223, 445, 31);
        Place(browse, 486, 219, 103, 34);
        browse.Text = "Browse...";
        browse.Click += delegate {
            using (var picker = new FolderBrowserDialog()) {
                picker.Description = "Choose a local parent folder. Setup adds DEDM\\" + Release + ".";
                if (picker.ShowDialog(this) == DialogResult.OK)
                    folder.Text = Path.Combine(picker.SelectedPath, "DEDM", Release);
            }
        };
        desktop.Text = "Create a desktop shortcut";
        launch.Text = "Launch DE Download Manager";
        launch.Checked = true;
        Place(desktop, 32, 268, 500, 32);
        Place(launch, 32, 268, 500, 32);
        Place(progress, 32, 225, 555, 18);
        Place(new Label { BackColor = Color.Gainsboro }, 0, 333, 620, 1);
        Place(back, 244, 352, 106, 38);
        Place(next, 360, 352, 113, 38);
        Place(cancel, 483, 352, 106, 38);
        back.Text = "&Back";
        cancel.Text = "Cancel";
        next.BackColor = Color.FromArgb(30, 84, 189);
        next.ForeColor = Color.White;
        next.FlatStyle = FlatStyle.Flat;
        next.FlatAppearance.BorderSize = 0;
        back.Click += delegate { Page(0); };
        cancel.Click += delegate { Close(); };
        next.Click += Advance;
        AcceptButton = next;
        CancelButton = cancel;
        FormClosing += delegate(object sender, FormClosingEventArgs e) {
            if (step == 2 && e.CloseReason == CloseReason.UserClosing) e.Cancel = true;
        };
        Page(0);
    }

    void Place(Control control, int x, int y, int w, int h) {
        control.SetBounds(x, y, w, h);
        Controls.Add(control);
    }

    void Page(int index) {
        step = index;
        folder.Visible = browse.Visible = desktop.Visible = back.Visible = index == 1;
        cancel.Visible = index < 2;
        progress.Visible = index == 2;
        launch.Visible = index == 3;
        next.Enabled = index != 2;
        next.Text = new[] {"&Next", "&Install", "Installing", "&Finish"}[index];
        heading.Text = new[] {"Welcome to DEDM Setup", "Choose installation folder",
                              "Installing DEDM", "Installation complete"}[index];
        body.Text = new[] {
            "Install DE Download Manager for your Windows account. Setup includes Python and adds a Start menu shortcut.\n\nThe app needs WebView2. Media tools download on first use.",
            "Choose a private folder you can write to. Setup creates a new version folder and keeps previous installations intact.",
            "Preparing files...",
            "DEDM is ready. Open it from the Start menu or launch it now.\n\n" + destination
        }[index];
        next.Focus();
    }

    async void Advance(object sender, EventArgs e) {
        if (step == 0) { Page(1); return; }
        if (step == 3) {
            if (launch.Checked) {
                try {
                    Process.Start(new ProcessStartInfo(Path.Combine(destination, "DEDM.exe")) {
                        WorkingDirectory = destination, UseShellExecute = false });
                } catch (Exception ex) { MessageBox.Show(this, ex.Message, "Cannot launch DEDM"); }
            }
            Close();
            return;
        }
        if (step != 1) return;
        destination = folder.Text;
        bool shortcut = desktop.Checked;
        progress.Value = 0;
        Page(2);
        try {
            await Task.Run(() => Install(destination, false, shortcut, (amount, message) =>
                Invoke(new Action(() => { progress.Value = amount; body.Text = message; }))));
            result = 0;
            Page(3);
        } catch (Exception ex) {
            result = 1;
            Page(1);
            MessageBox.Show(this, ex.Message + "\n\n" + destination, "DEDM Setup failed",
                MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    static void Install(string root, bool test, bool desktop, Action<int, string> report) {
        if (!test && (new Uri(root).IsUnc || new DriveInfo(Path.GetPathRoot(root)).DriveType == DriveType.Network))
            throw new IOException("Choose a local drive.");
        if (Directory.Exists(root) || File.Exists(root))
            throw new IOException("Destination already exists. Choose a new folder.");
        string name = "DEDM " + Release + ".lnk";
        string menu = Path.Combine(test ? root : Environment.GetFolderPath(Environment.SpecialFolder.Programs), name);
        string icon = desktop ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), name) : null;
        if (File.Exists(menu) || File.Exists(icon))
            throw new IOException("A shortcut already exists. Move it aside before retrying.");
        string staging = Path.Combine(Path.GetDirectoryName(root), ".dedm-" + Guid.NewGuid().ToString("N"));
        report(5, "Extracting the application and isolated Python runtime...");
        try {
            using (var input = Assembly.GetExecutingAssembly().GetManifestResourceStream("application.zip"))
            using (var zip = new ZipArchive(input, ZipArchiveMode.Read))
                zip.ExtractToDirectory(staging);
            report(70, "Checking the runtime and application modules...");
            var start = new ProcessStartInfo(Path.Combine(staging, @"runtime\python.exe"),
                "-I -c \"import webview, yt_dlp, manager, engine, formats, media_tools, bridge, direct, convert_ui\"");
            start.WorkingDirectory = staging;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            using (var child = Process.Start(start)) {
                child.WaitForExit();
                if (child.ExitCode != 0) throw new Exception("Runtime verification failed.");
            }
            report(90, "Creating shortcuts...");
            Directory.Move(staging, root);
        } finally {
            if (Directory.Exists(staging)) Directory.Delete(staging, true);
        }
        try {
            Shortcut(menu, root);
            if (desktop) Shortcut(icon, root);
        } catch (Exception ex) {
            throw new IOException("Files installed. Open DEDM.exe directly. Shortcut failed: " + ex.Message);
        }
        report(100, "Ready.");
    }

    static void Shortcut(string path, string root) {
        if (File.Exists(path)) throw new IOException("Shortcut already exists.");
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic shortcut = shell.CreateShortcut(path);
        shortcut.TargetPath = Path.Combine(root, "DEDM.exe");
        shortcut.WorkingDirectory = root;
        shortcut.Save();
    }
}

import ctypes
import threading
import webview
from manager import Manager, ROOT


def main():
    lock = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\DEDM-Single-Window-v1")
    if ctypes.windll.kernel32.GetLastError() == 183:
        ctypes.windll.user32.MessageBoxW(0, "DEDM is already running.", "DEDM", 0)
        return
    app = Manager()
    def read(name):
        return (ROOT / name).read_text("utf-8-sig")
    html = read("view.html").replace("</style>", read("appearance.css") + "</style>")
    html = html.replace("/*APP*/", read("view.js") + "\n" + read("appearance.js"))
    window = webview.create_window("DEDM - DE Download Manager", html=html, js_api=app,
                                   width=1210, height=790, min_size=(960, 650),
                                   background_color="#0C1426", text_select=True)
    app._window = window
    window.events.closing += app._closing
    window.events.closed += app._shutdown
    threading.Thread(target=app._run, daemon=True).start()
    webview.start(gui="edgechromium", private_mode=True, debug=False)


if __name__ == "__main__":
    main()


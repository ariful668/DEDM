"""Render the desktop view against an offline WebView API fixture."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
html = (root / "view.html").read_text("utf-8-sig").replace(
    "/*APP*/", (root / "view.js").read_text("utf-8-sig"))
mib = 1024**2
rows = [
    dict(name="Northern Lights - Iceland.mp4", profile="Up to 2160p", stage="Downloading",
         done=420*mib, total=768*mib, speed=12*mib, eta=29),
    dict(name="Design resources.zip", profile="Direct file", stage="Paused",
         done=68*mib, total=240*mib),
    dict(name="Acoustic Sessions.mp3", profile="Audio only", stage="Complete", size=16*mib),
    dict(name="Alpine Trails.mp4", profile="Best video", stage="Complete", size=924*mib),
]
for i, row in enumerate(rows):
    row.update(key=str(i), host="example.org", limit="Unlimited")

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chromium")
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_content(html)
    page.evaluate("""rows => {
        window.pywebview={api:{snapshot:()=>({rows,active:1,limit:2,verified:true,
            dest:'Downloads / DEDM',offers:[]})}};
        window.dispatchEvent(new Event('pywebviewready'));
    }""", rows)
    page.wait_for_selector("html[data-ready]")
    page.evaluate("() => { for(let i=0;i<44;i++) graph(8+Math.sin(i*.5)*3+Math.sin(i*2)); }")
    for w, h in [(960, 650), (1210, 790), (1440, 900)]:
        page.set_viewport_size(dict(width=w, height=h))
        assert page.evaluate("""() => ['body','header','.tools','.item','footer'].every(sel=>{
            const e=document.querySelector(sel);return e.scrollWidth<=e.clientWidth;
        })"""), w
        if len(sys.argv)>1 and w==1210:
            page.screenshot(path=sys.argv[1])
    for category, count in [("Video", 2), ("Audio", 1), ("Archives", 1), ("Other", 0), ("", 4)]:
        page.select_option("#category", category)
        assert page.locator(".item").count() == count
    for name, category in [("paper.PDF", "Documents"), ("photo.webp", "Images"), ("x.zip.exe", "Other")]:
        assert page.evaluate("name => categoryOf({name, profile:'Direct file'})", name) == category
    row = page.locator(".item").first
    normal_height = row.bounding_box()["height"]
    page.click("#compact")
    assert row.bounding_box()["height"] < normal_height
    page.click("#compact")
    assert row.bounding_box()["height"] == normal_height
    page.select_option("#sort", "size")
    assert page.locator(".item strong").first.inner_text()=="Alpine Trails.mp4"
    page.keyboard.press("Control+k")
    page.keyboard.type("resources")
    assert page.locator(".item").count()==1
    page.keyboard.press("Control+n")
    page.select_option("#profile", "Up to 4320p")
    assert page.locator("#add").is_visible()
    page.keyboard.press("Escape")
    page.evaluate("""() => {
        const api=window.pywebview.api, original=api.snapshot;
        const offers=[{url:"https://vimeo.com/123",selection:"137+140",label:"1080p"}];
        api.snapshot=()=>({...original(),offers:offers.splice(0)});
        api.enqueue=(...args)=>{window.confirmed=args;return {added:1,skipped:0}};
    }""")
    page.wait_for_selector("#selectedFormat", timeout=4000)
    assert "1080p" in page.locator("#selectedFormat").inner_text()
    assert page.is_disabled("#profile")
    assert not page.evaluate("window.confirmed")
    page.click("#submit")
    assert page.evaluate("window.confirmed[5]")== "137+140"
    assert not errors, errors
    browser.close()
    print("PASS: 3 viewports, category filters, compact rows, sort, search, shortcuts and 4320p selection")
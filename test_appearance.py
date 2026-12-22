"""Offline personalization smoke test with a simulated preferences store."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parent
def read(name):
    return (root / name).read_text("utf-8-sig")

js = read("view.js").replace("/*APPEARANCE_JS*/", "") + "\n" + read("appearance.js")
html = read("view.html").replace("/*APP*/", js).replace("</style>", read("appearance.css") + "</style>")
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chromium")
    page = browser.new_page(viewport={"width":960, "height":650}, color_scheme="light")
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_content(html)
    page.evaluate("""() => {
        window.row={key:'test',host:'example.org',profile:'Direct file',stage:'Paused',size:50};
        window.pywebview={api:{
          appearance:()=>({theme:"system"}),save_appearance:s=>{window.saved=s;return true},
          snapshot:()=>({rows:[row],active:0,limit:2,dest:'Downloads',offers:[]})}};
        window.dispatchEvent(new Event('pywebviewready'));
    }""")
    expect(page.locator("html")).to_have_attribute("data-theme","light")
    page.click("#guide")
    page.click("[data-mode=simple]")
    expect(page.locator(".stats")).to_be_hidden()
    page.click("#dismiss")
    expect(page.locator(".stats")).to_be_visible()
    page.click("#guide")
    page.click("[data-mode=power]")
    page.select_option("#theme","dark")
    page.select_option("#accent","violet")
    page.check("#reduced")
    page.click("#tryTone")
    page.click("#applyStyle")
    expect(page.locator("#appearance")).to_be_hidden()
    assert page.evaluate("saved.reduced && saved.compact && saved.sidebar && saved.accent==='violet'")
    assert page.locator("aside").bounding_box()["width"] < 100
    page.evaluate("row.stage='Complete'")
    expect(page.locator("#toast")).to_have_text("Download complete")
    page.click("#guide")
    page.click("#restore")
    page.click("#applyStyle")
    assert not page.evaluate("saved.sidebar")
    assert not errors, errors
    print("PASS system theme, presets, cancel, accent, reduced effects, completion banner and reset")
    browser.close()

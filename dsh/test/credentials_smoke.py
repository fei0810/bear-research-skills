"""Isolated Web host. Exercise the installed settings surface without model traffic."""
import sys, os, subprocess, json, re, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from ui_smoke import ARCHIVE, OUT, ROOT

def check(page, folder, env, logfile, shots):
    page.set_default_timeout(7500)
    page.get_by_text("继续",exact=True).last.click()
    expect(page.get_by_text("开始使用",exact=True)).to_be_visible()
    page.keyboard.press('Escape')
    page.get_by_text("更多", exact=True).last.click()
    page.get_by_text("设置", exact=True).last.click()
    page.get_by_text("检索资源与密钥",exact=True).last.click()
    section=page.locator('.br-resources')
    expect(section).to_be_visible()
    expect(section.locator('[data-resource]')).to_have_count(7)
    state = folder / ".bear-research"
    path = state / "retrieval-keys.json"
    assert not path.exists()
    page.screenshot(path=str(shots / "settings.png"))
    state.mkdir(exist_ok=True, mode=0o700)
    legacy = state / ".env"
    original = b"# keep\nBEAR_EXA_API_KEYS=FixtureLegacy1,FixtureLegacy2\n"
    legacy.write_bytes(original)
    standalone = ROOT / "skills"
    if len(sys.argv) > 2:
        import zipfile
        with zipfile.ZipFile(sys.argv[2]) as archive:
            archive.extractall(folder / "standalone")
        standalone = folder / "standalone" / "skills"
    suites = {"standalone": standalone,
              "plugin": folder / "host/profiles/web/node_modules/@insightpaper/dsh-bear-research/skills"}
    clean = dict(HOME=str(folder), USERPROFILE=str(folder), PATH=str(folder), LANG="en_US.UTF-8")
    checks = []

    def probe(label, values, full=False):
        for suite, base in suites.items():
            scripts = sorted(base.glob("bear-*/scripts/bear_search.py")) if full else [base / "bear-support/scripts/bear_search.py"]
            assert len(scripts) == (9 if full else 1)
            for script in scripts:
                check = subprocess.run([sys.executable, "-B", str(script), "--check", "--digest"],
                                       env=clean, cwd=folder, capture_output=True, check=True, timeout=15)
                assert b"Fixture" not in check.stdout + check.stderr
                credentials = json.loads(check.stdout)["credentials"]
                sources = credentials["detected_sources"]
                expected = {k: "~/.bear-research/retrieval-keys.json" for k in values}
                if "EXA_API_KEY" not in values:
                    expected["BEAR_EXA_API_KEYS"] = "~/.bear-research/.env"
                assert sources == expected, (label, sources)
                code = ("import os,sys,json;sys.path.insert(0,sys.argv[1]);import bear_search as bs;"
                        "bs.load_credentials();keys=json.load(sys.stdin);"
                        "assert all(os.environ.get(k)==v for k,v in keys.items());"
                        "assert bs.get_exa_keys()[0] == ([keys['EXA_API_KEY']] if 'EXA_API_KEY' in keys "
                        "else ['FixtureLegacy1','FixtureLegacy2'])")
                subprocess.run([sys.executable, "-B", "-c", code, str(script.parent)], input=json.dumps(values),
                               env=clean, text=True, cwd=folder, capture_output=True, check=True, timeout=15)
            checks.append(dict(stage=label, suite=suite, readers=len(scripts), sources=sources))
            assert legacy.read_bytes() == original
        print(label, "OK")

    def row(key):
        return section.locator(f'[data-resource="{key}"]')

    def click(key, label):
        row(key).get_by_role("button", name=label, exact=True).click()

    def put(key, value, replace=False):
        click(key, "更换" if replace else "设置")
        field = row(key).locator('input[type="password"]')
        expect(field).to_have_value("")
        if key != "CROSSREF_MAILTO":
            link = row(key).get_by_role("link")
            expect(link).to_have_attribute("href", re.compile("^https://"))
            expect(link).to_have_attribute("rel", "noopener noreferrer")
        if key == "EXA_API_KEY" and not replace:
            page.screenshot(path=str(shots / "paid-entry.png"))
        field.fill(value)
        if replace:
            field.press("Enter")
        else:
            click(key, "保存")
        expect(row(key).get_by_text("已保存", exact=True)).to_be_visible()
        expect(field).to_have_count(0)
        assert json.loads(path.read_bytes())["keys"][key] == value
        assert (path.stat().st_mode & 0o777) == 0o600

    probe("legacy", {})
    click("EXA_API_KEY", "设置")
    row("EXA_API_KEY").locator("input").fill("FixtureInvalid,Invalid")
    click("EXA_API_KEY", "保存")
    expect(row("EXA_API_KEY").get_by_role("alert")).to_be_visible()
    click("EXA_API_KEY", "取消")
    assert not path.exists()
    saved = {}
    for key in ["EXA_API_KEY", "PARALLEL_API_KEY", "BOHR_ACCESS_KEY", "S2_API_KEY",
                "NCBI_API_KEY", "OPENALEX_API_KEY", "CROSSREF_MAILTO"]:
        saved[key] = "FixtureContact@research.org" if key == "CROSSREF_MAILTO" else "FixtureKey" + key
        put(key, saved[key])
    page.get_by_text("Bear Research", exact=True).last.click()
    expect(section).to_have_count(0)
    page.get_by_text("检索资源与密钥", exact=True).last.click()
    expect(section.get_by_text("已保存", exact=True)).to_have_count(7)
    page.screenshot(path=str(shots / "saved.png"))
    probe("saved", saved, full=True)
    # Model and vendor traffic stay disabled. Only the OS dialog result is simulated.
    def paid_probe(suite, stage):
        code = """
import sys
from unittest.mock import patch
sys.path.insert(0,sys.argv[1])
import bear_evolve as be
be.bs.load_credentials()
stage = sys.argv[2]
assert be.bs.paid_consent_status() == ("enabled" if stage == "reuse" else "ask")
with patch.object(be, "_confirm_paid", return_value="confirmed" if stage == "first" else "declined_or_unavailable") as confirm, patch.object(be.bs,"_pace_host"), patch.object(be.urllib.request,"build_opener") as mock:
    opener = mock.return_value.open
    opener.return_value.__enter__.return_value.status = 200
    opener.return_value.__enter__.return_value.read.return_value = b'{"results":[]}'
    budget = be.PaidBudgetTracker(allow_paid=True, max_searches=2, max_extracts=1)
    if stage == "first":
        be._paid_exa_search("test", budget)
    else:
        be._paid_parallel_search("test", "test", budget)
    assert confirm.call_count == int(stage != "reuse")
    assert opener.call_count == int(stage != "revoked")
"""
        subprocess.run([sys.executable, "-B", "-c", code, str(suites[suite] / "bear-paper-evolve/scripts"), stage],
                       env=clean, cwd=folder, check=True, timeout=15)
        checks.append(dict(suite=suite, consent=stage))
    paid_probe("plugin", "first")
    paid_probe("standalone", "reuse")
    section.get_by_role("button", name="刷新", exact=True).click()
    revoke = section.get_by_role("button", name="撤销授权", exact=True)
    expect(revoke).to_be_visible()
    page.screenshot(path=str(shots / "consent.png"))
    revoke.click()
    expect(revoke).to_have_count(0)
    expect(section.get_by_text("已保存", exact=True)).to_have_count(7)
    paid_probe("standalone", "revoked")
    print("DSH to standalone consent and revocation OK")
    saved["EXA_API_KEY"] = "FixtureReplacement"
    put("EXA_API_KEY", saved["EXA_API_KEY"], replace=True)
    probe("replaced", saved)
    page.emulate_media(color_scheme="dark")
    page.wait_for_timeout(400)
    page.screenshot(path=str(shots / "dark.png"))
    page.set_viewport_size({"width": 410, "height": 860})
    page.wait_for_timeout(400)
    if section.is_visible():
        row("EXA_API_KEY").scroll_into_view_if_needed()
        page.screenshot(path=str(shots / "narrow.png"))
        assert section.evaluate("e=>e.scrollWidth<=e.clientWidth+2")
    page.set_viewport_size({"width": 1250, "height": 860})
    page.emulate_media(color_scheme="light")
    if not section.is_visible():
        page.get_by_text("检索资源与密钥", exact=True).last.click()
    click("EXA_API_KEY", "移除")
    click("EXA_API_KEY", "取消")
    assert json.loads(path.read_bytes())["keys"] == saved
    for key in saved:
        click(key, "移除")
        click(key, "确认移除")
        expect(row(key).get_by_text("本页未设置", exact=True)).to_be_visible()
    assert json.loads(path.read_bytes())["keys"] == {}
    probe("removed", {})
    assert "Fixture" not in page.locator("body").inner_text()
    assert "Fixture" not in page.evaluate("JSON.stringify([localStorage,sessionStorage])")
    assert "Fixture" not in logfile.read_text()
    assert legacy.read_bytes() == original
    (shots / "settings-checks.json").write_text(json.dumps(checks, indent=2))
    print("PASS: 7 fields, private permissions, alias precedence, no plaintext in UI, browser storage or host log")

def main():
    shots=Path(sys.argv[1]).resolve()
    shots.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=OUT, prefix="keys-") as folder:
        env=dict(PATH=os.environ['PATH'],HOME=folder,USERPROFILE=folder,LANG='zh_CN.UTF-8',
                 DSH_HOME=str(Path(folder)/"host"),DSH_AGENTS_HOME=str(Path(folder)/"agents"),DSH_TELEMETRY_DISABLED='1')
        subprocess.run(['dsh','plugin','--profile','web','add','--offline',str(ARCHIVE)],env=env,cwd=folder,check=True,stdout=subprocess.DEVNULL,timeout=60)
        logfile=Path(folder)/'web.log'
        with logfile.open('w') as stream:
            proc=subprocess.Popen(['dsh','web','--no-open','--port','0'],env=env,cwd=folder,stdout=stream,stderr=subprocess.STDOUT)
        try:
            for _ in range(150):
                link=re.search(r"http://127\.0\.0\.1:\d+/\S*",logfile.read_text())
                if link or proc.poll() is not None: break
                time.sleep(.2)
            assert link
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel=os.getenv('BEAR_BROWSER_CHANNEL'))
                p=browser.new_page(locale="zh-CN",viewport={"width":1250,"height":860})
                errors = []
                p.on('pageerror',lambda exc:errors.append(type(exc).__name__))
                p.goto(link.group())
                try: check(p,Path(folder),env,logfile,shots)
                except Exception:
                    p.screenshot(path=str(shots/"failure.png"))
                    raise
                assert not errors, errors
                browser.close()
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)
if __name__=='__main__': main()

"""Optional browser smoke test. Uses the built archive with a disposable DSH profile.
Run after npm test with Playwright for Python, optionally setting BEAR_BROWSER_CHANNEL=msedge.
No key is passed to DSH. This test edits drafts only and never submits a prompt.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeout, expect, sync_playwright
from report_smoke import check_library, seed_library

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out/dsh"
VERSION = json.loads((ROOT / "package.json").read_text())["version"]
ARCHIVE = OUT / "dist" / VERSION / "npm" / f"insightpaper-dsh-bear-research-{VERSION}.tgz"


def check_ui(page, workspace):
    errors = []
    page.on("pageerror", lambda exc: errors.append(type(exc).__name__))
    page.set_default_timeout(8000)
    bar = page.locator(".br-bar")
    settings = page.locator(".br-settings")
    editor = page.locator("[contenteditable=true]").first

    def click(text):
        page.get_by_text(text, exact=True).last.click()

    def clear():
        editor.click()
        page.keyboard.press("Meta+a" if sys.platform == "darwin" else "Control+a")
        page.keyboard.press("Backspace")
        expect(bar.locator("select").first).to_be_visible()

    def select(where, label, value):
        field = where.get_by_label(label, exact=True)
        field.select_option(value)
        expect(field).to_have_value(value)

    def open_preferences():
        click("更多")
        click("设置")
        click("Bear Research")
        expect(settings).to_be_visible()

    click("继续")
    login = page.get_by_text("开始使用", exact=True)
    expect(login).to_be_visible()
    page.keyboard.press("Escape")
    expect(login).to_have_count(0)
    expect(bar).to_have_count(0)
    mode = page.get_by_title("选择新任务的会话模式", exact=True)
    default_mode = mode.inner_text().strip()
    mode.click()
    click("Bear Research 文献调研")
    expect(bar).to_be_visible()
    expect(bar.locator(".br-note")).to_have_text("根据具体问题推荐并使用合适的调研方法。 用中文撰写报告。")
    tasks = bar.get_by_label("调研任务", exact=True).locator("option")
    ids = tasks.evaluate_all("nodes => nodes.map(node => node.value)")
    assert sorted(ids) == sorted(["check", *(f.name for f in (ROOT / "skills").glob("bear-*"))])
    for name in ids:
        select(bar, "调研任务", name)
        click("填入草稿")
        expect(editor).to_contain_text("--check" if name == "check" else name)
        expect(bar.locator("select")).to_have_count(0)
        if name != "check":
            expect(editor).to_contain_text("研究问题或论文信息")
        clear()

    # Check cannot silently turn a research question into a setup request.
    question = "树荫如何影响行人热舒适？"
    select(bar, "调研任务", "check")
    # Use actual insert events so DSH's Lexical editor receives the new document.
    editor.click()
    page.keyboard.insert_text(question)
    expect(editor).to_have_text(question)
    click("填入草稿")
    expect(bar).to_contain_text("请先保存或清空草稿")
    expect(editor).to_have_text(question)
    select(bar, "调研任务", "bear-review")
    select(bar, "检索来源", "open")
    select(bar, "调研范围", "quick")
    # Unsent choices survive a visit to the report center.
    if not page.get_by_text("报告中心", exact=True).count():
        page.get_by_text("更多", exact=True).first.click()
    page.get_by_text("报告中心", exact=True).first.click()
    expect(bar).to_have_count(0)
    page.get_by_role("button", name="返回会话", exact=True).click()
    expect(editor).to_have_text(question)
    for label, value in (("调研任务", "bear-review"), ("检索来源", "open"), ("调研范围", "quick")):
        expect(bar.get_by_label(label, exact=True)).to_have_value(value)
    click("追加要求")
    expect(editor).to_contain_text("仅用公开来源")
    text = editor.inner_text()
    assert text.startswith(question) and "一轮初查" in text and "用中文撰写" in text
    assert text.count("【调研要求】") == 1
    expect(bar.locator("button")).to_have_count(0)

    open_preferences()
    select(settings, "检索来源", "open")
    select(settings, "调研范围", "quick")
    select(settings, "报告语言", "en")
    page.keyboard.press("Escape")
    expect(settings).to_have_count(0)
    page.reload()
    # Restored drafts must not show settings that differ from their actual instructions.
    expect(bar).to_contain_text("调研要求已填入")
    # The host may show its sign-in dialog a moment after the reload.
    try:
        login.wait_for(state="visible", timeout=4000)
    except PlaywrightTimeout:
        pass
    else:
        page.keyboard.press("Escape")
        expect(login).to_have_count(0)
    expect(bar.locator("select")).to_have_count(0)
    assert editor.inner_text() == text
    clear()
    expect(bar.get_by_label("检索来源", exact=True)).to_have_value("open")
    expect(bar.get_by_label("调研范围", exact=True)).to_have_value("quick")
    click("填入草稿")
    expect(editor).to_contain_text("用英文撰写")
    clear()
    open_preferences()
    click("恢复默认")
    expect(settings.get_by_label("报告语言", exact=True)).to_have_value("zh")
    page.keyboard.press("Escape")
    expect(bar.get_by_label("检索来源", exact=True)).to_have_value("auto")
    expect(bar.get_by_label("调研范围", exact=True)).to_have_value("standard")
    page.set_viewport_size({"width": 375, "height": 740})
    expect(bar.get_by_role("button")).to_be_in_viewport()
    assert bar.evaluate("el => el.scrollWidth <= el.clientWidth")
    page.set_viewport_size({"width": 1280, "height": 830})
    click("Bear Research 文献调研")
    click(default_mode)
    expect(bar).to_have_count(0)
    check_library(page, workspace)
    assert not errors, errors
    print("DSH UI passed: 10 skills, setup, append, restored drafts, defaults, narrow viewport, mode switch.")


def smoke():
    with TemporaryDirectory(dir=OUT, prefix="ui-") as folder:
        env = dict(PATH=os.environ["PATH"], HOME=folder, USERPROFILE=folder, LANG="zh_CN.UTF-8",
                   DSH_HOME=str(Path(folder) / "host"), DSH_AGENTS_HOME=str(Path(folder) / "agents"))
        subprocess.run(["dsh", "plugin", "--profile", "web", "add", "--offline", str(ARCHIVE)],
                       env=env, cwd=folder, stdout=subprocess.DEVNULL, check=True, timeout=45)
        workspace = seed_library(ROOT, folder, env)
        log = Path(folder) / "web.log"
        with log.open("w") as stream:
            proc = subprocess.Popen(["dsh", "web", "--no-open", "--port", "0"], cwd=folder, env=env,
                                    stdout=stream, stderr=subprocess.STDOUT)
        try:
            for _ in range(150):
                link = re.search(r"http://127\.0\.0\.1:\d+/\S*", log.read_text())
                if link or proc.poll() is not None:
                    break
                time.sleep(0.2)
            if not link:
                raise RuntimeError("Local DSH Web did not start")
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel=os.getenv("BEAR_BROWSER_CHANNEL"))
                page = browser.new_page(locale="zh-CN", viewport={"width": 1280, "height": 830})
                page.goto(link.group(0))
                check_ui(page, workspace)
                browser.close()
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)


if __name__ == "__main__":
    smoke()

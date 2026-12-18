"""DSH Web UI checks, using disposable workspace records and the installed renderer."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

from playwright.sync_api import expect

# Formatting test only. Preserve adjacent references and ignore scientific notation.
SELECTION = (
    "选段回归样本 2年RFS[E1]，HR10.62[E2][E1]。普通数字 1E3 不是引文。"
    "这里仅测试选段的引用位置和去重逻辑，数字与题录并不对应，不用于说明研究结果或解释临床意义。"
)


DISPLAY = SELECTION.replace("[E2][E1]", "[2, 1]").replace("[E1]", "[1]")


def seed_library(root, folder, env):
    home = Path(env["DSH_HOME"])
    assert home.parent == Path(folder)
    workspace = Path(folder) / "测试 工作区"
    empty = Path(folder) / "空白工作区"
    empty.mkdir()
    fixtures = root / "tests/fixtures"
    specs = json.loads((fixtures / "all_skill_specs.json").read_text())
    installed = home / "profiles/web/node_modules/@insightpaper/dsh-bear-research/skills"
    for name, spec in specs.items():
        if name == "bear-support":
            spec["synthesis"]["themes"][0]["analysis"] = SELECTION
        output = workspace / "报告" / name
        raw = output / ".raw"
        raw.mkdir(parents=True)
        filename = "evolve_raw.json" if name == "bear-paper-evolve" else "common_raw.json"
        shutil.copyfile(fixtures / filename, raw / filename)
        (raw / "report_spec.json").write_text(json.dumps(spec, ensure_ascii=False))
        subprocess.run([os.getenv("PYTHON", sys.executable), "-B", str(installed / name / "scripts/bear_render.py"),
                        "--spec", str(raw / "report_spec.json"), "--out-dir", str(output)],
                       cwd=folder, env=env, check=True, stdout=subprocess.DEVNULL, timeout=20)
        document = (output / "report.html").read_text()
        assert all(old not in document for old in ('class="tok ', 'class="eid-chip', 'class="theme-refs"', 'class="tbars"')), name
        markdown = (output / "report.md").read_text()
        evidence = json.loads(markdown.rsplit("\n```json\n", 1)[1].split("\n```")[0])["evidence"]
        for number, item in enumerate(evidence, 1):
            assert item["citation_number"] == number
            assert f'id="{item["id"]}"' in document and f'class="ref-number">[{number}]' in document, name
    shutil.copytree(workspace / "报告/bear-map", workspace / "待核对样本")
    (workspace / "待核对样本/report.md").write_text("changed")
    (workspace / "报告/bear-map/.raw/common_raw.json").unlink()
    # Pre-register the test folders so neither the browser nor the renderer ever
    # needs access to the user's ordinary default workspace, even on macOS.
    records = {}
    for work in (workspace, empty):
        records[str(uuid.uuid4())] = dict(path=str(work.resolve()), title=work.name, sessionIds=[],
                                         createdAt="2026-12-01T00:00:00Z", updatedAt="2026-12-01T00:00:00Z")
    settings = {"unit": {"name": "workspace", "version": 2}, "tables": {"workspaces": records},
                "global": {"initialized": True, "workspaceIds": list(records), "defaultWorkspaceId": next(iter(records)),
                           "archivedSessionIds": [], "pinnedSessionIds": []}}
    storage = home / "storages"
    storage.mkdir(exist_ok=True)
    with (storage / "workspace.json").open("x") as stream:
        json.dump(settings, stream)
    return workspace


def check_library(page, workspace):
    center = page.locator(".br-center")
    cards = center.locator(".br-item")

    def open_center():
        if not page.get_by_text("报告中心", exact=True).count():
            page.get_by_text("更多", exact=True).first.click()
        page.get_by_text("报告中心", exact=True).first.click()
        expect(center).to_be_visible()

    def select_type(key):
        center.get_by_label("全部类型", exact=True).select_option(key)
        expect(cards).to_have_count(1)

    def button(name):
        return center.get_by_role("button", name=name, exact=True)

    open_center()
    expect(cards).to_have_count(9, timeout=20000)
    center.locator(".br-list summary").click()
    expect(center).to_contain_text("待核对样本")
    center.locator("input").fill("找不到的目录")
    expect(cards).to_have_count(0)
    button("清除筛选").click()
    expect(cards).to_have_count(9)
    select_type("bear-map")
    button("原始证据").click()
    expect(center).to_contain_text("没有可读取的原始检索记录")
    select_type("bear-paper-evolve")
    button("原始证据").click()
    expect(center.locator(".br-source article")).to_have_count(1)
    center.locator(".br-source summary").first.click()
    expect(center.locator(".br-source a").first).to_have_attribute("href", "https://doi.org/10.5555/neurips.2025.001")
    center.get_by_text("查看原始 JSON", exact=True).click()
    expect(center.locator("pre")).to_contain_text("bear_evolve_result")
    button("Markdown").click()
    expect(center.locator("pre")).to_contain_text("bear-paper-evolve")
    center.locator(".br-copy").evaluate("el => window.getSelection().selectAllChildren(el)")
    expect(button("追问选段")).to_be_visible()
    button("清除选段").click()
    expect(button("追问报告")).to_be_visible()
    button("BibTeX").click()
    expect(center.locator("pre")).to_contain_text("10.5555/neurips.2025.001")
    with page.expect_download() as download:
        button("保存文件").click()
    bib = workspace / "报告/bear-paper-evolve/references.bib"
    assert download.value.path().read_bytes() == bib.read_bytes()
    button("阅读报告").click()
    frame = center.locator("iframe").content_frame
    frame.locator("[data-theme-btn=dark]").first.click()
    expect(frame.locator("html")).to_have_attribute("data-theme", "dark")
    button("展开阅读").click()
    expect(center.locator(".br-list")).to_be_hidden()
    button("返回列表").click()
    page.set_viewport_size({"width": 375, "height": 740})
    # A narrow window keeps the open document in view until the reader returns.
    expect(button("追问报告")).to_be_in_viewport()
    button("返回列表").click()
    expect(cards.first).to_be_in_viewport()
    cards.first.click()
    expect(button("追问报告")).to_be_in_viewport()
    button("返回列表").click()
    expect(cards.first).to_be_visible()
    page.set_viewport_size({"width": 1280, "height": 830})
    workspace_picker = center.get_by_label("工作区", exact=True)
    workspace_picker.select_option(label="空白工作区")
    expect(cards).to_have_count(0)
    expect(center).to_contain_text("请先在此工作区打开一个会话")
    workspace_picker.select_option(label=workspace.name)
    expect(cards).to_have_count(1, timeout=15000)
    expect(center.get_by_label("全部类型", exact=True)).to_have_value("bear-paper-evolve")
    select_type("bear-support")
    button("刷新").click()
    expect(cards).to_have_count(1)
    frame = center.locator("iframe").content_frame
    cite = frame.locator(".citation a.eref").first
    expect(cite).to_be_visible()
    assert cite.evaluate("a => getComputedStyle(a).backgroundColor === 'rgba(0, 0, 0, 0)' && getComputedStyle(a).borderWidth === '0px'")
    expect(frame.locator("a.tok, .eid-chip, .theme-refs")).to_have_count(0)
    href = cite.get_attribute("href")
    cite.click()
    expect(frame.locator("details" + href)).to_have_attribute("open", "")
    target = frame.locator("h2").last
    target.scroll_into_view_if_needed()
    frame.locator("html").evaluate("el => el.ownerDocument.defaultView.scrollTo(0,document.body.scrollHeight)")
    page.wait_for_timeout(450)
    offset = frame.locator("html").evaluate("el => window.scrollY")
    assert offset > 100
    button("原始证据").click()
    expect(center.locator(".br-path")).to_contain_text("未核验")
    button("阅读报告").click()
    expect(target).to_be_visible()
    page.wait_for_timeout(450)
    restored = target.evaluate("el => window.scrollY")
    assert abs(restored - offset) < 15, (restored, offset)
    paragraph = frame.locator("p").filter(has_text="选段回归样本")
    preview = center.locator(".br-selection q")
    # The end lies just outside the second link. Do not infer it from the paragraph.
    paragraph.evaluate("""p => {
        const a = p.querySelectorAll('a.eref')
        window.getSelection().setBaseAndExtent(p.firstChild, 0, a[1].parentElement, 0)
    }""")
    expect(preview).to_have_text("选段回归样本 2年RFS[1]，HR10.62")
    paragraph.evaluate("el => window.getSelection().selectAllChildren(el)")
    expect(preview).to_have_text(DISPLAY)
    button("追问选段").click()
    editor = page.locator("[contenteditable=true]").first
    expect(editor).to_contain_text("选段")
    expect(editor).to_contain_text(DISPLAY)
    expect(editor).to_contain_text("【追问报告】")
    draft = editor.inner_text().lower()
    assert draft.count("10.1056/nejmoa2200075") == draft.count("10.1001/jamaoncol.2019.0528") == 1, draft
    assert "10.1016/j.annonc.2024.01.005" not in draft, draft

    # A question about a report must not offer the research task controls.
    bar = page.locator(".br-bar")
    expect(bar).to_contain_text("仅讨论")
    expect(bar.locator("select")).to_have_count(0)
    original = editor.inner_text()
    bar.get_by_role("button", name="回到报告").click()
    expect(cards).to_have_count(1, timeout=15000)
    expect(target).to_be_visible()
    page.wait_for_timeout(400)
    restored = target.evaluate("el => window.scrollY")
    assert abs(restored - offset) < 15, (restored, offset)
    select_type("bear-scoop")
    button("追问报告").click()
    expect(center).to_contain_text("已有未发送的 Bear Research 草稿")
    button("返回会话").click()
    expect(editor).to_be_visible()
    assert editor.inner_text() == original
    folder = workspace / "报告/bear-support"
    moved = workspace / "换目录的报告"
    folder.rename(moved)
    try:
        bar.get_by_role("button", name="回到报告").click()
        expect(center).to_contain_text("原报告已更新或不可用", timeout=15000)
        expect(center.locator("iframe")).to_have_count(0)
        button("重新选择").click()
        expect(cards).to_have_count(9)
    finally:
        moved.rename(folder)
    print("Report center passed: 9 types, integrity, search, raw data, export, mobile, workspace switch, resume, draft protection.")

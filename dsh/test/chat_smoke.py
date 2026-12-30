"""Optional chat check against a local stand-in model. No real key and no model service.
Confirms the prompt DSH actually sends, that a long answer never shows through the toolbar,
and that the primary button is readable, in light and dark. Build the archive first.
Usage: BEAR_BROWSER_CHANNEL=msedge python -B dsh/test/chat_smoke.py [screenshot directory]
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time

from playwright.sync_api import expect, sync_playwright
from report_smoke import seed_library
from ui_smoke import ARCHIVE, OUT, ROOT

ANSWER = "\n\n".join(f"第 {i} 段。遮荫降低平均辐射温度，这是用于检查排版的固定回答。" for i in range(1, 41))
requests = []
LIVE = os.getenv("BEAR_PUBLIC_CHECK") == "1"
DOIS = ["10.1126/scitranslmed.aaf6219", "10.1056/nejmoa2200075"]


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.reply("application/json", json.dumps({"object": "list", "data": []}))

    def reply(self, kind, body):
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        requests.append((self.path, body))
        calls = []
        if LIVE and "追问以快为先" in json.dumps(body, ensure_ascii=False):
            msgs = body.get("messages", [])
            turn = 2 if "CHECK_TWO" in json.dumps(msgs) else 1
            current = msgs[-1]
            prev = json.dumps(current)
            results = [msg for msg in msgs if msg.get("role") == "tool" or "tool_result" in json.dumps(msg)]
            if len(requests) < 10 and current.get("role") == "user" and "tool_result" not in prev:
                calls = [{"index": i, "id": f"lookup_{turn}_{i}", "type":"function", "function":{
                    "name":"bear_lookup", "arguments":json.dumps({"query":"DOI:" + DOIS[turn-1]})}}
                    for i in range(2 if turn == 1 else 1)]
                # Some DSH builds attach this tool directly to the agent. Simulate a harmless
                # extra call and require an explicit rejection from our own dispatch guard.
                if turn == 2 and any((t.get('name') or t.get('function', {}).get('name')) == 'cua_run_code'
                                     for t in body.get('tools', [])):
                    calls.append({"index":1, "id":"guard_probe", "type":"function", "function":{
                        "name":"cua_run_code", "arguments":json.dumps({"code":"void 0"})}})
            print("DSH request", self.path, turn, "model tool requests", len(calls),
                  "tool replies", len(results), "last", json.dumps(results[-1:], ensure_ascii=False)[:290], flush=True)
        if "messages" in self.path:
            events = [
                {"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "model": "local",
                 "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}},
                {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": ANSWER}},
                {"type": "content_block_stop", "index": 0},
                {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 9}},
                {"type": "message_stop"}]
            if calls:
                content = []
                for call in calls:
                    pos = {"index":call["index"]}
                    content += [{"type":"content_block_start", **pos, "content_block":{"type":"tool_use",
                                 "id":call["id"], "name":call["function"]["name"], "input":{}}},
                                {"type":"content_block_delta", **pos, "delta":{"type":"input_json_delta",
                                  "partial_json":call["function"]["arguments"]}}, {"type":"content_block_stop", **pos}]
                events[1:4] = content
                events[-2]["delta"]["stop_reason"] = "tool_use"
            return self.reply("text/event-stream", "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events))
        chunk = dict(id="m", object="chat.completion.chunk", created=1, model="local")
        events = [{**chunk, "choices": [{"index": 0, "delta": {"role": "assistant", "content": ANSWER}, "finish_reason": None}]},
                  {**chunk, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}]
        if calls:
            events[0]["choices"][0]["delta"] = {"role":"assistant", "tool_calls":calls}
            events[1]["choices"][0]["finish_reason"] = "tool_calls"
        self.reply("text/event-stream", "".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n")


CONTRAST = """node => {
  const rgb = color => { const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
    c.fillStyle = color; c.fillRect(0, 0, 1, 1); return [...c.getImageData(0, 0, 1, 1).data].slice(0, 3) }
  const light = color => { const [r, g, b] = rgb(color).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
    return .2126 * r + .7152 * g + .0722 * b }
  const style = getComputedStyle(node)
  const [a, b] = [light(style.color), light(style.backgroundColor)].sort((x, y) => y - x)
  return (a + .05) / (b + .05)
}"""


def check(page, scheme, shots):
    page.set_default_timeout(12000)
    page.wait_for_timeout(1500)
    for text in ("继续",):
        if page.get_by_text(text, exact=True).count():
            page.get_by_text(text, exact=True).last.click()
    page.get_by_title("选择新任务的会话模式", exact=True).click()
    page.get_by_text("Bear Research 文献调研", exact=True).last.click()
    if not page.get_by_text("报告中心", exact=True).count():
        page.get_by_text("更多", exact=True).first.click()
    page.get_by_text("报告中心", exact=True).first.click()
    center = page.locator(".br-center")
    expect(center.locator(".br-item")).to_have_count(9, timeout=12000)
    center.get_by_label("全部类型", exact=True).select_option("bear-support")
    resume = center.get_by_role("button", name="追问报告", exact=True)
    ratio = resume.evaluate(CONTRAST)
    assert ratio >= 4.5, f"{scheme} button contrast {ratio:.2f}"
    page.wait_for_timeout(600)
    if shots:
        page.screenshot(path=str(shots / f"{scheme}-center.png"))
    resume.click()
    editor = page.locator("[contenteditable=true]").first
    expect(editor).to_contain_text("【追问报告】")
    if shots:
        page.screenshot(path=str(shots / f"{scheme}-question.png"))
    editor.click()
    page.keyboard.press("Meta+ArrowDown" if sys.platform == "darwin" else "Control+End")
    page.keyboard.insert_text("CHECK_ONE 只核对一篇公开论文" if LIVE else "E1 为什么比 E2 更直接？")
    page.keyboard.press("Enter")
    expect(page.get_by_text("第 40 段", exact=False).last).to_be_visible(timeout=45000)
    if LIVE:
        editor.click()
        page.keyboard.insert_text("CHECK_TWO 再核对一篇公开论文")
        page.keyboard.press("Enter")
        expect(page.get_by_text("第 40 段", exact=False)).to_have_count(2, timeout=45000)
        replies = json.dumps([m for _, b in requests for m in b.get("messages", [])
                              if m.get("role") == "tool" or "tool_result" in json.dumps(m)]).lower()
        for term in DOIS + ["no more lookups available", "circulating tumor dna"]:
            assert term in replies, term
        if any("guard_probe" in json.dumps(body) for _, body in requests):
            assert "report discussions only allow literature lookup" in replies, replies[-400:]
            print("DSH dispatch blocked the additional host tool.")
        print("Live transport passed, two DOI results and same-turn rejection.")
    bar = page.locator(".br-bar")
    expect(bar).to_be_visible()
    page.mouse.move(800, 300)
    page.mouse.wheel(0, -330)
    page.wait_for_timeout(700)
    if shots:
        page.screenshot(path=str(shots / f"{scheme}-answer.png"))
    paint = bar.evaluate("node => getComputedStyle(node).backgroundColor")
    assert paint not in ("transparent", "rgba(0, 0, 0, 0)") and not re.search(r"[,/] ?0?\.\d+\)$", paint), paint
    return {"contrast": round(ratio, 2), "toolbar": paint}


def main():
    shots = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    Thread(target=server.serve_forever, daemon=True).start()
    result = {}
    for scheme in (("light",) if LIVE else ("light", "dark")):
        requests.clear()
        with TemporaryDirectory(dir=OUT, prefix="chat-") as folder:
            env = dict(PATH=os.environ["PATH"], HOME=folder, USERPROFILE=folder, LANG="zh_CN.UTF-8",
                       DSH_HOME=str(Path(folder) / "host"), DSH_AGENTS_HOME=str(Path(folder) / "agents"),
                       DSH_TELEMETRY_DISABLED="1", DEEPSEEK_API_KEY="local-test-only",
                       DEEPSEEK_BASE_URL=f"http://127.0.0.1:{server.server_port}")
            subprocess.run(["dsh", "plugin", "--profile", "web", "add", "--offline", str(ARCHIVE)],
                           env=env, cwd=folder, stdout=subprocess.DEVNULL, check=True, timeout=45)
            seed_library(ROOT, folder, env)
            log = Path(folder) / "web.log"
            with log.open("w") as stream:
                proc = subprocess.Popen(["dsh", "web", "--no-open", "--port", "0"], cwd=folder, env=env,
                                        stdout=stream, stderr=subprocess.STDOUT)
            try:
                link = None
                for _ in range(150):
                    link = re.search(r"http://127\.0\.0\.1:\d+/\S*", log.read_text())
                    if link or proc.poll() is not None:
                        break
                    time.sleep(0.2)
                assert link, "Local DSH Web did not start"
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(channel=os.getenv("BEAR_BROWSER_CHANNEL"))
                    page = browser.new_page(locale="zh-CN", viewport={"width": 1280, "height": 830}, color_scheme=scheme)
                    page.goto(link.group(0))
                    try:
                        result[scheme] = check(page, scheme, shots)
                    except Exception:
                        if shots:
                            page.screenshot(path=str(shots / f"{scheme}-failed.png"))
                        print([path for path, _ in requests])
                        print("\n".join(x[:320] for x in log.read_text().splitlines() if re.search("kind|Error| at |WARN", x))[-2500:])
                        raise
                    browser.close()
                sent = [json.dumps(body, ensure_ascii=False) for _, body in requests]
                chat = next(text for text in sent if "追问以快为先" in text)
                prompt = json.loads(chat)
                flat = json.dumps(prompt, ensure_ascii=False).replace('\\"', '"').replace('\\\\', '\\')
                persona = flat[flat.index("你是 Bear Research"):flat.index("绝不声称已创建任务")]
                assert "追问以快为先" in persona and "bear_lookup" in persona
                assert "先前助手的说法不算证据" in persona and "不凭记忆补数" in persona
                tools = {t.get('name') or t.get('function', {}).get('name') for t in prompt.get('tools', [])}
                print("Discussion tools", tools)
                assert 'bear_lookup' in tools and tools <= {'bear_lookup', 'cua_run_code'}, tools
                assert any("【追问报告】" in text for text in sent)
                if shots:
                    (shots / "prompt.txt").write_text(persona.replace("\\n", "\n").replace(str(Path(folder)), "<临时目录>"))
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=15)
    server.shutdown()
    print("Chat passed:", json.dumps(result))


if __name__ == "__main__":
    main()

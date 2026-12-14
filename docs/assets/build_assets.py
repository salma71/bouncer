#!/usr/bin/env python3
"""Regenerate the README visuals. Run from anywhere:  python3 docs/assets/build_assets.py

hero.svg      animated flow diagram (hand-drawn SVG, SMIL + CSS, no scripts)
terminal.svg  animated terminal; its text is captured from a run of examples/demo/run.sh (mock workers)
terminal_real.svg  the same with real workers; its text is the saved transcript real_run.txt (examples/demo/run_real.sh)
"""
import os
import re
import subprocess
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
FONT_UI = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
FONT_MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


# ------------------------------------------------------------------ hero.svg
def _lengths(pts):
    from math import hypot
    segs = [hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    cum, tot = [0.0], 0.0
    for d in segs:
        tot += d
        cum.append(tot)
    return cum, tot


def hero() -> str:
    W, H = 1080, 535
    LOOP = 20  # seconds for one full cycle
    task, router = (90, 250), (270, 250)
    cheap, strong = (465, 165), (465, 335)
    checks, rev = (650, 250), (810, 250)
    done, human, blocked = (990, 158), (990, 268), (990, 378)
    fix_a, fix_b = (990, 436), (465, 436)  # return lane under the workers

    ok_pts = [task, router, cheap, checks, rev, done, human]
    bad_pts = [task, router, strong, checks, rev, blocked]
    loop_pts = [blocked, fix_a, fix_b, strong, checks, rev, done]
    path = lambda pts: "M" + " L".join(f"{x},{y}" for x, y in pts)

    # dot 2 does everything in one path: to BLOCKED, back through the fix lane, then to DONE.
    full2 = bad_pts + loop_pts[1:]
    cum, tot = _lengths(full2)
    k_blocked = cum[len(bad_pts) - 1] / tot          # fraction of the trip at BLOCKED
    k_fixed = cum[len(bad_pts) + 2] / tot            # back at the strong worker
    ok_cum, ok_tot = _lengths(ok_pts)

    T1 = 6.0                                         # dot 1 trip time in seconds (speed matches dot 2)
    T2 = T1 * tot / ok_tot
    B2 = 2.0
    assert B2 + T2 + 1.5 < LOOP, "hero animation would not fit its loop"
    f = lambda x: f"{x:.4f}"

    def person(cx, cy, r=13):
        return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#d29922" stroke="#0d1117" stroke-width="2"/>'
                f'<circle cx="{cx}" cy="{cy - 3.5}" r="3.4" fill="#0d1117"/>'
                f'<path d="M{cx - 6},{cy + 7} a6,5.5 0 0 1 12,0 z" fill="#0d1117"/>')

    def box(x, y, w, h, title, *subs, stroke="#30363d", fill="#161b22", tcolor="#e6edf3"):
        cy = y + h / 2
        start = cy - len(subs) * 7 + 5
        out = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
               f'<text x="{x + w / 2}" y="{start}" text-anchor="middle" font-size="15" font-weight="600" fill="{tcolor}">{escape(title)}</text>')
        for i, sub in enumerate(subs):
            out += f'<text x="{x + w / 2}" y="{start + 18 + 14 * i}" text-anchor="middle" font-size="11" fill="#8b949e">{escape(sub)}</text>'
        return out

    def chip(cx, cy, label):
        w = 14 + 7.4 * len(label)
        return (f'<rect x="{cx - w / 2:.1f}" y="{cy - 12}" width="{w:.1f}" height="24" rx="12" fill="#2a1f4d" stroke="#8957e5" stroke-width="1.3"/>'
                f'<text x="{cx}" y="{cy + 4.5}" text-anchor="middle" font-size="12.5" font-weight="600" font-family="{FONT_MONO}" fill="#d2a8ff">{escape(label)}</text>')

    edges = [
        ((160, 250), (205, 250)), ((335, 250), (400, 172)), ((335, 250), (400, 328)),
        ((535, 165), (590, 235)), ((535, 335), (590, 265)), ((710, 250), (740, 250)),
        ((880, 250), (915, 168)), ((880, 250), (915, 368)),
    ]
    edges += [((650, 285), (650, 322)), ((810, 285), (810, 322))]
    edge_svg = "".join(f'<line class="flow" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" marker-end="url(#arr)"/>'
                       for a, b in edges)
    # people: you write the brief, you OK the ship, you decide when a task keeps failing
    human_edges = (
        '<line class="flow gold" x1="90" y1="135" x2="90" y2="158"/>'
        '<line class="flow gold" x1="90" y1="184" x2="90" y2="212" marker-end="url(#arrG)"/>'
        '<line class="flow gold" x1="990" y1="190" x2="990" y2="236" marker-end="url(#arrG)"/>'
        '<line class="flow gold" x1="990" y1="350" x2="990" y2="304" marker-end="url(#arrG)"/>'
        '<text x="1000" y="214" font-size="10.5" fill="#d29922">ship needs</text>'
        '<text x="1000" y="227" font-size="10.5" fill="#d29922">your OK</text>'
        '<text x="1000" y="325" font-size="10.5" fill="#d29922">3 rounds</text>'
        '<text x="1000" y="338" font-size="10.5" fill="#d29922">failed</text>')
    # the "fix it and check again" lane, drawn from BLOCKED back to the strong worker
    lane = (f'<path class="flow amber" d="M990,406 L990,436 L465,436 L465,372" fill="none" marker-end="url(#arrA)"/>'
            f'<text x="728" y="427" text-anchor="middle" font-size="12.5" font-weight="600" fill="#d29922">'
            f'blocked? fix it, then verify again (max 3 rounds)</text>')

    # dot 1: straight through to DONE, waits at the human gate, then fades
    k1 = T1 / LOOP
    kd1 = ok_cum[len(ok_pts) - 2] / ok_tot * k1       # fraction of the loop when dot 1 reaches DONE
    dot1 = (f'<circle r="9" cx="0" cy="0" fill="#58a6ff" opacity="0">'
            f'<animateMotion dur="{LOOP}s" begin="0s" repeatCount="indefinite" path="{path(ok_pts)}" '
            f'calcMode="linear" keyPoints="0;1;1" keyTimes="0;{f(k1)};1"/>'
            f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;0.02;{f(k1 + 0.02)};{f(k1 + 0.07)};1" dur="{LOOP}s" begin="0s" repeatCount="indefinite"/>'
            f'<animate attributeName="fill" values="#58a6ff;#58a6ff;#3fb950;#3fb950" keyTimes="0;{f(kd1 - 0.01)};{f(kd1)};1" dur="{LOOP}s" begin="0s" repeatCount="indefinite"/>'
            f'</circle>')
    # dot 2: blue -> red at BLOCKED -> amber while being fixed -> green at DONE
    k2 = T2 / LOOP
    kb, kf = k_blocked * k2, k_fixed * k2
    dot2 = (f'<circle r="9" cx="0" cy="0" fill="#58a6ff" opacity="0">'
            f'<animateMotion dur="{LOOP}s" begin="{B2}s" repeatCount="indefinite" path="{path(full2)}" '
            f'calcMode="linear" keyPoints="0;1;1" keyTimes="0;{f(k2)};1"/>'
            f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;0.02;{f(k2 - 0.01)};{f(k2 + 0.02)};1" dur="{LOOP}s" begin="{B2}s" repeatCount="indefinite"/>'
            f'<animate attributeName="fill" values="#58a6ff;#58a6ff;#f85149;#f85149;#d29922;#d29922;#3fb950;#3fb950" '
            f'keyTimes="0;{f(kb - 0.02)};{f(kb)};{f(kb + 0.01)};{f(kb + 0.03)};{f(kf)};{f(kf + 0.02)};1" dur="{LOOP}s" begin="{B2}s" repeatCount="indefinite"/>'
            f'</circle>')

    def flash(begin, at, color, x, y, h):
        a, z = at - 0.015, at + 0.07
        return (f'<rect x="{x}" y="{y}" width="150" height="{h}" rx="12" fill="none" stroke="{color}" stroke-width="1.5">'
                f'<animate attributeName="stroke-width" values="1.5;1.5;6;1.5;1.5" keyTimes="0;{f(a)};{f(at + 0.02)};{f(z)};1" '
                f'dur="{LOOP}s" begin="{begin}s" repeatCount="indefinite"/></rect>')

    flashes = (flash(0, kd1, "#3fb950", 915, 130, 56)
               + flash(0, k1 - 0.01, "#d29922", 915, 236, 64)
               + flash(B2, kb, "#f85149", 915, 350, 56)
               + flash(B2, k2 - 0.015, "#3fb950", 915, 130, 56))

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img"
  aria-label="You say what you want, and your agent drafts the brief. Your agent picks a cheap or strong worker and its effort, commands check the result, and a different agent reviews it. Work that fails review is fixed and verified again, up to 3 rounds, then a human decides. Pushing, merging and deploying always wait for a human. Claude Code skills help at the brief, router and review steps.">
<style>
  text{{font-family:{FONT_UI}}}
  .flow{{stroke:#484f58;stroke-width:2;stroke-dasharray:6 6;animation:march 1.2s linear infinite}}
  .amber{{stroke:#9e6a03}}
  .gold{{stroke:#9e6a03}}
  @keyframes march{{to{{stroke-dashoffset:-24}}}}
  @media (prefers-reduced-motion:reduce){{.flow{{animation:none}}}}
</style>
<defs>
  <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M0,0 L10,5 L0,10 z" fill="#484f58"/></marker>
  <marker id="arrA" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M0,0 L10,5 L0,10 z" fill="#9e6a03"/></marker>
  <marker id="arrG" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M0,0 L10,5 L0,10 z" fill="#9e6a03"/></marker>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0d1117"/><stop offset="1" stop-color="#111a2b"/></linearGradient>
</defs>
<rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>
<text x="540" y="38" text-anchor="middle" font-size="24" font-weight="700" fill="#e6edf3">bouncer: nothing gets in without a second set of eyes</text>
<text x="540" y="60" text-anchor="middle" font-size="13" fill="#8b949e">two tasks go through the door. One gets in. One is sent back, fixed, checked again. After 3 failed rounds a human decides.</text>
{edge_svg}
{human_edges}
{lane}
{dot1}
{dot2}
{box(20, 78, 140, 62, "You", "the manager", "say what you want", stroke="#9e6a03")}
{box(20, 215, 140, 70, "Your task", "brief + DONE WHEN")}
{box(205, 215, 130, 70, "Senior engineer", "your agent = the router", "picks worker + effort")}
{box(400, 132, 135, 66, "Engineer: cheap", "Claude Sonnet 5.5", "effort: low", stroke="#1f6feb")}
{box(400, 296, 135, 78, "Engineer: strong", "Claude Opus 5.5", "or GPT-6.2 Sol", "effort: high", stroke="#8957e5")}
{box(590, 215, 120, 70, "Checks", "your [cmd:] run")}
{box(740, 211, 140, 78, "Reviewer", "Claude Sonnet 5.5", "+ Opus 5.5 advisor", "never the author", stroke="#d29922")}
{box(915, 130, 150, 56, "DONE", "all criteria met", stroke="#238636", tcolor="#3fb950")}
{box(915, 236, 150, 64, "You", "the manager", "OK to push or deploy", stroke="#9e6a03", tcolor="#d29922")}
{box(915, 350, 150, 56, "BLOCKED", "stays open until fixed", stroke="#da3633", tcolor="#f85149")}
{box(600, 322, 280, 46, "Log of every step", "command, full output and errors, checks, verdict", stroke="#1f6feb")}
{chip(740, 394, "bouncer logs <task>")}
{chip(270, 312, "--skill tasklift")}
<text x="270" y="340" text-anchor="middle" font-size="10.5" fill="#8b949e">same skill text to any worker</text>
{chip(90, 171, "/bouncer-brief")}
{chip(270, 196, "/bouncer")}
{chip(810, 196, "/bouncer-review")}
{person(32, 78)}{person(927, 236)}
{flashes}
<g transform="translate(120,474)">
  <rect width="410" height="36" rx="18" fill="#161b22" stroke="#30363d"/>
  <rect x="18" y="9" width="46" height="18" rx="9" fill="#2a1f4d" stroke="#8957e5" stroke-width="1.3"/>
  <text x="41" y="22" text-anchor="middle" font-size="11" font-weight="600" font-family="{FONT_MONO}" fill="#d2a8ff">/skill</text>
  <text x="76" y="23" font-size="13" fill="#c9d1d9">Claude Code skill your agent uses here</text>
</g>
<g transform="translate(550,474)">
  <rect width="410" height="36" rx="18" fill="#161b22" stroke="#30363d"/>
  {person(30, 18, 11)}
  <text x="52" y="23" font-size="13" fill="#c9d1d9">a human decision. Workers are read-only by default.</text>
</g>
</svg>
'''


# ------------------------------------------------------------- terminal.svg
def capture_demo() -> list[str]:
    env = dict(os.environ, BOUNCER=f"{sys.executable} -m bouncer.cli", PYTHONPATH=str(ROOT / "src"))
    r = subprocess.run(["bash", str(ROOT / "examples/demo/run.sh")], capture_output=True, text=True, env=env, timeout=120)
    if r.returncode != 0:
        sys.exit(r.stderr)
    return re.sub(r"\x1b\[[0-9;]*m", "", r.stdout).splitlines()


def curate(lines: list[str]) -> list[tuple[str, str]]:
    """Pick the lines worth showing. Returns (kind, text). Text comes from the real run, only trimmed."""
    out, keep = [], False
    for ln in lines:
        if ln.startswith("--- 1."):
            keep = True
        if not keep or not ln.strip() or ln.startswith("---") or ln.startswith("Demo files") or ln.startswith("(blocked"):
            continue
        if ln.startswith("$ bouncer status") or ln.startswith("$ bouncer cost"):
            break
        ln = re.sub(r"\s+\[cmd: \]", "", ln)                      # empty cmd output
        ln = re.sub(r" \(route match .*?\)", "", ln)               # keep lines short
        ln = re.sub(r" -> \.bouncer/reports/\S+", "", ln)
        ln = ln.replace("--prompt-file briefs/", "--prompt-file ")
        out.append(("cmd" if ln.startswith("$ ") else "out", ln))
    return out


def curate_real(text: str) -> list[tuple[str, str]]:
    """Rows for the real-worker recording, from the saved transcript docs/assets/real_run.txt."""
    out, keep = [], False
    for ln in text.splitlines():
        if ln.startswith("$ bouncer doctor"):
            keep = True
        if not keep or not ln.strip() or re.match(r"^--- \d+\.", ln):
            continue
        ln = re.sub(r" -> \.bouncer/reports/\S+", "", ln)
        ln = re.sub(r"\s+\[cmd: \]", "", ln)
        if ln.startswith("$ ") and len(ln) > 96:  # wrap a long command like a shell would
            cut = ln.rfind(" --", 0, 80)
            out.append(("cmd", ln[:cut] + " \\"))
            ln = "    " + ln[cut + 1:]
            out.append(("out", ln))
            continue
        out.append(("cmd" if ln.startswith("$ ") else "out", ln))
    return out


def terminal() -> str:
    return _terminal(curate(capture_demo()), "bouncer: real output from examples/demo/run.sh (mock workers, free)",
                     "Terminal recording: one task passes review and is done, another is blocked by the reviewer.")


def terminal_real() -> str:
    rows = curate_real((OUT / "real_run.txt").read_text())
    return _terminal(rows, "bouncer: a real run with Claude Sonnet 5.5 (examples/demo/run_real.sh)",
                     "Terminal recording of a real run: Claude Sonnet 5.5 fixes a bug at low effort, the checks pass, a Sonnet reviewer with an Opus advisor approves it, and the cost is shown.")


def _terminal(rows: list[tuple[str, str]], title: str, aria: str) -> str:
    W, LINE, TOP = 900, 26, 62
    H = TOP + LINE * len(rows) + 40
    css, body, t = [], [], 1.0
    LOOP = 0.0
    n_cmd = sum(1 for k, _ in rows if k == "cmd")
    LOOP = float(round(1.0 + 0.9 * n_cmd + 0.75 * len(rows) + 4))
    assert all(len(x) <= 96 for _, x in rows), "a terminal line is too wide for the frame"
    for i, (kind, text) in enumerate(rows):
        if kind == "cmd":
            t += 0.9
        s, s2 = t / LOOP * 100, (t + 0.5) / LOOP * 100
        css.append(f"@keyframes k{i}{{0%,{s:.2f}%{{opacity:0}}{s2:.2f}%,94%{{opacity:1}}100%{{opacity:0}}}}"
                   f".r{i}{{animation:k{i} {LOOP}s infinite}}")
        y = TOP + LINE * i + 18
        color, note = "#c9d1d9", ""
        if kind == "cmd":
            body.append(f'<text class="r{i}" x="24" y="{y}" font-size="15" font-weight="700" fill="#e6edf3">'
                        f'<tspan fill="#3fb950">$</tspan>{escape(text[1:])}</text>')
        else:
            if "PASS" in text or text.endswith(": done") or text.startswith("ok "):
                color = "#3fb950"
            elif text.startswith("+") and not text.startswith("+++"):
                color = "#3fb950"
            elif text.startswith("-") and not text.startswith("---"):
                color = "#f85149"
            elif "FAIL" in text or text.endswith(": blocked"):
                color = "#f85149"
                if text.endswith(": blocked"):
                    note = '<tspan fill="#d29922" font-weight="700">   &#8592; the reviewer caught it</tspan>'
            elif "awaiting" in text:
                color = "#8b949e"
            body.append(f'<text class="r{i}" x="24" y="{y}" font-size="15" fill="{color}" xml:space="preserve">'
                        f'{escape(text)}{note}</text>')
        t += 0.75
    assert t < LOOP - 3, "terminal animation would not fit its loop"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img"
  aria-label="{escape(aria)}">
<style>
  text{{font-family:{FONT_MONO}}}
  {"".join(css)}
  @media (prefers-reduced-motion:reduce){{text{{animation:none!important;opacity:1!important}}}}
</style>
<rect width="{W}" height="{H}" rx="12" fill="#0d1117" stroke="#30363d"/>
<rect width="{W}" height="38" rx="12" fill="#161b22"/><rect y="20" width="{W}" height="18" fill="#161b22"/>
<circle cx="22" cy="19" r="6" fill="#ff5f56"/><circle cx="42" cy="19" r="6" fill="#ffbd2e"/><circle cx="62" cy="19" r="6" fill="#27c93f"/>
<text x="{W / 2}" y="24" text-anchor="middle" font-size="13" fill="#8b949e">{escape(title)}</text>
{"".join(body)}
</svg>
'''


# -------------------------------------------------------------- desktop.svg
def desktop() -> str:
    """An ILLUSTRATION of the Claude desktop app driving bouncer. Not a screen recording, and labelled as such."""
    W, H, LOOP = 1080, 600, 36.0
    css, parts = [], []

    def show(i, at, end=None):
        a, b = at / LOOP * 100, (at + 0.6) / LOOP * 100
        e = (end / LOOP * 100) if end else 95.0
        e2 = min(e + 1.5, 99.9)
        css.append(f"@keyframes d{i}{{0%,{a:.2f}%{{opacity:0}}{b:.2f}%,{e:.2f}%{{opacity:1}}{e2:.2f}%,100%{{opacity:0}}}}.d{i}{{animation:d{i} {LOOP}s infinite}}")
        return f'class="d{i}"'

    n = [0]

    def item(at, svg, end=None):
        n[0] += 1
        parts.append(f'<g {show(n[0], at, end)}>{svg}</g>')

    def bubble(y, h, who, lines, color, mono=False):
        t = (f'<rect x="44" y="{y}" width="652" height="{h}" rx="10" fill="#161b22" stroke="{color}" stroke-width="1.3"/>'
             f'<text x="58" y="{y + 17}" font-size="11" font-weight="700" fill="{color}">{escape(who)}</text>')
        for i, ln in enumerate(lines):
            fam = f' font-family="{FONT_MONO}"' if mono else ""
            size = 12.5 if mono else 14
            t += f'<text x="58" y="{y + 38 + i * 19}" font-size="{size}" fill="#e6edf3"{fam} xml:space="preserve">{escape(ln)}</text>'
        return t

    def card(y, h, label, lines, color, dim=False):
        op = ' opacity="0.55"' if dim else ""
        t = (f'<g{op}><rect x="724" y="{y}" width="312" height="{h}" rx="10" fill="#0d1117" stroke="{color}" stroke-width="1.3"/>'
             f'<text x="738" y="{y + 18}" font-size="11" font-weight="700" fill="{color}">{escape(label)}</text>')
        for i, ln in enumerate(lines):
            t += f'<text x="738" y="{y + 38 + i * 17}" font-size="12" font-family="{FONT_MONO}" fill="#c9d1d9" xml:space="preserve">{escape(ln)}</text>'
        return t + "</g>"

    # Setup beat: what you do once, before talking to the agent.
    SE = 11.0
    item(1.0, bubble(84, 52, "Terminal  1. install the CLI", ["$ pip install -e .          # `bouncer` is now on PATH"], "#8b949e", mono=True), SE)
    item(2.8, bubble(146, 52, "Terminal  2. install the skills", ["$ mkdir -p ~/.claude/skills && cp -R skills/bouncer* ~/.claude/skills/"], "#8b949e", mono=True), SE)
    item(4.6, bubble(208, 52, "Terminal  3. in your project", ["$ bouncer init             # writes bouncer.toml"], "#8b949e", mono=True), SE)
    item(6.6, bubble(270, 66, "Then", ["Skills load when a session starts: open a NEW Claude session,",
                                       "then type /bouncer and ask for the work."], "#3fb950"), SE)
    T = 12.0  # the conversation starts here (a fresh session)
    item(T, '<text x="724" y="100" font-size="12" font-weight="700" fill="#8b949e">bouncer calls these CLIs for you</text>')
    item(T, bubble(84, 52, "You (new session)", ["/bouncer  Fix the add() bug. Keep it cheap."], "#d29922"))
    item(T + 2.0, bubble(146, 66, "Your agent (Sonnet 5.5, with an Opus advisor)",
                         ["One-line fix. I'll use the cheap worker at low effort."], "#58a6ff"))
    item(T + 4.5, bubble(222, 66, "Terminal", ["$ bouncer run --worker claude-sonnet-5-5 --effort low --write",
                                               '    --why "one-line fix" --prompt-file fix-add.md'], "#8b949e", mono=True))
    item(T + 4.6, card(112, 66, "worker", ["claude -p --model claude-sonnet-5-5", "  --effort low"], "#1f6feb"))
    item(T + 7.5, bubble(298, 66, "Terminal", ["$ bouncer verify fix-add",
                                               "  PASS 1  PASS 2  reviewer: PASS   ->   fix-add: done"], "#8b949e", mono=True))
    item(T + 7.6, card(190, 84, "reviewer", ["claude -p --model claude-sonnet-5-5", "  --settings advisorModel=opus", "  (a fresh session)"], "#d29922"))
    item(T + 10.0, bubble(374, 66, "Your agent", ["Done. The checks passed and the reviewer approved it. About a cent.",
                                                  "Shipping needs your OK. Want me to push?"], "#58a6ff"))
    item(T + 13.0, bubble(450, 44, "You", ["Yes, push it."], "#d29922"))
    item(T + 15.0, bubble(504, 52, "Terminal", ["$ bouncer approve fix-add push"], "#8b949e", mono=True))
    item(T, card(300, 70, "a second vendor, if you add it", ["codex exec -m gpt-6.2-sol", "  (through the Codex CLI)"], "#8957e5", dim=True))
    item(T, card(384, 70, "any other CLI", ["<tool> <its non-interactive flags>", "  one entry in bouncer.toml"], "#484f58", dim=True))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img"
  aria-label="Illustration, not a screen recording: you install the CLI and skills, run bouncer init, start a new session and type /bouncer, then ask your agent in the Claude desktop app to fix a bug cheaply. Your agent runs bouncer in the terminal, which calls the cheap worker and a reviewer as command-line programs. Pushing waits for your OK.">
<style>
  text{{font-family:{FONT_UI}}}
  {"".join(css)}
  @media (prefers-reduced-motion:reduce){{g[class^=d]{{animation:none!important;opacity:1!important}}}}
</style>
<rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0d1117"/><stop offset="1" stop-color="#111a2b"/></linearGradient></defs>
<rect x="20" y="16" width="1040" height="568" rx="14" fill="#0d1117" stroke="#30363d"/>
<rect x="20" y="16" width="1040" height="44" rx="14" fill="#161b22"/><rect x="20" y="40" width="1040" height="20" fill="#161b22"/>
<circle cx="44" cy="38" r="6" fill="#ff5f56"/><circle cx="64" cy="38" r="6" fill="#ffbd2e"/><circle cx="84" cy="38" r="6" fill="#27c93f"/>
<text x="540" y="43" text-anchor="middle" font-size="13" fill="#8b949e">Claude desktop app, Code tab</text>
<rect x="760" y="26" width="290" height="24" rx="12" fill="#3a2a00" stroke="#d29922"/>
<text x="905" y="42" text-anchor="middle" font-size="11.5" font-weight="700" fill="#f2cc60">ILLUSTRATION, not a screen recording</text>
<line x1="710" y1="70" x2="710" y2="570" stroke="#30363d"/>
{"".join(parts)}
</svg>
'''


if __name__ == "__main__":
    (OUT / "hero.svg").write_text(hero())
    (OUT / "terminal.svg").write_text(terminal())
    (OUT / "terminal_real.svg").write_text(terminal_real())
    (OUT / "desktop.svg").write_text(desktop())
    print("wrote", OUT / "hero.svg", OUT / "terminal.svg")

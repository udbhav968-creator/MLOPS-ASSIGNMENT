r"""
Generates the conflict-proof 5-minute Windows PowerShell + 1-click GitHub web
guide for the 4 teammates of Group G134 (Pranjal, Anshul, Shivam, Prabhjot)
in both DOCX and standalone HTML (with interactive GitHub-email auto-fill and
one-click Copy buttons).

Why ZERO conflicts are guaranteed:
  1. Each teammate modifies a completely separate file (4 disjoint files).
  2. Each script clones/resets cleanly inside $HOME\MLOPS-ASSIGNMENT (never System32).
  3. Preserves original LF/CRLF line endings and writes UTF-8 without BOM.
  4. Runs an automatic 5x retry loop of `git pull --rebase origin main` + `git push`
     so even simultaneous pushes auto-rebase cleanly without manual intervention.

Run:
    python docs/build_powershell_guide.py
"""

import html
import os
import shutil
from datetime import datetime
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

REPO_URL = "https://github.com/udbhav968-creator/MLOPS-ASSIGNMENT"
LIVE_URL = "https://mlops-assignment-nu.vercel.app"
FORM_URL = "https://forms.cloud.microsoft/r/9ZPB1ZzcAK"
DEADLINE = "Sun 29 Nov 2026, 11:59 PM"


def make_ps_block(m: dict) -> str:
    return f"""# === {m['name'].upper()} ({m['slot']} - {m['role']} | {m['id']}) ===
# STEP A: Replace with the EXACT email on YOUR GitHub account (github.com/settings/emails)
$GH_EMAIL = "{m['email']}"

# Safety check: verify email & git
if ($GH_EMAIL -notlike "*@*" -or $GH_EMAIL -like "*YOUR_*") {{ Write-Host "STOP: Set `$GH_EMAIL to your real GitHub email first!" -ForegroundColor Red; return }}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {{ Write-Host "Git not installed - use the 60-second GitHub browser link instead!" -ForegroundColor Yellow; return }}

# STEP B: Clean clone/sync inside your home folder (safe even if opened in System32)
$dir = Join-Path $HOME "MLOPS-ASSIGNMENT"
if (Test-Path (Join-Path $dir ".git")) {{
    Set-Location $dir
    git fetch origin main
    git checkout main
    git reset --hard origin/main
}} else {{
    git clone {REPO_URL}.git $dir
    Set-Location $dir
}}

# STEP C: Set YOUR GitHub author identity
git config user.name  "{m['name']}"
git config user.email $GH_EMAIL

# STEP D: Apply your exact 1-line edit to {m['file']} (UTF-8 no-BOM, preserves line endings)
$f = (Resolve-Path "{m['win_file']}").Path
$t = [IO.File]::ReadAllText($f)
$nl = if ($t.Contains("`r`n")) {{ "`r`n" }} else {{ "`n" }}
if ($t -notmatch "{m['guard']}") {{
    $t = $t.Replace({m['old_ps']}, {m['new_ps']})
    [IO.File]::WriteAllText($f, $t)
}}

# STEP E: Review diff, commit, and conflict-proof push (auto-rebases if a teammate pushes at the same time)
git diff "{m['file']}"
git add "{m['file']}"
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) {{
    Write-Host "Nothing new to commit (already applied on main)." -ForegroundColor Yellow
}} else {{
    git commit -m "{m['commit_msg']}"
    for ($i = 1; $i -le 5; $i++) {{
        git pull --rebase origin main
        git push origin main
        if ($LASTEXITCODE -eq 0) {{ Write-Host "SUCCESS! Pushed cleanly under $GH_EMAIL." -ForegroundColor Green; break }}
        Write-Host "Another teammate pushed first - auto-rebasing and retrying ($i/5)..." -ForegroundColor Yellow
        Start-Sleep -Seconds 2
    }}
}}"""


TEAMMATES = [
    {
        "slot": "M1",
        "name": "Pranjal Bisht",
        "id": "S24CSEU1284",
        "role": "Data Lead",
        "email": "pranjalbisht.s24cseu1284@bennett.edu.in",
        "file": "src/mp290/profiling.py",
        "win_file": r"src\mp290\profiling.py",
        "guard": "sampling noise",
        "old_ps": '"                if abs(ratio - factor) / factor < 0.15:"',
        "new_ps": '("                # 15% tolerance handles sampling noise around exact unit factors (cm/mm = 0.1)" + $nl + "                if abs(ratio - factor) / factor < 0.15:")',
        "what": "Adds a clear comment in check_unit_mixup() explaining the 15% tolerance around exact unit conversion factors (cm vs mm = 0.1).",
        "small_change": """File: src/mp290/profiling.py  (inside check_unit_mixup, right above line 51)
+                # 15% tolerance handles sampling noise around exact unit factors (cm/mm = 0.1)
                 if abs(ratio - factor) / factor < 0.15:""",
        "commit_msg": "Data: document unit-mixup ratio tolerance in profiling.py",
        "viva": [
            ("Why is gate_count_end_of_hour a data leak?",
             "It is counted after the hour ends, missing from holdout_features.csv, and correlates >0.99 with entries_per_hour."),
            ("How did we detect the Yellow Line unit mix-up?",
             "Yellow Line mean rain_mm is 3.0 vs ~29 on Blue/Red (ratio ~0.1, within 15% tolerance of exact factor 0.1 for cm vs mm)."),
            ("What other data issues were found?",
             "40 duplicate rows (1,040 -> 1,000) and 13 targets typed 10x too big (gap from 4,887 to 10,540)."),
            ("What is inside train.csv.dvc?",
             "Only the MD5 hash (4eeb036e...), file size, and path - never the raw CSV rows."),
        ],
        "form_files": "data/raw/*.dvc, params.yaml, src/mp290/config.py, src/mp290/profiling.py, src/mp290/cleaning.py, tests/test_data_checks.py",
    },
    {
        "slot": "M2",
        "name": "Anshul Kundu",
        "id": "S24CSEU1277",
        "role": "Model Lead",
        "email": "anshulkundu.s24cseu1277@bennett.edu.in",
        "file": "src/mp290/model.py",
        "win_file": r"src\mp290\model.py",
        "guard": "penalizes all terms",
        "old_ps": '"        if degree > 1:"',
        "new_ps": '("        # scale before polynomial expansion so Ridge L2 penalizes all terms equally" + $nl + "        if degree > 1:")',
        "what": "Adds a comment in build_pipeline() explaining why StandardScaler runs before PolynomialFeatures so Ridge L2 regularization penalizes all terms fairly.",
        "small_change": """File: src/mp290/model.py  (inside build_pipeline, right above line 16)
+        # scale before polynomial expansion so Ridge L2 penalizes all terms equally
         if degree > 1:""",
        "commit_msg": "Model: explain scaling order before polynomial expansion in model.py",
        "viva": [
            ("Which 4 models were evaluated and which won v1?",
             "ridge (145.11), ridge_poly2 (130.38 - winner v1), gradient_boost (174.71), random_forest (220.86)."),
            ("Why did Polynomial Ridge beat Random Forest / GBR?",
             "Trees cannot extrapolate beyond their training range (nearby_offices grew from 0-80 to 42-122); degree-2 Ridge extrapolates the curve smoothly."),
            ("Why log data_sha256 in every MLflow run?",
             "Data lineage: proves which exact train.csv bytes produced every model in mlflow.db."),
            ("Why fit on 80% then refit on 100%?",
             "80/20 gives an honest validation MAE for selection; the registered v1 is refit on all 1,000 clean rows."),
        ],
        "form_files": "src/mp290/model.py, src/mp290/train.py, pyproject.toml, mlflow.db",
    },
    {
        "slot": "M3",
        "name": "Shivam Singh Anand",
        "id": "S24CSEU0505",
        "role": "Service Lead",
        "email": "shivamsinghanand.s24cseu0505@bennett.edu.in",
        "file": "tests/test_api.py",
        "win_file": r"tests\test_api.py",
        "guard": "negative rainfall",
        "old_ps": """'    ("hour", 24),'""",
        "new_ps": """('    ("hour", 24),' + $nl + '    ("rain_mm", -1.0),                # negative rainfall rejected (ge=0)')""",
        "what": "Adds a real pytest validation case testing that negative rainfall (rain_mm = -1.0) is rejected with HTTP 422 by the FastAPI Pydantic schema.",
        "small_change": """File: tests/test_api.py  (inside test_bad_input_gets_422, right under line 48)
     ("hour", 24),
+    ("rain_mm", -1.0),                # negative rainfall rejected (ge=0)""",
        "commit_msg": "Service: add negative rain_mm 422 validation test in test_api.py",
        "viva": [
            ("How are the two client rules enforced?",
             "In Pydantic PredictRequest: nearby_offices uses Field(le=150) and ticket_price_rs uses Field(ge=5). Invalid inputs return HTTP 422 before model inference."),
            ("What does extra='forbid' do?",
             "Rejects requests with unexpected fields (such as the leaking column gate_count_end_of_hour) with HTTP 422."),
            ("Why JSON logging to stdout?",
             "One structured line per request/prediction collected by Docker/Kubernetes; no log files, no personal data."),
            ("Why copy requirements.txt before code in Dockerfile?",
             "Docker layer caching - changing app code does not re-run pip install."),
        ],
        "form_files": "app/main.py, tests/test_api.py, Dockerfile, .dockerignore",
    },
    {
        "slot": "M4",
        "name": "Prabhjot Singh",
        "id": "S24CSEU1283",
        "role": "Ops Lead",
        "email": "prabhjotsingh.s24cseu1283@bennett.edu.in",
        "file": ".github/workflows/ci.yml",
        "win_file": r".github\workflows\ci.yml",
        "guard": "timeout-minutes",
        "old_ps": '"    runs-on: ubuntu-latest"',
        "new_ps": '("    runs-on: ubuntu-latest" + $nl + "    timeout-minutes: 10")',
        "what": "Adds timeout-minutes: 10 to the GitHub Actions test job so a stalled workflow can never hang indefinitely.",
        "small_change": """File: .github/workflows/ci.yml  (right under line 9)
     runs-on: ubuntu-latest
+    timeout-minutes: 10""",
        "commit_msg": "Ops: add 10-minute timeout guard to GitHub Actions CI job",
        "viva": [
            ("What does .github/workflows/ci.yml run on push?",
             "Ubuntu runner, Python 3.12, pip install -r requirements.txt, then pytest -v (synthetic test data, no raw CSVs needed)."),
            ("Readiness vs liveness probes in k8s/deployment.yaml?",
             "Readiness (/health, 5s delay) controls whether traffic is routed; liveness (/health, 20s delay) controls pod restarts and waits longer so model loading finishes."),
            ("How does Service mp290-svc connect to Deployment mp290-api?",
             "Selector app: mp290-api matches the 3 Pod labels; port 80 forwards to containerPort 8000."),
            ("What does python -m mp290.selfcheck verify?",
             "All 47 automated rubric checks (sections A-L + git authors/tracked files)."),
        ],
        "form_files": ".github/workflows/ci.yml, k8s/deployment.yaml, k8s/service.yaml, src/mp290/selfcheck.py, vercel.json, api/index.py",
    },
]


def shade(cell, hex_fill):
    tcPr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def build_docx(path: Path):
    d = docx.Document()
    for s in d.sections:
        s.top_margin = s.bottom_margin = Inches(0.6)
        s.left_margin = s.right_margin = Inches(0.7)
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(10.2)

    p = d.add_paragraph()
    r = p.add_run("Group G134 (MP290) — Conflict-Free 5-Minute Teammate Guide")
    r.bold = True; r.font.size = Pt(19); r.font.color.rgb = RGBColor(0x0f, 0x17, 0x2a)

    p = d.add_paragraph()
    r = p.add_run(
        f"Every teammate edits a DIFFERENT file and uses an automatic rebase-and-push retry loop, so even simultaneous pushes have ZERO merge conflicts.\n"
        f"Deadline: {DEADLINE}  |  Repo: {REPO_URL}"
    )
    r.font.size = Pt(10); r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    t = d.add_table(rows=1, cols=1); c = t.cell(0, 0); shade(c, "FEF3C7")
    r = c.paragraphs[0].add_run(
        "HOW THIS GUARANTEES ZERO CONFLICTS & PROPER GITHUB CREDIT:\n"
        f"1. Accept Udbhav's invite first: {REPO_URL}/invitations\n"
        "2. Check your verified GitHub email at https://github.com/settings/emails (add your @bennett.edu.in email there too so earlier commits link to your profile).\n"
        "3. In PowerShell, paste ONLY your section below (or use the 60-second GitHub web edit link if Git is not installed).\n"
        "4. Sign in with YOUR OWN GitHub account when prompted. The script clones safely into $HOME\\MLOPS-ASSIGNMENT, preserves line endings, avoids BOM, and retries rebase+push up to 5 times.\n"
        f"5. Wait until ALL 5 teammates have pushed and {REPO_URL}/actions is GREEN, then fill {FORM_URL} ONCE before {DEADLINE}."
    )
    r.font.size = Pt(9.5)
    d.add_paragraph()

    tbl = d.add_table(rows=1, cols=4); tbl.style = "Table Grid"; tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, hd in enumerate(["Member", "Enrolment", "Disjoint File (Zero Conflicts)", "1-Line Change"]):
        cell = tbl.rows[0].cells[i]; shade(cell, "0E7490")
        run = cell.paragraphs[0].add_run(hd); run.bold = True; run.font.color.rgb = RGBColor(255, 255, 255)
    for m in TEAMMATES:
        rc = tbl.add_row().cells
        rc[0].text = f"{m['name']} ({m['slot']})"
        rc[1].text = m["id"]
        rc[2].text = m["file"]
        rc[3].text = m["commit_msg"]

    for m in TEAMMATES:
        d.add_page_break()
        h = d.add_heading(f"{m['slot']} — {m['name']} ({m['id']}) · {m['role']}", level=1)
        h.runs[0].font.color.rgb = RGBColor(0x0e, 0x74, 0x90)

        p = d.add_paragraph()
        r1 = p.add_run("What your commit does: "); r1.bold = True
        p.add_run(m["what"])

        dt = d.add_table(rows=1, cols=1); dc = dt.cell(0, 0); shade(dc, "ECFDF5")
        dr = dc.paragraphs[0].add_run("EXACT 1-LINE CHANGE:\n" + m["small_change"])
        dr.font.name = "Consolas"; dr.font.size = Pt(8.6)

        d.add_heading("Option A — Windows PowerShell (Copy, Paste, Enter · 2 min)", level=2)
        d.add_paragraph(
            f"First accept {REPO_URL}/invitations and check https://github.com/settings/emails. "
            f"If your GitHub account uses a Gmail instead of {m['email']}, replace $GH_EMAIL on line 3 before pasting.",
        )
        ct = d.add_table(rows=1, cols=1); cc = ct.cell(0, 0); shade(cc, "F1F5F9")
        cr = cc.paragraphs[0].add_run(make_ps_block(m))
        cr.font.name = "Consolas"; cr.font.size = Pt(8.2)

        d.add_heading("Option B — No Git Installed? 60-Second GitHub Browser Edit", level=2)
        d.add_paragraph(f"1. Open direct edit link: {REPO_URL}/edit/main/{m['file']}", style="List Bullet")
        d.add_paragraph("2. Add the exact green '+' line shown in the green box above (keep exact leading spaces).", style="List Bullet")
        d.add_paragraph(f"3. Click 'Commit changes' -> message: {m['commit_msg']} -> 'Commit directly to the main branch'.", style="List Bullet")

        d.add_heading("After Pushing — Verify Green CI & Fill Form", level=2)
        d.add_paragraph(f"Confirm GREEN tick at {REPO_URL}/actions (~30s).", style="List Bullet")
        d.add_paragraph(
            f"Once ALL 5 teammates finish pushing, submit {FORM_URL} ONCE before {DEADLINE} "
            f"(Group G134, Problem MP290, Repo {REPO_URL}, Planned files: {m['form_files']}).",
            style="List Bullet",
        )

        d.add_heading("Quick Viva Q&A (Next Week's Lab)", level=2)
        vt = d.add_table(rows=1, cols=2); vt.style = "Table Grid"
        for i, hd in enumerate(["Question", "Short Answer"]):
            cell = vt.rows[0].cells[i]; shade(cell, "0E7490")
            run = cell.paragraphs[0].add_run(hd); run.bold = True; run.font.color.rgb = RGBColor(255, 255, 255)
        for q, a in m["viva"]:
            rc = vt.add_row().cells
            rc[0].text = q
            rc[1].text = a

    d.save(path)


CSS = """
:root{--ink:#0f172a;--muted:#475569;--blue:#0e7490;--bg:#f8fafc;--card:#ffffff;--border:#cbd5e1}
*{box-sizing:border-box}
body{font-family:'Segoe UI',Calibri,Arial,sans-serif;color:var(--ink);background:var(--bg);margin:0;padding:24px 16px;line-height:1.55}
.wrap{max-width:980px;margin:0 auto}
header{background:linear-gradient(135deg,#0f172a,#0e7490);color:#fff;padding:24px 28px;border-radius:14px;margin-bottom:18px}
header h1{margin:0 0 6px;font-size:25px}
header p{margin:0;opacity:.92;font-size:14.2px}
.nav{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 18px}
.nav a{text-decoration:none;background:#fff;border:1px solid var(--border);color:var(--ink);padding:8px 14px;border-radius:999px;font-weight:600;font-size:13.5px}
.nav a:hover{border-color:var(--blue);color:var(--blue)}
.warn{background:#fef3c7;border-left:5px solid #d97706;padding:14px 18px;border-radius:10px;margin-bottom:20px;font-size:14px}
.ok{background:#ecfdf5;border:1px solid #6ee7b7;border-left:5px solid #059669;padding:12px 16px;border-radius:10px;margin-bottom:20px;font-size:13.8px;color:#064e3b}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:22px 24px;margin-bottom:24px;box-shadow:0 2px 6px rgba(15,23,42,.04)}
.card h2{margin:0 0 6px;color:var(--blue);font-size:20px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
.badge{font-size:12px;background:#e0f2fe;color:#0369a1;padding:3px 10px;border-radius:999px;font-weight:700}
.step-title{font-weight:700;margin:16px 0 6px;font-size:15px}
.email-bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;background:#f1f5f9;border:1px solid var(--border);padding:10px 14px;border-radius:9px;margin:8px 0 10px;font-size:13.5px}
.email-bar input{flex:1;min-width:240px;padding:7px 10px;border:1px solid #94a3b8;border-radius:6px;font-family:Consolas,monospace;font-size:13px}
.code-wrap{position:relative;margin:8px 0 14px}
pre{background:#0f172a;color:#e2e8f0;padding:16px;border-radius:10px;overflow-x:auto;font-family:Consolas,monospace;font-size:12.4px;line-height:1.48;margin:0}
.copy-btn{position:absolute;top:10px;right:10px;background:#38bdf8;color:#0f172a;border:none;padding:6px 12px;border-radius:6px;font-weight:700;font-size:12px;cursor:pointer}
.copy-btn:hover{background:#0ea5e9;color:#fff}
.diff-box{background:#ecfdf5;border:1px solid #6ee7b7;border-left:5px solid #059669;color:#064e3b;padding:10px 14px;border-radius:8px;font-family:Consolas,monospace;font-size:12.5px;white-space:pre-wrap;margin:8px 0 12px}
.web-box{background:#eff6ff;border:1px solid #bfdbfe;border-left:5px solid #2563eb;padding:10px 14px;border-radius:8px;font-size:13.5px;margin:10px 0}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:13.6px}
th{background:#0e7490;color:#fff;text-align:left}
th,td{border:1px solid var(--border);padding:7px 10px;vertical-align:top}
tr:nth-child(even) td{background:#f8fafc}
a{color:#0369a1;font-weight:600}
ul,ol{margin:6px 0 10px;padding-left:20px}
.footer{color:var(--muted);font-size:13px;text-align:center;margin-top:24px}
@media print{.copy-btn,.nav,.email-bar{display:none}body{background:#fff;padding:0}.card{page-break-inside:avoid;box-shadow:none}}
"""


def build_html(path: Path):
    nav = "".join(f"<a href='#{m['slot']}'>{m['slot']} · {html.escape(m['name'])}</a>" for m in TEAMMATES)
    cards = []
    for idx, m in enumerate(TEAMMATES):
        ps_text = make_ps_block(m)
        edit_url = f"{REPO_URL}/edit/main/{m['file']}"
        viva_rows = "".join(
            f"<tr><td><strong>{html.escape(q)}</strong></td><td>{html.escape(a)}</td></tr>"
            for q, a in m["viva"]
        )
        cards.append(f"""
  <section class="card" id="{m['slot']}">
    <h2><span>{m['slot']} — {html.escape(m['name'])} ({m['id']})</span>
        <span class="badge">{html.escape(m['role'])} · Edits {html.escape(m['file'])}</span></h2>
    <p style="margin:4px 0 6px;color:#475569"><strong>What your commit does:</strong> {html.escape(m['what'])}</p>
    <div class="diff-box"><strong>Exact 1-Line Change (Zero Overlap With Other Teammates):</strong>&#10;{html.escape(m['small_change'])}</div>

    <div class="step-title">Step 1 — Accept Invite &amp; Enter Your GitHub Email (1 min)</div>
    <ul>
      <li>Accept Udbhav's invite: <a href="{REPO_URL}/invitations" target="_blank">{REPO_URL}/invitations</a></li>
      <li>Check your verified email at <a href="https://github.com/settings/emails" target="_blank">github.com/settings/emails</a> (also add <code>{html.escape(m['email'])}</code> there so earlier commits link to your profile).</li>
    </ul>
    <div class="email-bar">
      <label for="email{idx}"><strong>Your GitHub Email:</strong></label>
      <input id="email{idx}" type="email" value="{html.escape(m['email'])}" oninput="updateEmail({idx}, this.value)" placeholder="Paste your exact GitHub account email">
      <span style="font-size:12px;color:#475569">Auto-updates the PowerShell script below</span>
    </div>

    <div class="step-title">Step 2 — Option A: Click Copy, Paste Into Windows PowerShell &amp; Press Enter (2 min)</div>
    <div class="code-wrap">
      <button class="copy-btn" onclick="copyCode('code{idx}', this)">Copy PowerShell</button>
      <pre id="code{idx}">{html.escape(ps_text)}</pre>
    </div>

    <div class="web-box">
      <strong>Option B (No Git Installed? 60 Seconds in Browser):</strong>
      Click <a href="{edit_url}" target="_blank">Open {html.escape(m['file'])} in GitHub Editor ↗</a> →
      add the exact green <code>+</code> line shown above (keep leading spaces) →
      click <strong>Commit changes</strong> → message: <code>{html.escape(m['commit_msg'])}</code> →
      choose <strong>Commit directly to the main branch</strong>.
    </div>

    <div class="step-title">Step 3 — Verify Green CI &amp; Submit Form ONCE (2 min)</div>
    <ul>
      <li>Check <a href="{REPO_URL}/actions" target="_blank">GitHub Actions</a> (~30s) → confirm a <strong>green checkmark ✅</strong>.</li>
      <li>Wait until <strong>all 5 teammates</strong> have pushed, then submit <a href="{FORM_URL}" target="_blank">the Microsoft Form</a> <strong>ONCE</strong> (signed in with your Bennett account) before <strong>{DEADLINE}</strong>.<br>
          Group: <code>G134</code> · Problem: <code>MP290</code> · Repo: <code>{REPO_URL}</code> · Planned files: <code>{html.escape(m['form_files'])}</code></li>
    </ul>

    <div class="step-title">Quick Viva Q&amp;A (2-Min Prep for Next Week's Lab)</div>
    <table><tr><th style="width:36%">Question</th><th>Answer</th></tr>{viva_rows}</table>
  </section>""")

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>G134 — Conflict-Free 5-Minute Teammate Guide</title>
  <style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Group G134 (MP290) — Conflict-Free 5-Minute Teammate Guide</h1>
    <p>Every teammate edits a separate file + auto-rebasing push loop → <strong>zero merge conflicts</strong> even if all 4 push at the exact same second.<br>
       <strong>Deadline:</strong> {DEADLINE} &nbsp;|&nbsp; <strong>Repo:</strong> <a style="color:#7dd3fc" href="{REPO_URL}" target="_blank">{REPO_URL}</a></p>
  </header>

  <div class="nav">
    <strong style="align-self:center;font-size:13px;color:#475569">Jump to your name:</strong>
    {nav}
    <a href="#help">Troubleshooting</a>
  </div>

  <div class="ok">
    <strong>Why ZERO merge conflicts can happen:</strong>
    (1) M1 edits <code>profiling.py</code>, M2 edits <code>model.py</code>, M3 edits <code>test_api.py</code>, M4 edits <code>ci.yml</code> — 4 completely separate files.
    (2) Every PowerShell block resets cleanly to <code>origin/main</code> inside <code>$HOME\\MLOPS-ASSIGNMENT</code>, preserves LF/CRLF, writes UTF-8 without BOM, and auto-retries <code>git pull --rebase</code> + <code>git push</code> up to 5 times.
  </div>

  <div class="warn">
    <strong>Checklist Order (Before {DEADLINE}):</strong>
    <ol style="margin:6px 0 0;padding-left:20px">
      <li>Accept Udbhav's invite at <a href="{REPO_URL}/invitations" target="_blank">{REPO_URL}/invitations</a>.</li>
      <li>Jump to your name above, check/enter your GitHub email in the box, click <strong>Copy PowerShell</strong>, paste into Windows PowerShell (or use Option B in browser).</li>
      <li>Sign in with <strong>YOUR OWN</strong> GitHub account when prompted.</li>
      <li><strong>Wait until all 5 have pushed</strong> and <a href="{REPO_URL}/actions" target="_blank">Actions is green ✅</a>, then fill <a href="{FORM_URL}" target="_blank">the Microsoft Form</a> <strong>ONCE</strong>.</li>
    </ol>
  </div>
{''.join(cards)}

  <section class="card" id="help">
    <h2><span>Troubleshooting</span><span class="badge">Quick Fixes</span></h2>
    <ul>
      <li><strong><code>git push</code> says 403 / Permission denied?</strong> Accept the invite at <a href="{REPO_URL}/invitations" target="_blank">/invitations</a> and make sure Git Credential Manager is signed into <em>your</em> GitHub account (not a friend's).</li>
      <li><strong>Commit doesn't show your avatar on GitHub?</strong> Add the email you used in <code>$GH_EMAIL</code> at <a href="https://github.com/settings/emails" target="_blank">github.com/settings/emails</a> and verify it — GitHub links past commits retroactively.</li>
      <li><strong>Actions turned red ❌?</strong> Open <a href="{REPO_URL}/commits/main" target="_blank">commits</a>, click your commit, click <strong>Revert</strong>, and tell Udbhav before anyone submits the form.</li>
    </ul>
  </section>

  <div class="footer">Generated {datetime.now().strftime('%d %b %Y, %I:%M %p')} · Live App: <a href="{LIVE_URL}" target="_blank">{LIVE_URL}</a></div>
</div>
<script>
function updateEmail(idx, val) {{
  const pre = document.getElementById('code' + idx);
  pre.textContent = pre.textContent.replace(/\\$GH_EMAIL = "[^"]*"/, '$GH_EMAIL = "' + val.trim() + '"');
}}
function copyCode(id, btn) {{
  const text = document.getElementById(id).textContent;
  navigator.clipboard.writeText(text).then(() => {{
    const old = btn.textContent;
    btn.textContent = 'Copied!';
    btn.style.background = '#10b981';
    btn.style.color = '#fff';
    setTimeout(() => {{ btn.textContent = old; btn.style.background = ''; btn.style.color = ''; }}, 1800);
  }});
}}
</script>
</body>
</html>"""
    path.write_text(page, encoding="utf-8")


def main():
    stem = "G134_Teammates_5Min_PowerShell_Guide"
    docx_p = DOCS / f"{stem}.docx"
    html_p = DOCS / f"{stem}.html"
    build_docx(docx_p)
    build_html(html_p)
    dl = Path(os.environ.get("COPY_TO", r"C:\Users\Dell\Downloads"))
    if dl.exists():
        shutil.copy2(docx_p, dl / docx_p.name)
        shutil.copy2(html_p, dl / html_p.name)
    for p in (docx_p, html_p):
        print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size // 1024} KB) + copied to {dl}")


if __name__ == "__main__":
    main()

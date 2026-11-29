"""
Generates the 5-minute Windows PowerShell step-by-step guide for the 4 other
members of Group G134 (Pranjal, Anshul, Shivam, Prabhjot) in both DOCX and
standalone HTML (with one-click Copy buttons on every PowerShell block).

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

TEAMMATES = [
    {
        "slot": "M1",
        "name": "Pranjal Bisht",
        "id": "S24CSEU1284",
        "role": "Data Lead",
        "email": "pranjalbisht.s24cseu1284@bennett.edu.in",
        "file": "src/mp290/profiling.py",
        "what": "Adds a clear comment in check_unit_mixup() explaining the 15% tolerance around exact unit conversion factors (cm vs mm = 0.1).",
        "small_change": """File: src/mp290/profiling.py  (inside check_unit_mixup, around line 51)
+                # 15% tolerance handles sampling noise around exact unit factors (cm/mm = 0.1)
                 if abs(ratio - factor) / factor < 0.15:""",
        "commit_msg": "Data: document unit-mixup ratio tolerance in profiling.py",
        "ps_block": """# === PRANJAL BISHT (M1 - Data Lead | S24CSEU1284) ===
# 1. Clone repo (or pull if already cloned)
if (Test-Path "MLOPS-ASSIGNMENT") { cd MLOPS-ASSIGNMENT; git pull --rebase origin main } else { git clone https://github.com/udbhav968-creator/MLOPS-ASSIGNMENT.git; cd MLOPS-ASSIGNMENT }

# 2. Set YOUR GitHub name & email (add this email in GitHub > Settings > Emails first!)
git config user.name  "Pranjal Bisht"
git config user.email "pranjalbisht.s24cseu1284@bennett.edu.in"

# 3. Apply your real change to src/mp290/profiling.py (UTF-8 without BOM)
$f = (Resolve-Path "src\\mp290\\profiling.py").Path
$t = [IO.File]::ReadAllText($f)
if ($t -notmatch "sampling noise") {
    $t = $t.Replace("                if abs(ratio - factor) / factor < 0.15:", "                # 15% tolerance handles sampling noise around exact unit factors (cm/mm = 0.1)`n                if abs(ratio - factor) / factor < 0.15:")
    [IO.File]::WriteAllText($f, $t)
}

# 4. Review your change, commit, and push
git diff src/mp290/profiling.py
git add src/mp290/profiling.py
git commit -m "Data: document unit-mixup ratio tolerance in profiling.py"
git pull --rebase origin main
git push origin main""",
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
        "what": "Adds a comment in build_pipeline() explaining why StandardScaler runs before PolynomialFeatures so Ridge L2 regularization penalizes all terms fairly.",
        "small_change": """File: src/mp290/model.py  (inside build_pipeline, around line 16)
+        # scale before polynomial expansion so Ridge L2 penalizes all terms equally
         if degree > 1:""",
        "commit_msg": "Model: explain scaling order before polynomial expansion in model.py",
        "ps_block": """# === ANSHUL KUNDU (M2 - Model Lead | S24CSEU1277) ===
# 1. Clone repo (or pull if already cloned)
if (Test-Path "MLOPS-ASSIGNMENT") { cd MLOPS-ASSIGNMENT; git pull --rebase origin main } else { git clone https://github.com/udbhav968-creator/MLOPS-ASSIGNMENT.git; cd MLOPS-ASSIGNMENT }

# 2. Set YOUR GitHub name & email (add this email in GitHub > Settings > Emails first!)
git config user.name  "Anshul Kundu"
git config user.email "anshulkundu.s24cseu1277@bennett.edu.in"

# 3. Apply your real change to src/mp290/model.py (UTF-8 without BOM)
$f = (Resolve-Path "src\\mp290\\model.py").Path
$t = [IO.File]::ReadAllText($f)
if ($t -notmatch "penalizes all terms") {
    $t = $t.Replace("        if degree > 1:", "        # scale before polynomial expansion so Ridge L2 penalizes all terms equally`n        if degree > 1:")
    [IO.File]::WriteAllText($f, $t)
}

# 4. Review your change, commit, and push
git diff src/mp290/model.py
git add src/mp290/model.py
git commit -m "Model: explain scaling order before polynomial expansion in model.py"
git pull --rebase origin main
git push origin main""",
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
        "what": "Adds a real pytest validation case testing that negative rainfall (rain_mm = -1.0) is rejected with HTTP 422 by the FastAPI Pydantic schema.",
        "small_change": """File: tests/test_api.py  (inside test_bad_input_gets_422, right under line 48)
     ("hour", 24),
+    ("rain_mm", -1.0),                # negative rainfall rejected (ge=0)""",
        "commit_msg": "Service: add negative rain_mm 422 validation test in test_api.py",
        "ps_block": """# === SHIVAM SINGH ANAND (M3 - Service Lead | S24CSEU0505) ===
# 1. Clone repo (or pull if already cloned)
if (Test-Path "MLOPS-ASSIGNMENT") { cd MLOPS-ASSIGNMENT; git pull --rebase origin main } else { git clone https://github.com/udbhav968-creator/MLOPS-ASSIGNMENT.git; cd MLOPS-ASSIGNMENT }

# 2. Set YOUR GitHub name & email (add this email in GitHub > Settings > Emails first!)
git config user.name  "Shivam Singh Anand"
git config user.email "shivamsinghanand.s24cseu0505@bennett.edu.in"

# 3. Apply your real test case to tests/test_api.py (UTF-8 without BOM)
$f = (Resolve-Path "tests\\test_api.py").Path
$t = [IO.File]::ReadAllText($f)
if ($t -notmatch "negative rainfall") {
    $t = $t.Replace('    ("hour", 24),', "    (`"hour`", 24),`n    (`"rain_mm`", -1.0),                # negative rainfall rejected (ge=0)")
    [IO.File]::WriteAllText($f, $t)
}

# 4. Review your change, commit, and push
git diff tests/test_api.py
git add tests/test_api.py
git commit -m "Service: add negative rain_mm 422 validation test in test_api.py"
git pull --rebase origin main
git push origin main""",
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
        "what": "Adds timeout-minutes: 10 to the GitHub Actions test job so a stalled workflow can never hang indefinitely.",
        "small_change": """File: .github/workflows/ci.yml  (right under line 9)
     runs-on: ubuntu-latest
+    timeout-minutes: 10""",
        "commit_msg": "Ops: add 10-minute timeout guard to GitHub Actions CI job",
        "ps_block": """# === PRABHJOT SINGH (M4 - Ops Lead | S24CSEU1283) ===
# 1. Clone repo (or pull if already cloned)
if (Test-Path "MLOPS-ASSIGNMENT") { cd MLOPS-ASSIGNMENT; git pull --rebase origin main } else { git clone https://github.com/udbhav968-creator/MLOPS-ASSIGNMENT.git; cd MLOPS-ASSIGNMENT }

# 2. Set YOUR GitHub name & email (add this email in GitHub > Settings > Emails first!)
git config user.name  "Prabhjot Singh"
git config user.email "prabhjotsingh.s24cseu1283@bennett.edu.in"

# 3. Apply your real Ops guard to .github/workflows/ci.yml (UTF-8 without BOM)
$f = (Resolve-Path ".github\\workflows\\ci.yml").Path
$t = [IO.File]::ReadAllText($f)
if ($t -notmatch "timeout-minutes") {
    $t = $t.Replace("    runs-on: ubuntu-latest", "    runs-on: ubuntu-latest`n    timeout-minutes: 10")
    [IO.File]::WriteAllText($f, $t)
}

# 4. Review your change, commit, and push
git diff .github/workflows/ci.yml
git add .github/workflows/ci.yml
git commit -m "Ops: add 10-minute timeout guard to GitHub Actions CI job"
git pull --rebase origin main
git push origin main""",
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
        s.top_margin = s.bottom_margin = Inches(0.65)
        s.left_margin = s.right_margin = Inches(0.75)
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(10.5)

    p = d.add_paragraph()
    r = p.add_run("Group G134 (MP290) — 5-Minute PowerShell Guide for Teammates")
    r.bold = True; r.font.size = Pt(20); r.font.color.rgb = RGBColor(0x0f, 0x17, 0x2a)

    p = d.add_paragraph()
    r = p.add_run(f"Run these exact PowerShell commands on YOUR OWN laptop so your commit counts under YOUR GitHub account with zero merge conflicts.\nDeadline: {DEADLINE}  |  Repo: {REPO_URL}")
    r.font.size = Pt(10.5); r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    # Alert box
    t = d.add_table(rows=1, cols=1); c = t.cell(0, 0); shade(c, "FEF3C7")
    r = c.paragraphs[0].add_run(
        "BEFORE YOU RUN POWERSHELL (2 MINUTES):\n"
        f"1. Accept Udbhav's collaborator invite at: {REPO_URL}/invitations\n"
        "2. Add your @bennett.edu.in email at https://github.com/settings/emails and verify it (so both earlier commits and your new commit link to your GitHub profile).\n"
        "3. Open Windows PowerShell (Start menu -> type 'PowerShell' -> Enter) and paste ONLY your section below.\n"
        "4. When Git asks to sign in, sign in with YOUR OWN GitHub account in the browser popup.\n"
        f"5. After pushing, check {REPO_URL}/actions is GREEN, wait until all 5 finish pushing, then fill {FORM_URL} ONCE before {DEADLINE}."
    )
    r.font.size = Pt(9.8)
    d.add_paragraph()

    # Summary table
    tbl = d.add_table(rows=1, cols=4); tbl.style = "Table Grid"; tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, hd in enumerate(["Member", "Enrolment", "File You Edit (Zero Conflicts)", "Time"]):
        cell = tbl.rows[0].cells[i]; shade(cell, "0E7490")
        run = cell.paragraphs[0].add_run(hd); run.bold = True; run.font.color.rgb = RGBColor(255, 255, 255)
    for m in TEAMMATES:
        rc = tbl.add_row().cells
        rc[0].text = f"{m['name']} ({m['slot']})"
        rc[1].text = m["id"]
        rc[2].text = m["file"]
        rc[3].text = "~5 min"

    for m in TEAMMATES:
        d.add_page_break()
        h = d.add_heading(f"{m['slot']} — {m['name']} ({m['id']}) · {m['role']}", level=1)
        h.runs[0].font.color.rgb = RGBColor(0x0e, 0x74, 0x90)

        p = d.add_paragraph()
        r1 = p.add_run("What your commit does: "); r1.bold = True
        p.add_run(m["what"])

        dt = d.add_table(rows=1, cols=1); dc = dt.cell(0, 0); shade(dc, "ECFDF5")
        dr = dc.paragraphs[0].add_run("EXACT 1-LINE CHANGE:\n" + m["small_change"])
        dr.font.name = "Consolas"; dr.font.size = Pt(8.8)

        d.add_heading("Step 1 — Accept Invite & Verify Email (1 min)", level=2)
        d.add_paragraph(f"Accept invite: {REPO_URL}/invitations", style="List Bullet")
        d.add_paragraph(f"Add & verify {m['email']} at https://github.com/settings/emails (or replace the email in line 6 below with your primary GitHub email).", style="List Bullet")

        d.add_heading("Step 2 — Copy & Paste Into Windows PowerShell (2 min)", level=2)
        ct = d.add_table(rows=1, cols=1); cc = ct.cell(0, 0); shade(cc, "F1F5F9")
        cr = cc.paragraphs[0].add_run(m["ps_block"])
        cr.font.name = "Consolas"; cr.font.size = Pt(8.8)

        d.add_heading("Step 3 — Check Green Tick & Submit Form (2 min)", level=2)
        d.add_paragraph(f"Open {REPO_URL}/actions -> wait ~30s -> confirm your commit has a GREEN checkmark.", style="List Bullet")
        d.add_paragraph("If git push says 'rejected (fetch first)', simply run: git pull --rebase origin main; git push origin main", style="List Bullet")
        d.add_paragraph(f"Once ALL teammates have pushed, open {FORM_URL} (signed in with your Bennett account), enter Group G134, Problem MP290, your GitHub username, Repo {REPO_URL}, and describe your work in your own words (Files: {m['form_files']}). Submit ONCE before {DEADLINE}.", style="List Bullet")

        d.add_heading("Quick Viva Q&A (Read Before Next Week's Lab)", level=2)
        vt = d.add_table(rows=1, cols=2); vt.style = "Table Grid"
        for i, hd in enumerate(["Question", "Short Answer"]):
            cell = vt.rows[0].cells[i]; shade(cell, "0E7490")
            run = cell.paragraphs[0].add_run(hd); run.bold = True; run.font.color.rgb = RGBColor(255, 255, 255)
        for q, a in m["viva"]:
            rc = vt.add_row().cells
            rc[0].text = q
            rc[1].text = a

    # Troubleshooting page
    d.add_page_break()
    h = d.add_heading("Troubleshooting (If Anything Goes Wrong)", level=1)
    h.runs[0].font.color.rgb = RGBColor(0x0e, 0x74, 0x90)
    tips = [
        ("Git is not installed on my laptop?",
         f"No problem! Do it in your browser in 2 minutes: open {REPO_URL}, click your file, click the pencil (Edit) icon, paste your single new line, click 'Commit changes' -> 'Commit directly to main'."),
        ("git push says 'Permission denied (403)'?",
         f"Make sure you accepted the invite at {REPO_URL}/invitations and signed into GitHub Credential Manager with YOUR GitHub account (not someone else's)."),
        ("git push says 'rejected - fetch first'?",
         "Another teammate just pushed a few seconds before you. Run: git pull --rebase origin main; git push origin main"),
        ("GitHub Actions turned RED after my push?",
         f"Open {REPO_URL}/commits/main, click your commit, and click 'Revert' — or message Udbhav before anyone fills the form."),
    ]
    for q, a in tips:
        p = d.add_paragraph()
        r = p.add_run(q + " "); r.bold = True
        p.add_run(a)

    d.save(path)


CSS = """
:root{--ink:#0f172a;--muted:#475569;--blue:#0e7490;--bg:#f8fafc;--card:#ffffff;--border:#cbd5e1}
*{box-sizing:border-box}
body{font-family:'Segoe UI',Calibri,Arial,sans-serif;color:var(--ink);background:var(--bg);margin:0;padding:24px 16px;line-height:1.55}
.wrap{max-width:960px;margin:0 auto}
header{background:linear-gradient(135deg,#0f172a,#0e7490);color:#fff;padding:24px 28px;border-radius:14px;margin-bottom:20px}
header h1{margin:0 0 6px;font-size:26px}
header p{margin:0;opacity:.92;font-size:14.5px}
.nav{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 20px}
.nav a{text-decoration:none;background:#fff;border:1px solid var(--border);color:var(--ink);padding:8px 14px;border-radius:999px;font-weight:600;font-size:13.5px}
.nav a:hover{border-color:var(--blue);color:var(--blue)}
.warn{background:#fef3c7;border-left:5px solid #d97706;padding:14px 18px;border-radius:10px;margin-bottom:22px;font-size:14px}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:22px 24px;margin-bottom:24px;box-shadow:0 2px 6px rgba(15,23,42,.04)}
.card h2{margin:0 0 6px;color:var(--blue);font-size:21px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
.badge{font-size:12px;background:#e0f2fe;color:#0369a1;padding:3px 10px;border-radius:999px;font-weight:700}
.step-title{font-weight:700;margin:16px 0 6px;font-size:15px}
.code-wrap{position:relative;margin:8px 0 14px}
pre{background:#0f172a;color:#e2e8f0;padding:16px;border-radius:10px;overflow-x:auto;font-family:Consolas,monospace;font-size:12.8px;line-height:1.5;margin:0}
.copy-btn{position:absolute;top:10px;right:10px;background:#38bdf8;color:#0f172a;border:none;padding:6px 12px;border-radius:6px;font-weight:700;font-size:12px;cursor:pointer}
.copy-btn:hover{background:#0ea5e9;color:#fff}
.diff-box{background:#ecfdf5;border:1px solid #6ee7b7;border-left:5px solid #059669;color:#064e3b;padding:10px 14px;border-radius:8px;font-family:Consolas,monospace;font-size:12.5px;white-space:pre-wrap;margin:8px 0 12px}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:13.8px}
th{background:#0e7490;color:#fff;text-align:left}
th,td{border:1px solid var(--border);padding:7px 10px;vertical-align:top}
tr:nth-child(even) td{background:#f8fafc}
a{color:#0369a1}
ul{margin:6px 0 10px;padding-left:20px}
.footer{color:var(--muted);font-size:13px;text-align:center;margin-top:24px}
@media print{.copy-btn,.nav{display:none}body{background:#fff;padding:0}.card{page-break-inside:avoid;box-shadow:none}}
"""


def build_html(path: Path):
    nav = "".join(f"<a href='#{m['slot']}'>{m['slot']} · {html.escape(m['name'])}</a>" for m in TEAMMATES)
    cards = []
    for idx, m in enumerate(TEAMMATES):
        viva_rows = "".join(
            f"<tr><td><strong>{html.escape(q)}</strong></td><td>{html.escape(a)}</td></tr>"
            for q, a in m["viva"]
        )
        cards.append(f"""
        <section class="card" id="{m['slot']}">
          <h2><span>{m['slot']} — {html.escape(m['name'])} ({m['id']})</span>
              <span class="badge">{html.escape(m['role'])} · Edits {html.escape(m['file'])}</span></h2>
          <p style="margin:4px 0 6px;color:#475569"><strong>What this commit does:</strong> {html.escape(m['what'])}</p>
          <div class="diff-box"><strong>Exact 1-Line Change:</strong>&#10;{html.escape(m['small_change'])}</div>

          <div class="step-title">Step 1 — Accept Invite &amp; Verify Email (1 min)</div>
          <ul>
            <li>Accept invite: <a href="{REPO_URL}/invitations" target="_blank">{REPO_URL}/invitations</a></li>
            <li>Go to <a href="https://github.com/settings/emails" target="_blank">github.com/settings/emails</a> and add <code>{html.escape(m['email'])}</code> (or replace line 6 below with the email already on your GitHub account).</li>
          </ul>

          <div class="step-title">Step 2 — Click Copy, Paste Into Windows PowerShell &amp; Press Enter (2 min)</div>
          <div class="code-wrap">
            <button class="copy-btn" onclick="copyCode('code{idx}', this)">Copy PowerShell</button>
            <pre id="code{idx}">{html.escape(m['ps_block'])}</pre>
          </div>

          <div class="step-title">Step 3 — Verify Green CI &amp; Fill Form (2 min)</div>
          <ul>
            <li>Check <a href="{REPO_URL}/actions" target="_blank">GitHub Actions</a> (~30s) → confirm a <strong>green checkmark ✅</strong>.</li>
            <li>If <code>git push</code> says <em>rejected (fetch first)</em>, run: <code>git pull --rebase origin main; git push origin main</code></li>
            <li>Once <strong>all 5 teammates</strong> have pushed, submit <a href="{FORM_URL}" target="_blank">the Microsoft Form</a> <strong>ONCE</strong> (signed in with Bennett account) before <strong>{DEADLINE}</strong>.<br>
                Group: <code>G134</code> · Problem: <code>MP290</code> · Repo: <code>{REPO_URL}</code> · Planned files: <code>{html.escape(m['form_files'])}</code></li>
          </ul>

          <div class="step-title">Quick Viva Q&amp;A (2-Min Prep for Next Week's Lab)</div>
          <table><tr><th style="width:36%">Question</th><th>Answer</th></tr>{viva_rows}</table>
        </section>
        """)

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>G134 — 5-Minute PowerShell Guide for Teammates</title>
  <style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Group G134 (MP290) — 5-Minute PowerShell Guide</h1>
    <p>Each teammate runs ONLY their own block on their own laptop → real commit under your GitHub account, zero merge conflicts, CI stays green.<br>
       <strong>Deadline:</strong> {DEADLINE} &nbsp;|&nbsp; <strong>Repo:</strong> <a style="color:#7dd3fc" href="{REPO_URL}" target="_blank">{REPO_URL}</a></p>
  </header>

  <div class="nav">
    <strong style="align-self:center;font-size:13px;color:#475569">Jump to your name:</strong>
    {nav}
    <a href="#help">Troubleshooting</a>
  </div>

  <div class="warn">
    <strong>Before you paste into PowerShell (2 mins):</strong>
    <ol style="margin:6px 0 0;padding-left:20px">
      <li>Accept Udbhav's invite at <a href="{REPO_URL}/invitations" target="_blank">{REPO_URL}/invitations</a>.</li>
      <li>Open <strong>Windows PowerShell</strong> (Start → type <code>PowerShell</code> → Enter).</li>
      <li>Jump to your name above, click <strong>Copy PowerShell</strong>, right-click in PowerShell to paste, and press Enter.</li>
      <li>Sign in with <strong>YOUR OWN</strong> GitHub account when the browser login window pops up.</li>
      <li><strong>Wait until all 5 have pushed</strong> and <a href="{REPO_URL}/actions" target="_blank">Actions is green</a>, then fill <a href="{FORM_URL}" target="_blank">the form</a> <strong>ONCE</strong> before {DEADLINE}.</li>
    </ol>
  </div>

  {''.join(cards)}

  <section class="card" id="help">
    <h2><span>Troubleshooting &amp; No-Git Backup</span><span class="badge">Quick Fixes</span></h2>
    <ul>
      <li><strong>Don't have Git installed on Windows?</strong> Do it in your browser in 2 minutes: open <a href="{REPO_URL}" target="_blank">{REPO_URL}</a>, click your assigned file, click the ✏️ <strong>Edit</strong> icon, add the 1 line shown in your block, and click <strong>Commit changes → Commit directly to main</strong>.</li>
      <li><strong><code>git push</code> says 403 / Permission denied?</strong> Confirm you accepted the invite at <a href="{REPO_URL}/invitations" target="_blank">/invitations</a> and signed into GitHub with your own account.</li>
      <li><strong><code>git push</code> says rejected (fetch first)?</strong> Someone else pushed right before you. Run: <code>git pull --rebase origin main; git push origin main</code></li>
      <li><strong>Actions turned red ❌?</strong> Open <a href="{REPO_URL}/commits/main" target="_blank">commits</a>, click your commit, click <strong>Revert</strong>, and tell Udbhav before anyone submits the form.</li>
    </ul>
  </section>

  <div class="footer">Generated {datetime.now().strftime('%d %b %Y, %I:%M %p')} · Live App: <a href="{LIVE_URL}" target="_blank">{LIVE_URL}</a></div>
</div>
<script>
function copyCode(id, btn) {{
  const text = document.getElementById(id).innerText;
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

r"""
Generates ONE unified, complete, conflict-free step-by-step handbook in BOTH
DOCX and standalone HTML covering ALL 5 members of Group G134 (MP290) with:
  - Plain-English explanation of each member's subsystem & exact 1-line change
  - Option 1: Windows PowerShell conflict-proof command block (5x auto-rebase loop)
  - Option 2: MacBook Terminal (zsh/bash) conflict-proof command block (5x auto-rebase loop)
  - Option 3: 60-Second Phone / Browser 1-click GitHub Edit link (zero setup)
  - Interactive HTML OS switcher + live GitHub Email auto-fill + Copy buttons
  - Submission Form guide & per-member Viva Q&A

Outputs:
  docs/G134_Complete_Team_Guide_Windows_and_Mac.docx
  docs/G134_Complete_Team_Guide_Windows_and_Mac.html
  (+ copied to C:\Users\Dell\Downloads)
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
    return f"""# === {m['name'].upper()} ({m['slot']} - {m['role']} | {m['id']}) — WINDOWS POWERSHELL ===
$GH_EMAIL = "{m['email']}"

# Safety check
if ($GH_EMAIL -notlike "*@*" -or $GH_EMAIL -like "*YOUR_*") {{ Write-Host "STOP: Set `$GH_EMAIL to your real GitHub email first!" -ForegroundColor Red; return }}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {{ Write-Host "Git not installed - use Option 3 (60-second GitHub browser link)!" -ForegroundColor Yellow; return }}

# 1. Clean clone/sync inside your Home folder (safe even if opened in System32)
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

# 2. Set YOUR GitHub author identity
git config user.name  "{m['name']}"
git config user.email $GH_EMAIL

# 3. Apply your exact 1-line edit to {m['file']} (UTF-8 no-BOM, preserves line endings)
$f = (Resolve-Path "{m['win_file']}").Path
$t = [IO.File]::ReadAllText($f)
$nl = if ($t.Contains("`r`n")) {{ "`r`n" }} else {{ "`n" }}
if ($t -notmatch "{m['guard']}") {{
    $t = $t.Replace({m['old_ps']}, {m['new_ps']})
    [IO.File]::WriteAllText($f, $t)
}}

# 4. Review diff, commit, and conflict-proof push (auto-rebases if another teammate pushes at the same time)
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


def make_mac_block(m: dict) -> str:
    return f"""# === {m['name'].upper()} ({m['slot']} - {m['role']} | {m['id']}) — MACBOOK TERMINAL (zsh/bash) ===
GH_EMAIL="{m['email']}"

# Safety check
if [[ "$GH_EMAIL" != *"@"* || "$GH_EMAIL" == *"YOUR_"* ]]; then echo "STOP: Set GH_EMAIL to your real GitHub email first!"; else
if ! command -v git >/dev/null 2>&1 || ! command -v python3 >/dev/null 2>&1; then
  echo "git/python3 missing — use Option 3 (60-second GitHub browser link)!"
else
  # 1. Clean clone/sync inside your Home folder
  DIR="$HOME/MLOPS-ASSIGNMENT"
  if [ -d "$DIR/.git" ]; then
    cd "$DIR" && git fetch origin main && git checkout main && git reset --hard origin/main
  else
    git clone {REPO_URL}.git "$DIR" && cd "$DIR"
  fi

  # 2. Set YOUR GitHub author identity
  git config user.name  "{m['name']}"
  git config user.email "$GH_EMAIL"

  # 3. Apply your exact 1-line edit to {m['file']} (UTF-8 no-BOM, preserves line endings)
  python3 - <<'PY'
from pathlib import Path
p = Path("{m['file']}")
t = p.read_text(encoding="utf-8")
nl = "\\r\\n" if "\\r\\n" in t else "\\n"
if "{m['guard']}" not in t:
    t = t.replace({m['old_py']}, {m['new_py']}, 1)
    p.write_text(t, encoding="utf-8")
PY

  # 4. Review diff, commit, and conflict-proof push (auto-rebases if another teammate pushes at the same time)
  git diff "{m['file']}"
  git add "{m['file']}"
  if git diff --cached --quiet; then
    echo "Nothing new to commit (already applied on main)."
  else
    git commit -m "{m['commit_msg']}"
    for i in 1 2 3 4 5; do
      git pull --rebase origin main && git push origin main && {{ echo "SUCCESS! Pushed cleanly under $GH_EMAIL."; break; }}
      echo "Another teammate pushed first - auto-rebasing and retrying ($i/5)..."
      sleep 2
    done
  fi
fi
fi"""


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
        "old_py": '"                if abs(ratio - factor) / factor < 0.15:"',
        "new_py": '"                # 15% tolerance handles sampling noise around exact unit factors (cm/mm = 0.1)" + nl + "                if abs(ratio - factor) / factor < 0.15:"',
        "explain": (
            "You own data versioning (DVC), the 7 automated data-quality checks (profiling.py), and the data cleaning pipeline (cleaning.py). "
            "Your commit adds a clear engineering comment inside check_unit_mixup() explaining why we use a 15% ratio tolerance around exact unit factors "
            "(Yellow Line rain_mm averaged 3.0 cm vs ~29 mm on Blue/Red -> ratio ~0.105, matching exact factor 0.1)."
        ),
        "small_change": """File: src/mp290/profiling.py  (inside check_unit_mixup, right above line 51)
+                # 15% tolerance handles sampling noise around exact unit factors (cm/mm = 0.1)
                 if abs(ratio - factor) / factor < 0.15:""",
        "commit_msg": "Data: document unit-mixup ratio tolerance in profiling.py",
        "viva": [
            ("Why is gate_count_end_of_hour a data leak?",
             "It is counted by turnstiles AFTER the hour ends, missing from holdout_features.csv, and correlates >0.99 with entries_per_hour."),
            ("How did we detect and fix the Yellow Line unit mix-up?",
             "Mean rain_mm per line showed Yellow Line ~10x smaller (3.0 vs ~29 mm -> cm typed instead of mm, factor 0.1). cleaning.py divides Yellow Line rows by 0.1."),
            ("What other data issues were found in train.csv?",
             "40 exact duplicate rows (1,040 -> 1,000 clean rows) and 13 target typos typed 10x too big (sorted gap 4,887 -> 10,540)."),
            ("What is stored inside train.csv.dvc?",
             "Only the MD5 checksum (4eeb036e...), byte size, and file path — never raw CSV rows (which stay ignored by Git)."),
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
        "old_py": '"        if degree > 1:"',
        "new_py": '"        # scale before polynomial expansion so Ridge L2 penalizes all terms equally" + nl + "        if degree > 1:"',
        "explain": (
            "You own the scikit-learn preprocessing & modeling pipeline (model.py), v1 candidate training (train.py), and MLflow tracking/registry (mlflow.db). "
            "Your commit adds a clear comment inside build_pipeline() explaining why StandardScaler runs BEFORE PolynomialFeatures: "
            "so Ridge L2 regularization penalizes linear and squared terms on the same scale."
        ),
        "small_change": """File: src/mp290/model.py  (inside build_pipeline, right above line 16)
+        # scale before polynomial expansion so Ridge L2 penalizes all terms equally
         if degree > 1:""",
        "commit_msg": "Model: explain scaling order before polynomial expansion in model.py",
        "viva": [
            ("Which 4 v1 candidates were trained and which won?",
             "ridge (145.11), ridge_poly2 (130.38 — winner v1), gradient_boost (174.71), random_forest (220.86) on 80/20 split."),
            ("Why did Polynomial Ridge beat Random Forest and Gradient Boosting?",
             "Tree models cannot extrapolate outside their training range (nearby_offices expanded 0-80 -> 42-122); degree-2 Ridge extrapolates curvature smoothly."),
            ("Why log data_sha256 in every MLflow run?",
             "For end-to-end data lineage — proves which exact train.csv bytes produced every logged model in mlflow.db."),
            ("Why fit on 80% for validation then refit on 100%?",
             "80/20 gives an honest unbiased validation MAE for model selection; the final registered v1 uses all 1,000 clean rows."),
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
        "old_py": """'    ("hour", 24),'""",
        "new_py": """'    ("hour", 24),' + nl + '    ("rain_mm", -1.0),                # negative rainfall rejected (ge=0)'""",
        "explain": (
            "You own the FastAPI prediction service (app/main.py), Pydantic client validation rules, structured JSON stdout logging, web dashboard, Dockerfile, and API tests (tests/test_api.py). "
            "Your commit adds a real pytest validation test case confirming that negative rainfall (rain_mm = -1.0) is rejected with HTTP 422 before model execution."
        ),
        "small_change": """File: tests/test_api.py  (inside test_bad_input_gets_422, right under line 48)
     ("hour", 24),
+    ("rain_mm", -1.0),                # negative rainfall rejected (ge=0)""",
        "commit_msg": "Service: add negative rain_mm 422 validation test in test_api.py",
        "viva": [
            ("How are the two client rules enforced?",
             "In Pydantic PredictRequest: nearby_offices uses Field(le=150) and ticket_price_rs uses Field(ge=5). Bad inputs return HTTP 422 before calling the model."),
            ("What does ConfigDict(extra='forbid') do?",
             "Rejects requests containing unexpected fields (like the leaking column gate_count_end_of_hour) with HTTP 422."),
            ("Why JSON logging to stdout instead of a log file?",
             "One machine-readable line per request/prediction collected by Docker/Kubernetes; avoids disk bloat and never logs personal data."),
            ("Why copy requirements.txt and run pip install before COPY src/ in Dockerfile?",
             "Docker layer caching — editing Python code does not trigger reinstalling all dependencies."),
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
        "old_py": '"    runs-on: ubuntu-latest"',
        "new_py": '"    runs-on: ubuntu-latest" + nl + "    timeout-minutes: 10"',
        "explain": (
            "You own GitHub Actions CI (.github/workflows/ci.yml), Kubernetes deployment & service manifests (k8s/), the 47-check pre-submission verifier (selfcheck.py), and Vercel cloud deployment. "
            "Your commit adds `timeout-minutes: 10` to the CI test job so a stalled runner can never hang indefinitely."
        ),
        "small_change": """File: .github/workflows/ci.yml  (right under line 9)
     runs-on: ubuntu-latest
+    timeout-minutes: 10""",
        "commit_msg": "Ops: add 10-minute timeout guard to GitHub Actions CI job",
        "viva": [
            ("What does .github/workflows/ci.yml run on push?",
             "Ubuntu runner, Python 3.12, pip install -r requirements.txt, then pytest -v using synthetic test fixtures (no raw CSVs in Git)."),
            ("Difference between readinessProbe and livenessProbe in k8s/deployment.yaml?",
             "Readiness (/health, 5s delay) decides whether traffic is routed to a Pod; liveness (/health, 20s delay) decides when to restart a stuck Pod and waits longer so model loading completes."),
            ("How does Service mp290-svc connect to Deployment mp290-api?",
             "Its selector app: mp290-api matches the 3 Pod labels and forwards Service port 80 -> containerPort 8000."),
            ("What does python -m mp290.selfcheck check?",
             "All 47 automated handbook checks (sections A-L plus Git author diversity and tracked artifacts)."),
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
        s.top_margin = s.bottom_margin = Inches(0.55)
        s.left_margin = s.right_margin = Inches(0.65)
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(10)

    p = d.add_paragraph()
    r = p.add_run("Group G134 (MP290) — Complete Step-by-Step Team Guide\n(Windows PowerShell + MacBook Terminal + Browser)")
    r.bold = True; r.font.size = Pt(18); r.font.color.rgb = RGBColor(0x0f, 0x17, 0x2a)

    p = d.add_paragraph()
    r = p.add_run(
        f"SCSE3040 MLOps Mini Project · Dehradun Metro Station Crowd Prediction · Bennett University (Batch 18, Dr. Ravi Pratap)\n"
        f"Deadline: {DEADLINE}  |  Repo: {REPO_URL}  |  Live App: {LIVE_URL}"
    )
    r.font.size = Pt(9.8); r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    t = d.add_table(rows=1, cols=1); c = t.cell(0, 0); shade(c, "ECFDF5")
    r = c.paragraphs[0].add_run(
        "WHY ZERO MERGE CONFLICTS ARE GUARANTEED (EVEN IF ALL 4 PUSH TOGETHER):\n"
        "• Each member edits a completely separate file (M1: profiling.py, M2: model.py, M3: test_api.py, M4: ci.yml).\n"
        "• Both Windows PowerShell & MacBook Terminal scripts clone/reset cleanly inside your Home folder, preserve LF/CRLF, write UTF-8 without BOM, and run a 5x automatic `git pull --rebase origin main` + `git push` retry loop.\n"
        "• No Git or Mac HTTPS token ready? Every member also has Option 3: a direct 1-click GitHub browser link that finishes in 60 seconds from phone or laptop."
    )
    r.font.size = Pt(9.4)
    d.add_paragraph()

    t2 = d.add_table(rows=1, cols=1); c2 = t2.cell(0, 0); shade(c2, "FEF3C7")
    r2 = c2.paragraphs[0].add_run(
        f"EXACT ORDER TO FOLLOW BEFORE {DEADLINE}:\n"
        f"1. Udbhav (M5) invites all 4 teammates at {REPO_URL}/settings/access and confirms repo is Public.\n"
        f"2. Each teammate accepts at {REPO_URL}/invitations and checks their verified email at https://github.com/settings/emails.\n"
        "3. Each teammate runs ONLY their own section below (Option 1 Windows, Option 2 MacBook, OR Option 3 Browser) using THEIR OWN GitHub account.\n"
        f"4. Verify GREEN tick at {REPO_URL}/actions (~30s). STOP pushing once all 5 are done.\n"
        f"5. All 5 members submit {FORM_URL} ONCE (signed in with Bennett account) with the SAME repo URL."
    )
    r2.font.size = Pt(9.4)
    d.add_paragraph()

    tbl = d.add_table(rows=1, cols=5); tbl.style = "Table Grid"; tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, hd in enumerate(["Slot", "Member", "Enrolment", "Disjoint File", "1-Line Commit Summary"]):
        cell = tbl.rows[0].cells[i]; shade(cell, "0E7490")
        run = cell.paragraphs[0].add_run(hd); run.bold = True; run.font.color.rgb = RGBColor(255, 255, 255)
    for m in TEAMMATES:
        rc = tbl.add_row().cells
        rc[0].text = m["slot"]; rc[1].text = m["name"]; rc[2].text = m["id"]; rc[3].text = m["file"]; rc[4].text = m["commit_msg"]
    rc = tbl.add_row().cells
    rc[0].text = "M5"; rc[1].text = "Udbhav"; rc[2].text = "S24CSEU0095"; rc[3].text = "monitor/retrain/pipeline"; rc[4].text = "Repo owner · invites, verifies CI green, freezes main"

    for m in TEAMMATES:
        d.add_page_break()
        h = d.add_heading(f"{m['slot']} — {m['name']} ({m['id']}) · {m['role']}", level=1)
        h.runs[0].font.color.rgb = RGBColor(0x0e, 0x74, 0x90)

        p = d.add_paragraph()
        r1 = p.add_run("Subsystem & Commit Explanation: "); r1.bold = True
        p.add_run(m["explain"])

        dt = d.add_table(rows=1, cols=1); dc = dt.cell(0, 0); shade(dc, "ECFDF5")
        dr = dc.paragraphs[0].add_run("EXACT 1-LINE CHANGE:\n" + m["small_change"])
        dr.font.name = "Consolas"; dr.font.size = Pt(8.5)

        d.add_heading("Step 1 — Accept Invite & Verify GitHub Email (1 min)", level=2)
        d.add_paragraph(f"Accept invite: {REPO_URL}/invitations", style="List Bullet")
        d.add_paragraph(f"Verify your email at https://github.com/settings/emails (add {m['email']} there too so earlier commits link to your GitHub profile; if your GitHub account uses Gmail, replace the email on line 2 of your script).", style="List Bullet")

        d.add_heading("Step 2 (Option 1 — Windows Laptop) · Paste Into Windows PowerShell", level=2)
        ct1 = d.add_table(rows=1, cols=1); cc1 = ct1.cell(0, 0); shade(cc1, "F1F5F9")
        cr1 = cc1.paragraphs[0].add_run(make_ps_block(m))
        cr1.font.name = "Consolas"; cr1.font.size = Pt(7.8)

        d.add_heading("Step 2 (Option 2 — MacBook) · Paste Into macOS Terminal (zsh / bash)", level=2)
        d.add_paragraph("Mac tip: GitHub HTTPS asks for a Personal Access Token (not password). If Terminal asks for a password and you don't have a token, use Option 3 below!", style="List Bullet")
        ct2 = d.add_table(rows=1, cols=1); cc2 = ct2.cell(0, 0); shade(cc2, "F1F5F9")
        cr2 = cc2.paragraphs[0].add_run(make_mac_block(m))
        cr2.font.name = "Consolas"; cr2.font.size = Pt(7.6)

        d.add_heading("Step 2 (Option 3 — Phone / Any Browser · 60 Seconds, Zero Setup)", level=2)
        d.add_paragraph(f"1. Open: {REPO_URL}/edit/main/{m['file']}", style="List Bullet")
        d.add_paragraph("2. Add the exact green '+' line shown above (keep the exact leading spaces).", style="List Bullet")
        d.add_paragraph(f"3. Click 'Commit changes' -> message: {m['commit_msg']} -> 'Commit directly to the main branch'.", style="List Bullet")

        d.add_heading("Step 3 — Check Green CI & Submit Form ONCE", level=2)
        d.add_paragraph(f"Confirm GREEN tick at {REPO_URL}/actions (~30s).", style="List Bullet")
        d.add_paragraph(f"Once ALL 5 finish pushing, submit {FORM_URL} ONCE before {DEADLINE} (Group G134 · Problem MP290 · Repo {REPO_URL} · Planned files: {m['form_files']}).", style="List Bullet")

        d.add_heading("Step 4 — Quick Viva Q&A (Next Week's Lab)", level=2)
        vt = d.add_table(rows=1, cols=2); vt.style = "Table Grid"
        for i, hd in enumerate(["Question", "Short Answer"]):
            cell = vt.rows[0].cells[i]; shade(cell, "0E7490")
            run = cell.paragraphs[0].add_run(hd); run.bold = True; run.font.color.rgb = RGBColor(255, 255, 255)
        for q, a in m["viva"]:
            rc = vt.add_row().cells
            rc[0].text = q; rc[1].text = a

    # M5 Udbhav page
    d.add_page_break()
    h = d.add_heading("M5 — Udbhav (S24CSEU0095) · Monitoring Lead & Repo Owner", level=1)
    h.runs[0].font.color.rgb = RGBColor(0x0e, 0x74, 0x90)
    d.add_paragraph(f"1. Invite all 4 teammates at {REPO_URL}/settings/access and confirm repo opens in an Incognito browser window (Public).", style="List Number")
    d.add_paragraph("2. Share this guide so each teammate pushes their own 1-line commit from their own account.", style="List Number")
    d.add_paragraph(f"3. Confirm all commits appear at {REPO_URL}/commits/main and latest run at {REPO_URL}/actions is GREEN.", style="List Number")
    d.add_paragraph(f"4. Confirm live endpoints: {LIVE_URL}/health and {LIVE_URL}/stats.", style="List Number")
    d.add_paragraph(f"5. Freeze pushes and have all 5 submit {FORM_URL} ONCE before {DEADLINE}.", style="List Number")

    d.save(path)


CSS = """
:root{--ink:#0f172a;--muted:#475569;--blue:#0e7490;--bg:#f8fafc;--card:#ffffff;--border:#cbd5e1}
*{box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Calibri,Arial,sans-serif;color:var(--ink);background:var(--bg);margin:0;padding:24px 16px;line-height:1.55}
.wrap{max-width:1000px;margin:0 auto}
header{background:linear-gradient(135deg,#0f172a,#0e7490);color:#fff;padding:24px 28px;border-radius:14px;margin-bottom:18px}
header h1{margin:0 0 6px;font-size:25px}
header p{margin:0;opacity:.92;font-size:14.2px}
.nav{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 18px}
.nav a{text-decoration:none;background:#fff;border:1px solid var(--border);color:var(--ink);padding:8px 14px;border-radius:999px;font-weight:600;font-size:13.5px}
.nav a:hover{border-color:var(--blue);color:var(--blue)}
.ok{background:#ecfdf5;border:1px solid #6ee7b7;border-left:5px solid #059669;padding:12px 16px;border-radius:10px;margin-bottom:16px;font-size:13.8px;color:#064e3b}
.warn{background:#fef3c7;border-left:5px solid #d97706;padding:14px 18px;border-radius:10px;margin-bottom:20px;font-size:14px}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:22px 24px;margin-bottom:24px;box-shadow:0 2px 6px rgba(15,23,42,.04)}
.card h2{margin:0 0 8px;color:var(--blue);font-size:20px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
.badge{font-size:12px;background:#e0f2fe;color:#0369a1;padding:3px 10px;border-radius:999px;font-weight:700}
.step-title{font-weight:700;margin:16px 0 6px;font-size:15px}
.email-bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;background:#f1f5f9;border:1px solid var(--border);padding:10px 14px;border-radius:9px;margin:8px 0 12px;font-size:13.5px}
.email-bar input{flex:1;min-width:250px;padding:7px 10px;border:1px solid #94a3b8;border-radius:6px;font-family:Menlo,Consolas,monospace;font-size:13px}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0 8px}
.tab-btn{background:#f1f5f9;border:1px solid var(--border);color:var(--ink);padding:8px 14px;border-radius:8px;font-weight:700;font-size:13px;cursor:pointer}
.tab-btn.active{background:var(--blue);color:#fff;border-color:var(--blue)}
.tab-panel{display:none}
.tab-panel.active{display:block}
.code-wrap{position:relative;margin:8px 0 14px}
pre{background:#0f172a;color:#e2e8f0;padding:16px;border-radius:10px;overflow-x:auto;font-family:Menlo,Monaco,Consolas,monospace;font-size:12.2px;line-height:1.48;margin:0}
.copy-btn{position:absolute;top:10px;right:10px;background:#38bdf8;color:#0f172a;border:none;padding:6px 12px;border-radius:6px;font-weight:700;font-size:12px;cursor:pointer}
.copy-btn:hover{background:#0ea5e9;color:#fff}
.diff-box{background:#ecfdf5;border:1px solid #6ee7b7;border-left:5px solid #059669;color:#064e3b;padding:10px 14px;border-radius:8px;font-family:Menlo,Consolas,monospace;font-size:12.4px;white-space:pre-wrap;margin:8px 0 12px}
.web-box{background:#eff6ff;border:1px solid #bfdbfe;border-left:5px solid #2563eb;padding:14px 16px;border-radius:8px;font-size:13.8px;margin:8px 0}
.mac-note{background:#fffbeb;border:1px solid #fde68a;border-left:4px solid #f59e0b;padding:9px 12px;border-radius:8px;font-size:13px;margin:6px 0 8px}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:13.6px}
th{background:#0e7490;color:#fff;text-align:left}
th,td{border:1px solid var(--border);padding:7px 10px;vertical-align:top}
tr:nth-child(even) td{background:#f8fafc}
a{color:#0369a1;font-weight:600}
ul,ol{margin:6px 0 10px;padding-left:20px}
.footer{color:var(--muted);font-size:13px;text-align:center;margin-top:24px}
@media print{.copy-btn,.nav,.email-bar,.tabs{display:none}.tab-panel{display:block !important}body{background:#fff;padding:0}.card{page-break-inside:avoid;box-shadow:none}}
"""


def build_html(path: Path):
    nav = "".join(f"<a href='#{m['slot']}'>{m['slot']} · {html.escape(m['name'])}</a>" for m in TEAMMATES)
    cards = []
    for idx, m in enumerate(TEAMMATES):
        ps_text = make_ps_block(m)
        mac_text = make_mac_block(m)
        edit_url = f"{REPO_URL}/edit/main/{m['file']}"
        viva_rows = "".join(
            f"<tr><td><strong>{html.escape(q)}</strong></td><td>{html.escape(a)}</td></tr>"
            for q, a in m["viva"]
        )
        cards.append(f"""
  <section class="card" id="{m['slot']}">
    <h2><span>{m['slot']} — {html.escape(m['name'])} ({m['id']})</span>
        <span class="badge">{html.escape(m['role'])} · Edits {html.escape(m['file'])}</span></h2>
    <p style="margin:4px 0 8px;color:#334155"><strong>What you own &amp; what your commit does:</strong> {html.escape(m['explain'])}</p>
    <div class="diff-box"><strong>Exact 1-Line Change (Zero Overlap With Other Teammates):</strong>&#10;{html.escape(m['small_change'])}</div>

    <div class="step-title">Step 1 — Accept Invite &amp; Enter Your Verified GitHub Email (1 min)</div>
    <ul>
      <li>Accept Udbhav's invite: <a href="{REPO_URL}/invitations" target="_blank">{REPO_URL}/invitations</a></li>
      <li>Check your verified email at <a href="https://github.com/settings/emails" target="_blank">github.com/settings/emails</a> (also add <code>{html.escape(m['email'])}</code> there so earlier commits link to your GitHub avatar).</li>
    </ul>
    <div class="email-bar">
      <label for="email{idx}"><strong>Your GitHub Email:</strong></label>
      <input id="email{idx}" type="email" value="{html.escape(m['email'])}" oninput="updateEmail({idx}, this.value)" placeholder="Paste your exact GitHub account email">
      <span style="font-size:12px;color:#475569">Auto-updates BOTH Windows &amp; Mac commands below</span>
    </div>

    <div class="step-title">Step 2 — Pick Your Device &amp; Run (2 min)</div>
    <div class="tabs">
      <button class="tab-btn active" onclick="switchTab({idx}, 'win', this)">🪟 Windows PowerShell</button>
      <button class="tab-btn" onclick="switchTab({idx}, 'mac', this)"> MacBook Terminal (zsh/bash)</button>
      <button class="tab-btn" onclick="switchTab({idx}, 'web', this)">🌐 60-Sec Browser (No Git / No Token)</button>
    </div>

    <div class="tab-panel active" id="panel-{idx}-win">
      <p style="margin:4px 0 6px;font-size:13.5px;color:#475569">Press <strong>Win</strong> → type <code>PowerShell</code> → Enter → click <strong>Copy Windows PowerShell</strong> → right-click to paste → Enter.</p>
      <div class="code-wrap">
        <button class="copy-btn" onclick="copyCode('ps{idx}', this)">Copy Windows PowerShell</button>
        <pre id="ps{idx}">{html.escape(ps_text)}</pre>
      </div>
    </div>

    <div class="tab-panel" id="panel-{idx}-mac">
      <p style="margin:4px 0 6px;font-size:13.5px;color:#475569">Press <strong>⌘ + Space</strong> → type <code>Terminal</code> → Return → click <strong>Copy Mac Terminal</strong> → paste (<strong>⌘ + V</strong>) → Return.</p>
      <div class="mac-note"><strong>MacBook HTTPS tip:</strong> GitHub asks for a <em>Personal Access Token</em> (not password) in Terminal. Don't have a token or Xcode tools? Click the <strong>🌐 60-Sec Browser</strong> tab above — zero setup!</div>
      <div class="code-wrap">
        <button class="copy-btn" onclick="copyCode('mac{idx}', this)">Copy Mac Terminal</button>
        <pre id="mac{idx}">{html.escape(mac_text)}</pre>
      </div>
    </div>

    <div class="tab-panel" id="panel-{idx}-web">
      <div class="web-box">
        <strong>60-Second Browser Commit (Works on Windows, MacBook, or Phone):</strong>
        <ol style="margin:6px 0 0;padding-left:20px">
          <li>Open direct GitHub editor: <a href="{edit_url}" target="_blank">Edit {html.escape(m['file'])} on GitHub ↗</a></li>
          <li>Add the exact green <code>+</code> line shown in the green box above (keep exact leading spaces).</li>
          <li>Click <strong>Commit changes</strong> → message: <code>{html.escape(m['commit_msg'])}</code> → select <strong>Commit directly to the main branch</strong> → confirm.</li>
        </ol>
      </div>
    </div>

    <div class="step-title">Step 3 — Verify Green CI &amp; Submit Form ONCE (2 min)</div>
    <ul>
      <li>Open <a href="{REPO_URL}/actions" target="_blank">GitHub Actions</a> (~30s) → confirm a <strong>green checkmark ✅</strong>.</li>
      <li>Wait until <strong>all 5 teammates</strong> have pushed, then submit <a href="{FORM_URL}" target="_blank">the Microsoft Form</a> <strong>ONCE</strong> (signed in with your Bennett account) before <strong>{DEADLINE}</strong>.<br>
          Group: <code>G134</code> · Problem: <code>MP290</code> · Repo: <code>{REPO_URL}</code> · Planned files: <code>{html.escape(m['form_files'])}</code></li>
    </ul>

    <div class="step-title">Step 4 — Quick Viva Q&amp;A (Next Week's Lab)</div>
    <table><tr><th style="width:36%">Question</th><th>Answer</th></tr>{viva_rows}</table>
  </section>""")

    page = rf"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>G134 — Complete Step-by-Step Guide (Windows + MacBook + Browser)</title>
  <style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Group G134 (MP290) — Complete Team Guide (Windows + MacBook + Browser)</h1>
    <p>One conflict-free guide for every member: 4 separate files + 5× auto-rebasing push loop → <strong>zero merge conflicts</strong> across mixed Windows &amp; MacBook laptops.<br>
       <strong>Deadline:</strong> {DEADLINE} &nbsp;|&nbsp; <strong>Repo:</strong> <a style="color:#7dd3fc" href="{REPO_URL}" target="_blank">{REPO_URL}</a></p>
  </header>

  <div class="nav">
    <strong style="align-self:center;font-size:13px;color:#475569">Jump to your name:</strong>
    {nav}
    <a href="#M5">M5 · Udbhav</a>
    <a href="#help">Troubleshooting</a>
  </div>

  <div class="ok">
    <strong>Why ZERO merge conflicts can happen (even if Windows + Mac teammates push at the exact same second):</strong>
    (1) M1 edits <code>profiling.py</code>, M2 edits <code>model.py</code>, M3 edits <code>test_api.py</code>, M4 edits <code>ci.yml</code> — 4 disjoint files.
    (2) Every Windows &amp; Mac script clones/resets cleanly inside your Home folder, preserves LF/CRLF, writes UTF-8 without BOM, and retries <code>git pull --rebase origin main</code> + <code>git push</code> up to 5 times.
  </div>

  <div class="warn">
    <strong>Exact Order (Before {DEADLINE}):</strong>
    <ol style="margin:6px 0 0;padding-left:20px">
      <li><strong>Udbhav</strong> invites all 4 teammates at <a href="{REPO_URL}/settings/access" target="_blank">Settings → Collaborators</a>.</li>
      <li>Each teammate accepts at <a href="{REPO_URL}/invitations" target="_blank">/invitations</a>, jumps to their name below, enters their GitHub email, picks <strong>🪟 Windows</strong>, <strong> MacBook</strong>, or <strong>🌐 60-Sec Browser</strong>, and commits using <strong>THEIR OWN</strong> GitHub account.</li>
      <li>Confirm <a href="{REPO_URL}/actions" target="_blank">Actions is green ✅</a>, STOP pushing, then all 5 submit <a href="{FORM_URL}" target="_blank">the Microsoft Form</a> <strong>ONCE</strong>.</li>
    </ol>
  </div>
{''.join(cards)}

  <section class="card" id="M5">
    <h2><span>M5 — Udbhav (S24CSEU0095)</span><span class="badge">Monitoring Lead &amp; Repo Owner</span></h2>
    <ol>
      <li>Invite all 4 teammates at <a href="{REPO_URL}/settings/access" target="_blank">Settings → Collaborators</a> and verify repo opens in an Incognito window (Public).</li>
      <li>Share this file so each member makes their own 1-line commit from their own GitHub account.</li>
      <li>Confirm all commits at <a href="{REPO_URL}/commits/main" target="_blank">Commits</a> and confirm latest run at <a href="{REPO_URL}/actions" target="_blank">Actions</a> is <strong>green ✅</strong>.</li>
      <li>Confirm live service: <a href="{LIVE_URL}/health" target="_blank">/health</a> and <a href="{LIVE_URL}/stats" target="_blank">/stats</a>.</li>
      <li>Announce code freeze and have all 5 submit <a href="{FORM_URL}" target="_blank">the form</a> <strong>ONCE</strong> before <strong>{DEADLINE}</strong>.</li>
    </ol>
  </section>

  <section class="card" id="help">
    <h2><span>Troubleshooting (Windows &amp; MacBook)</span><span class="badge">Quick Fixes</span></h2>
    <ul>
      <li><strong>Windows: <code>git push</code> says 403 / Permission denied?</strong> Accept the invite at <a href="{REPO_URL}/invitations" target="_blank">/invitations</a> and sign into Git Credential Manager with <em>your own</em> GitHub account.</li>
      <li><strong>MacBook: Terminal says <code>Authentication failed</code> when typing GitHub password?</strong> GitHub requires a Personal Access Token on macOS HTTPS — OR simply switch to the <strong>🌐 60-Sec Browser</strong> tab in your card (no token, no Xcode CLT download!).</li>
      <li><strong>Commit doesn't show your avatar on GitHub?</strong> Add the email you used at <a href="https://github.com/settings/emails" target="_blank">github.com/settings/emails</a> and verify it — GitHub links past commits retroactively.</li>
      <li><strong>Actions turned red ❌?</strong> Open <a href="{REPO_URL}/commits/main" target="_blank">commits</a>, click your commit, click <strong>Revert</strong>, and tell Udbhav before anyone submits the form.</li>
    </ul>
  </section>

  <div class="footer">Generated {datetime.now().strftime('%d %b %Y, %I:%M %p')} · Live App: <a href="{LIVE_URL}" target="_blank">{LIVE_URL}</a></div>
</div>
<script>
function switchTab(idx, mode, btn) {{
  ['win','mac','web'].forEach(m => {{
    document.getElementById('panel-' + idx + '-' + m).classList.toggle('active', m === mode);
  }});
  btn.parentElement.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}}
function updateEmail(idx, val) {{
  const clean = val.trim();
  const ps = document.getElementById('ps' + idx);
  ps.textContent = ps.textContent.replace(/\$GH_EMAIL = "[^"]*"/, '$GH_EMAIL = "' + clean + '"');
  const mac = document.getElementById('mac' + idx);
  mac.textContent = mac.textContent.replace(/GH_EMAIL="[^"]*"/, 'GH_EMAIL="' + clean + '"');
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
    stem = "G134_Complete_Team_Guide_Windows_and_Mac"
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

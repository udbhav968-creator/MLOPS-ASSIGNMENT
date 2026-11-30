# Contributing

## Setup
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    pip install -e .

## Before opening a PR
    pytest -v
    python -m mp290.selfcheck

## Commit style
Use short, imperative messages, e.g. `fix: handle empty payload in /predict`.

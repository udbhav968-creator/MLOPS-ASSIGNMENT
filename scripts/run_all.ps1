$ErrorActionPreference = "Stop"
python -m mp290.profiling
python -m mp290.pipeline
pytest -v
python -m mp290.selfcheck

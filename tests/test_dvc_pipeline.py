"""dvc.yaml stays runnable: real commands, existing inputs, known params, outputs kept in git."""

import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def stages():
    return yaml.safe_load((ROOT / "dvc.yaml").read_text(encoding="utf-8"))["stages"]


def out_paths(stage):
    return [next(iter(o)) if isinstance(o, dict) else o for o in stage.get("outs", [])]


def test_every_command_is_an_existing_module():
    for name, stage in stages().items():
        parts = stage["cmd"].split()
        assert parts[:2] == ["python", "-m"], name
        assert importlib.util.find_spec(parts[2]) is not None, f"{name}: no module {parts[2]}"


def test_every_input_exists_in_git_or_dvc():
    for name, stage in stages().items():
        for dep in stage["deps"]:
            path = ROOT / dep
            assert path.exists() or Path(f"{path}.dvc").exists(), f"{name}: missing {dep}"


def test_params_sections_exist():
    params = yaml.safe_load((ROOT / "params.yaml").read_text(encoding="utf-8"))
    for name, stage in stages().items():
        for key in stage.get("params", []):
            assert key in params, f"{name}: params.yaml has no section {key}"


def test_outputs_are_kept_in_git_and_not_shared():
    seen = set()
    for name, stage in stages().items():
        for out in stage["outs"]:
            path, options = next(iter(out.items()))
            assert options == {"cache": False}, f"{name}: {path} must be cache: false"
            assert path not in seen, f"{path} is written by two stages"
            seen.add(path)


def test_pipeline_outputs_match_params_yaml():
    outputs = yaml.safe_load((ROOT / "params.yaml").read_text(encoding="utf-8"))["outputs"]
    declared = {p for s in stages().values() for p in out_paths(s)}
    for key in ("model_path", "findings", "predictions", "reference_profile",
                "model_archive", "model_meta", "model_history"):
        assert outputs[key] in declared, f"params.yaml outputs.{key} is not a dvc.yaml output"

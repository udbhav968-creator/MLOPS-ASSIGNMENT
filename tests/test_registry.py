"""Restoring (rolling back) the champion, with a fake MLflow client: no MLflow server needed."""

import json
from types import SimpleNamespace

import joblib
import pytest
from conftest import CATEGORICAL, NUMERIC

from mp290.model import build_pipeline
from mp290.registry import (
    archive_path,
    champion_version,
    list_versions,
    read_history,
    restore,
    restore_model_file,
)

NAME = "mp290-test"


class FakeClient:
    """The few MlflowClient calls registry.py uses, kept in memory."""

    def __init__(self, versions: dict, champion: str):
        self.versions = versions                     # version -> (run_id, metrics)
        self.aliases = {"champion": champion}

    def search_model_versions(self, filter_string):
        return [SimpleNamespace(version=v, run_id=run_id) for v, (run_id, _) in self.versions.items()]

    def get_registered_model(self, name):
        return SimpleNamespace(aliases=dict(self.aliases))

    def set_registered_model_alias(self, name, alias, version):
        self.aliases[alias] = str(version)

    def get_run(self, run_id):
        metrics = next(m for r, m in self.versions.values() if r == run_id)
        return SimpleNamespace(data=SimpleNamespace(metrics=metrics),
                               info=SimpleNamespace(run_name=f"run-{run_id}"))


@pytest.fixture
def setup(tmp_path, small_train):
    """Two archived versions that predict differently, v2 is champion."""
    archive = tmp_path / "archive"
    archive.mkdir()
    for version, alpha in (("1", 1.0), ("2", 1000.0)):
        model = build_pipeline({"model": "ridge", "alpha": alpha}, NUMERIC, CATEGORICAL)
        model.fit(small_train[NUMERIC + CATEGORICAL], small_train["entries_per_hour"])
        joblib.dump(model, archive_path(archive, version))
    client = FakeClient({"1": ("aaa111", {"mae_val": 130.4}),
                         "2": ("bbb222", {"mae_check_v2": 204.0})}, champion="2")
    paths = {"archive_dir": archive, "model_path": tmp_path / "model.joblib",
             "meta_path": tmp_path / "model_meta.json", "history_path": tmp_path / "history.jsonl"}
    return client, paths, small_train


def predict_one(path, df):
    return joblib.load(path).predict(df[NUMERIC + CATEGORICAL].head(1))[0]


def test_restore_rolls_back_file_alias_meta_and_history(setup):
    client, paths, df = setup
    event = restore(client, NAME, 1, **paths, reason="incident")
    assert champion_version(client, NAME) == "1"
    assert event == {"event": "restore", "from_version": "2", "to_version": "1",
                     "source": "archive model_v1.joblib", "reason": "incident"}
    assert predict_one(paths["model_path"], df) == predict_one(archive_path(paths["archive_dir"], 1), df)
    meta = json.loads(paths["meta_path"].read_text())
    assert meta["version"] == 1 and meta["run_id"] == "aaa111"
    assert [e["to_version"] for e in read_history(paths["history_path"])] == ["1"]


def test_restore_forward_again(setup):
    client, paths, df = setup
    restore(client, NAME, 1, **paths)
    restore(client, NAME, 2, **paths)
    assert champion_version(client, NAME) == "2"
    assert predict_one(paths["model_path"], df) == predict_one(archive_path(paths["archive_dir"], 2), df)
    assert len(read_history(paths["history_path"])) == 2


def test_unknown_version_changes_nothing(setup):
    client, paths, _ = setup
    with pytest.raises(ValueError):
        restore(client, NAME, 7, **paths)
    assert champion_version(client, NAME) == "2"
    assert not paths["model_path"].exists() and not paths["history_path"].exists()


def test_missing_archive_falls_back_to_mlflow_loader(setup):
    client, paths, df = setup
    archive_path(paths["archive_dir"], 1).unlink()
    stand_in = joblib.load(archive_path(paths["archive_dir"], 2))
    source = restore_model_file(1, paths["archive_dir"], paths["model_path"], loader=lambda v: stand_in)
    assert source == "mlflow artifacts" and paths["model_path"].exists()


def test_no_archive_and_no_loader_keeps_the_alias(setup):
    client, paths, _ = setup
    archive_path(paths["archive_dir"], 1).unlink()
    with pytest.raises(FileNotFoundError):
        restore(client, NAME, 1, **paths, loader=None)
    assert champion_version(client, NAME) == "2"


def test_list_versions(setup):
    client, paths, _ = setup
    rows = list_versions(client, NAME, paths["archive_dir"])
    assert [(r["version"], r["champion"], r["archived"]) for r in rows] == [("1", False, True), ("2", True, True)]
    assert rows[0]["mae_val"] == 130.4 and rows[1]["mae_check"] == 204.0

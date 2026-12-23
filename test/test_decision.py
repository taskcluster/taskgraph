# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.


import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import pytest

from taskgraph import decision
from taskgraph.util.vcs import GitRepository, HgRepository
from taskgraph.util.yaml import load_yaml

FAKE_GRAPH_CONFIG = {"product-dir": "browser", "taskgraph": {}}


@pytest.fixture(autouse=True)
def in_git_repo(git_repo, monkeypatch):
    monkeypatch.chdir(git_repo)


class TestDecision(unittest.TestCase):
    def test_write_artifact_json(self):
        data = [{"some": "data"}]
        tmpdir = tempfile.mkdtemp()
        try:
            decision.ARTIFACTS_DIR = Path(tmpdir) / "artifacts"
            decision.write_artifact("artifact.json", data)
            with open(os.path.join(decision.ARTIFACTS_DIR, "artifact.json")) as f:
                self.assertEqual(json.load(f), data)
        finally:
            if os.path.exists(tmpdir):
                shutil.rmtree(tmpdir)
            decision.ARTIFACTS_DIR = Path("artifacts")

    def test_write_artifact_yml(self):
        data = [{"some": "data"}]
        tmpdir = tempfile.mkdtemp()
        try:
            decision.ARTIFACTS_DIR = Path(tmpdir) / "artifacts"
            decision.write_artifact("artifact.yml", data)
            self.assertEqual(load_yaml(decision.ARTIFACTS_DIR, "artifact.yml"), data)
        finally:
            if os.path.exists(tmpdir):
                shutil.rmtree(tmpdir)
            decision.ARTIFACTS_DIR = Path("artifacts")


def test_write_artifact_text(tmp_path):
    data = "Build → Test"
    decision.write_artifact("artifact.txt", data, artifact_dir=tmp_path)
    assert (tmp_path / "artifact.txt").read_bytes() == data.encode("utf-8")


@pytest.mark.parametrize("extension", (".json", ".yml", ".json.gz"))
@pytest.mark.parametrize("artifact_dir", (None, Path("custom/uploads")))
def test_artifact_round_trip(tmp_path, monkeypatch, extension, artifact_dir):
    monkeypatch.chdir(tmp_path)
    directory = Path("artifacts") if artifact_dir is None else artifact_dir
    filename = f"artifact{extension}"
    renamed = f"renamed{extension}"
    data = {"test": [1, 2]}

    decision.write_artifact(filename, data, artifact_dir=artifact_dir)
    assert (directory / filename).is_file()

    decision.rename_artifact(filename, renamed, artifact_dir=artifact_dir)
    assert not (directory / filename).exists()
    assert decision.read_artifact(renamed, artifact_dir=artifact_dir) == data


@unittest.mock.patch.object(
    GitRepository,
    "get_changed_files",
)
class TestGetDecisionParameters(unittest.TestCase):
    def setUp(self):
        self.options = {
            "base_repository": "https://hg.mozilla.org/mozilla-unified",
            "base_rev": "aaaa",
            "head_repository": "https://hg.mozilla.org/mozilla-central",
            "head_rev": "bbbb",
            "head_ref": "default",
            "head_tag": "v0.0.1",
            "project": "mozilla-central",
            "pushlog_id": "143",
            "pushdate": 1503691511,
            "repository_type": "hg",
            "optimize_strategies": None,
            "owner": "nobody@mozilla.com",
            "tasks_for": "hg-push",
            "level": "3",
        }

    def test_simple_options(self, mock_files_changed):
        mock_files_changed.return_value = ["foo.txt"]
        params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, self.options)
        mock_files_changed.assert_called_once_with(rev="bbbb", base="aaaa")
        self.assertEqual(params["build_date"], 1503691511)
        self.assertEqual(params["head_tag"], "v0.0.1")
        self.assertEqual(params["pushlog_id"], "143")
        self.assertEqual(params["moz_build_date"], "20170825200511")
        self.assertEqual(params["files_changed"], ["foo.txt"])

    def test_no_email_owner(self, mock_files_changed):
        mock_files_changed.return_value = ["foo.txt"]
        self.options["owner"] = "ffxbld"
        params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, self.options)
        self.assertEqual(params["owner"], "ffxbld@noreply.mozilla.org")

    @unittest.mock.patch.object(
        GitRepository,
        "get_commit_message",
        unittest.mock.MagicMock(return_value="Add Foo"),
    )
    @unittest.mock.patch.object(
        HgRepository,
        "get_commit_message",
        unittest.mock.MagicMock(return_value="Add Foo"),
    )
    def test_regular_commit_message_yields_default_target_tasks_method(
        self, mock_files_changed
    ):
        """
        Ensures `target_tasks_method` is `default` when the commit message does not contain
        `DONTBUILD`.
        """
        mock_files_changed.return_value = ["foo.txt"]
        self.options["tasks_for"] = "github-push"
        params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, self.options)
        self.assertEqual(params["target_tasks_method"], "default")

        self.options["tasks_for"] = "hg-push"
        params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, self.options)
        self.assertEqual(params["target_tasks_method"], "default")

    @unittest.mock.patch.object(
        GitRepository,
        "get_commit_message",
        unittest.mock.MagicMock(return_value="DONTBUILD"),
    )
    @unittest.mock.patch.object(
        HgRepository,
        "get_commit_message",
        unittest.mock.MagicMock(return_value="DONTBUILD"),
    )
    def test_dontbuild_commit_message_yields_default_target_tasks_method(
        self, mock_files_changed
    ):
        """
        Ensures `target_tasks_method` is `nothing` when the commit message contains `DONTBUILD`.
        """
        mock_files_changed.return_value = ["foo.txt"]
        self.options["tasks_for"] = "github-release"
        params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, self.options)
        self.assertNotEqual(params["target_tasks_method"], "nothing")

        self.options["tasks_for"] = "github-push"
        params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, self.options)
        self.assertEqual(params["target_tasks_method"], "nothing")

        self.options["tasks_for"] = "hg-push"
        params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, self.options)
        self.assertEqual(params["target_tasks_method"], "nothing")


_BASE_OPTIONS = {
    "base_repository": "https://hg.mozilla.org/mozilla-unified",
    "base_rev": "aaaa",
    "head_repository": "https://hg.mozilla.org/mozilla-central",
    "head_rev": "bbbb",
    "head_ref": "default",
    "head_tag": "",
    "project": "mozilla-central",
    "pushlog_id": "1",
    "pushdate": 0,
    "repository_type": "git",
    "owner": "nobody@mozilla.com",
    "tasks_for": "github-push",
    "level": "1",
}


@unittest.mock.patch.object(
    GitRepository,
    "get_note",
    return_value=json.dumps({"build_number": 99}),
)
@unittest.mock.patch.object(GitRepository, "get_changed_files", return_value=[])
def test_decision_parameters_note(mock_files_changed, mock_get_note):
    options = {**_BASE_OPTIONS, "allow_parameter_override": True}
    params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, options)
    mock_get_note.assert_called_once_with(
        "refs/notes/decision-parameters", _BASE_OPTIONS["head_repository"]
    )
    assert params["build_number"] == 99


@unittest.mock.patch.object(
    GitRepository,
    "get_note",
    return_value=json.dumps({"build_number": 99}),
)
@unittest.mock.patch.object(GitRepository, "get_changed_files", return_value=[])
def test_decision_parameters_note_disallow_override(mock_files_changed, mock_get_note):
    options = {**_BASE_OPTIONS, "allow_parameter_override": False}
    params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, options)
    mock_get_note.assert_not_called()
    assert params["build_number"] == 1


@unittest.mock.patch.object(
    GitRepository,
    "get_note",
    return_value="not valid json {",
)
@unittest.mock.patch.object(GitRepository, "get_changed_files", return_value=[])
def test_decision_parameters_note_invalid_json(mock_files_changed, mock_get_note):
    options = {**_BASE_OPTIONS, "allow_parameter_override": True}
    with pytest.raises(
        Exception, match="Failed to parse refs/notes/decision-parameters as JSON"
    ):
        decision.get_decision_parameters(FAKE_GRAPH_CONFIG, options)


@pytest.mark.parametrize(
    ("config_file", "expected_build_number"), ((None, 2), ("custom.json", 3))
)
def test_decision_parameters_prefers_config_file(
    tmp_path, monkeypatch, config_file, expected_build_number
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "try_task_config.json").write_text(
        '{"version": 2, "parameters": {"build_number": 2}}'
    )
    (tmp_path / "custom.json").write_text(
        '{"version": 2, "parameters": {"build_number": 3}}'
    )
    options = {
        **_BASE_OPTIONS,
        "allow_parameter_override": True,
        "try_task_config_file": config_file,
    }
    repo = unittest.mock.Mock(spec=GitRepository)
    repo.get_commit_message.return_value = ""
    repo.get_changed_files.return_value = []
    with unittest.mock.patch.object(decision, "get_repository", return_value=repo):
        params = decision.get_decision_parameters(FAKE_GRAPH_CONFIG, options)

    assert params["build_number"] == expected_build_number
    repo.get_note.assert_not_called()


@pytest.mark.parametrize(
    ("note", "expected_build_number"), ((None, 1), ('{"build_number": 99}', 99))
)
def test_apply_parameter_note(note, expected_build_number):
    parameters = {
        "head_repository": _BASE_OPTIONS["head_repository"],
        "build_number": 1,
    }
    repo = unittest.mock.Mock()
    repo.get_note.return_value = note

    applied = decision.apply_parameter_note(parameters, repo)

    assert applied is (note is not None)
    assert parameters["build_number"] == expected_build_number
    repo.get_note.assert_called_once_with(
        "refs/notes/decision-parameters", _BASE_OPTIONS["head_repository"]
    )

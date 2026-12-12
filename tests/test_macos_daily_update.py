"""Exercise the daily update boundary without signing or replacing a real App."""

from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest


@pytest.fixture
def daily(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    monkeypatch.syspath_prepend(str(Path("script").resolve()))
    import update_app as daily

    monkeypatch.setattr(daily, "APP", tmp_path / "ResearchRadar.app")
    monkeypatch.setattr(daily, "BUILD", tmp_path)
    monkeypatch.setattr(daily, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(daily, "subprocess", Mock())
    daily.subprocess.check_output.return_value = ""
    monkeypatch.setattr(daily, "select_identity", lambda _: "local")
    monkeypatch.setattr(daily, "validate_identity", lambda identity: identity)
    monkeypatch.setattr(daily, "_inputs", Mock(return_value={"engine": "python", "app": "swift"}))
    monkeypatch.setattr(daily, "_verify", Mock(return_value="signed"))
    monkeypatch.setattr(daily, "_build", Mock(return_value=tmp_path / "stage/ResearchRadar.app"))
    monkeypatch.setattr(daily, "_swap", Mock())
    return daily


def test_update_only_rebuilds_changed_inputs(daily: ModuleType) -> None:
    daily.update()
    daily.update()
    assert daily._build.call_count == daily._swap.call_count == 1
    daily._inputs.return_value["app"] = "new UI"
    daily.update()
    assert daily._build.call_args.args[1] is True
    daily._inputs.return_value["engine"] = "new Python"
    daily.update()
    assert daily._build.call_args.args[1] is False


def test_busy_daily_app_is_not_replaced(daily: ModuleType) -> None:
    daily.subprocess.check_output.return_value = f"{daily.APP}/Contents/MacOS/ResearchRadar"
    with pytest.raises(SystemExit, match="quit ResearchRadar"):
        daily.update()
    daily._build.assert_not_called()
    daily._swap.assert_not_called()


def test_invalid_staged_app_leaves_installed_app_alone(daily: ModuleType) -> None:
    daily._verify.side_effect = ["old", ValueError("invalid signature")]
    with pytest.raises(ValueError, match="invalid signature"):
        daily.update()
    daily._swap.assert_not_called()
    assert not daily.STATE.exists()


def test_failed_post_install_verification_exchanges_original_back(daily: ModuleType) -> None:
    daily._verify.side_effect = ["old", "new", "old", ValueError("invalid signature")]
    with pytest.raises(ValueError, match="invalid signature"):
        daily.update()
    assert daily._swap.call_count == 2
    assert not daily.STATE.exists()

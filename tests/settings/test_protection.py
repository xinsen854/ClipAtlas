import json
from pathlib import Path

import pytest

from clipatlas.app_state import build_settings_store
from clipatlas.settings import protection
from clipatlas.settings.models import SettingsPatch
from clipatlas.settings.store import SettingsStore

_FIELDS = ("bailian_api_key", "qwen_api_key", "embedding_api_key", "speech_api_key")


@pytest.mark.skipif(not protection.WINDOWS, reason="Requires native Windows DPAPI")
def test_windows_migration_round_trip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "settings.json"
    values = {field: f"fixture-{i}-示例" for i, field in enumerate(_FIELDS)}
    path.write_text(json.dumps({**values, "embedding_dimensions": 1024}), encoding="utf-8")
    monkeypatch.setenv("CLIPATLAS_SETTINGS_FILE", str(path))
    # A read-only LAN store must not rewrite a legacy config.
    before = path.read_bytes()
    SettingsStore(path, environment={}).apply_missing_environment()
    assert path.read_bytes() == before
    build_settings_store()
    migrated = path.read_text(encoding="utf-8")
    for field in _FIELDS:
        assert set(json.loads(migrated)[field]) == {"dpapi-user-v1"}
        assert values[field] not in migrated
    store = SettingsStore(path, environment={})
    store.migrate_windows_secrets()
    assert path.read_text(encoding="utf-8") == migrated
    decoded = store.read_persisted()
    assert decoded.embedding_dimensions == 1024
    for field, value in values.items():
        assert getattr(decoded, field) == value
        assert value not in store.public_snapshot().model_dump_json()
    store.update(SettingsPatch(speech_api_key="replacement", clear_qwen_api_key=True))
    assert "replacement" not in path.read_text(encoding="utf-8")
    restored = SettingsStore(path, environment={}).read_persisted()
    assert restored.speech_api_key == "replacement"
    assert restored.qwen_api_key is None
    assert restored.bailian_api_key == values["bailian_api_key"]


def test_protection_failure_does_not_replace_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(value: str) -> dict[str, str]:
        raise protection.SecretStorageError("unavailable")

    monkeypatch.setattr(protection, "WINDOWS", True)
    monkeypatch.setattr(protection, "protect", fail)
    path = tmp_path / "settings.json"
    path.write_text('{"qwen_api_key":"legacy"}', encoding="utf-8")
    before = path.read_bytes()
    store = SettingsStore(path, environment={})
    with pytest.raises(protection.SecretStorageError):
        store.migrate_windows_secrets()
    with pytest.raises(protection.SecretStorageError):
        store.update(SettingsPatch(speech_api_key="do-not-save"))
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("blob", [{"dpapi-user-v1": "!!!"}, {"dpapi-user-v1": "YWJj"}, {"v2": ""}])
def test_unreadable_key_is_not_a_literal_or_overwritten(
    tmp_path: Path, blob: dict[str, str]
) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"bailian_api_key": blob}), encoding="utf-8")
    before = path.read_bytes()
    store = SettingsStore(path, environment={})
    with pytest.raises(protection.SecretStorageError):
        store.update(SettingsPatch(qwen_default_model="model"))
    assert path.read_bytes() == before


def test_environment_keys_are_not_persisted(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path, environment={"DASHSCOPE_API_KEY": "env-only"})
    store.update(SettingsPatch(qwen_default_model="model"))
    assert store.resolve_secret("bailian_api_key") == "env-only"
    assert "env-only" not in path.read_text(encoding="utf-8")

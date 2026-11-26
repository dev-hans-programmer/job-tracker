import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_environment_overrides_dotenv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pytest.TempPathFactory
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("JOB_TRACKER_ENVIRONMENT=staging\n", encoding="utf-8")
    monkeypatch.delenv("JOB_TRACKER_ENVIRONMENT", raising=False)
    assert Settings(_env_file=env_file).environment == "staging"
    monkeypatch.setenv("JOB_TRACKER_ENVIRONMENT", "production")
    assert Settings(_env_file=env_file).environment == "production"


def test_invalid_environment_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOB_TRACKER_ENVIRONMENT", "invalid")
    with pytest.raises(ValidationError, match="environment"):
        Settings(_env_file=None)

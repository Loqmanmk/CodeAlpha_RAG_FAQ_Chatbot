from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import InvalidDatasetError
from app.main import create_app
from app.nlp.pipeline import PreprocessingPipeline


def test_startup_loads_dataset_and_preprocessor(app: FastAPI) -> None:
    with TestClient(app):
        assert len(app.state.faqs) >= 60
        assert isinstance(app.state.preprocessor, PreprocessingPipeline)
        assert app.state.preprocessor.tokens("Where are my orders?") == ["where", "order"]


def test_startup_fails_fast_on_missing_dataset(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, environment="test", faq_seed_path=tmp_path / "x.json")
    with pytest.raises(InvalidDatasetError), TestClient(create_app(settings)):
        pass

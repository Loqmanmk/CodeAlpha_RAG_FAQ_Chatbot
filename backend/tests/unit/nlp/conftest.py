import pytest
from spacy.language import Language

from app.core.config import Settings
from app.nlp.factory import build_preprocessor, load_spacy_model
from app.nlp.pipeline import PreprocessingPipeline
from app.nlp.steps import SpacyTokenizer


@pytest.fixture(scope="session")
def nlp() -> Language:
    return load_spacy_model("en_core_web_sm")


@pytest.fixture(scope="session")
def tokenizer(nlp: Language) -> SpacyTokenizer:
    return SpacyTokenizer(nlp)


@pytest.fixture(scope="session")
def pipeline() -> PreprocessingPipeline:
    return build_preprocessor(Settings(_env_file=None, nlp_max_input_chars=200))

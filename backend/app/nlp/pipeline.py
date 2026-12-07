"""The preprocessing pipeline: runs the steps in order and can explain itself."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.nlp.steps import SpacyTokenizer, TextStep, Token, TokenStep


@dataclass(frozen=True, slots=True)
class StepTrace:
    """What one step produced; used to make the NLP pipeline visible."""

    step: str
    output: str | list[str]


class PreprocessingPipeline:
    """Text steps, then a tokenizer, then token steps (implements ``TextPreprocessor``).

    The pipeline only orchestrates; every transformation lives in a step, so
    adding one (e.g. spelling correction) never touches this class.
    """

    def __init__(
        self,
        text_steps: Sequence[TextStep],
        tokenizer: SpacyTokenizer,
        token_steps: Sequence[TokenStep],
    ) -> None:
        self._text_steps = tuple(text_steps)
        self._tokenizer = tokenizer
        self._token_steps = tuple(token_steps)

    def tokens(self, text: str) -> list[str]:
        """Return the normalized terms of one text."""
        return self._finish(self._tokenizer(self._prepare(text)))

    def tokens_many(self, texts: Iterable[str]) -> list[list[str]]:
        """Batch version of ``tokens`` with identical output per text."""
        prepared = [self._prepare(text) for text in texts]
        return [self._finish(tokens) for tokens in self._tokenizer.many(prepared)]

    def normalize(self, text: str) -> str:
        """Return the normalized terms joined by single spaces."""
        return " ".join(self.tokens(text))

    def trace(self, text: str) -> list[StepTrace]:
        """Run every step and record its output, for demos and debugging."""
        traces = [StepTrace("input", text)]
        for text_step in self._text_steps:
            text = text_step(text)
            traces.append(StepTrace(text_step.name, text))
        tokens = self._tokenizer(text)
        traces.append(StepTrace(self._tokenizer.name, [t.text for t in tokens]))
        for token_step in self._token_steps:
            tokens = token_step(tokens)
            traces.append(StepTrace(token_step.name, [t.text for t in tokens]))
        return traces

    @property
    def step_names(self) -> list[str]:
        """Names of every step, in execution order."""
        return [
            *(s.name for s in self._text_steps),
            self._tokenizer.name,
            *(s.name for s in self._token_steps),
        ]

    def _prepare(self, text: str) -> str:
        for step in self._text_steps:
            text = step(text)
        return text

    def _finish(self, tokens: list[Token]) -> list[str]:
        for step in self._token_steps:
            tokens = step(tokens)
        return [t.text for t in tokens]

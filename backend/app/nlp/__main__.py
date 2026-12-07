"""Show what each preprocessing step does to a sentence.

Usage (inside the backend container):
    python -m app.nlp "Can I return the shoes I bought last week?"
"""

import sys

from app.core.config import get_settings
from app.nlp.factory import build_preprocessor

_DEFAULT_SENTENCE = "I'm NOT happy: my parcel still hasn't arrived after 10 days!"


def main(argv: list[str]) -> int:
    """Print one line per pipeline step."""
    sentence = " ".join(argv) or _DEFAULT_SENTENCE
    pipeline = build_preprocessor(get_settings())
    width = max(len(name) for name in ["input", *pipeline.step_names])
    for trace in pipeline.trace(sentence):
        print(f"{trace.step:<{width}} | {trace.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

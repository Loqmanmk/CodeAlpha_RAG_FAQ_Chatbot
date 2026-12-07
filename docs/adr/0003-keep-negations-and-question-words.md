# 3. Keep negations and question words during stopword removal

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

spaCy's English stopword list includes negations ("not", "no", "never", and the "n't" of contractions) and question words ("how", "when", "where", "why", "what", "which", "who"). In an FAQ these words carry intent:

- "My order has **not** arrived" and "My order has arrived" ask different things.
- "**How** long does delivery take?" and "**When** will my order ship?" point to different answers.

Removing them makes different questions look the same to the lexical retriever.

## Decision

`RemoveStopwords` drops spaCy stopwords except a keep-list of negations and question words (`DEFAULT_KEEP_WORDS` in `app/nlp/steps.py`). A token is kept if its text or its lemma is in the list, so "n't" survives and is lemmatized to "not".

## Consequences

- Negated and differently-phrased questions stay distinguishable.
- Question words appear in many FAQs, so TF-IDF gives them a low weight automatically; they can help but cannot dominate a match.
- The keep-list is a constructor argument, so it can be tuned (or emptied) without changing the step. The effect is measured in the evaluation phase.

"""Question fingerprinting and lightweight similarity checks.

The fingerprint gives exact-duplicate protection (also enforced by a database
constraint). The similarity check is an extra lexical safeguard against close
paraphrases; it is not a guarantee of semantic uniqueness.
"""
import hashlib
import re
import unicodedata

SIMILARITY_THRESHOLD = 0.8
STOPWORDS = frozenset(
    "a an the of to in on for and or is are was were be by with which what when where who how why does do "
    "this that these those it its as at from following best most should would could can will your you".split()
)


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def fingerprint(question_text):
    return hashlib.sha256(normalize(question_text).encode("utf-8")).hexdigest()


def _tokens(text):
    return {token for token in normalize(text).split() if token not in STOPWORDS}


def similarity(first, second):
    """Jaccard similarity of content words, in [0, 1]."""
    return _jaccard(_tokens(first), _tokens(second))


def find_duplicates(candidates, history):
    """Return indexes of candidate questions that duplicate or closely resemble each other or history.

    `candidates` are validated question dicts; `history` is a list of (fingerprint, question_text).
    """
    history_fingerprints = {digest for digest, _ in history}
    history_tokens = [_tokens(text) for _, text in history]
    duplicates = set()
    accepted_tokens = []
    for index, question in enumerate(candidates):
        tokens = _tokens(question["question_text"])
        if question["fingerprint"] in history_fingerprints or any(
            _jaccard(tokens, other) >= SIMILARITY_THRESHOLD for other in (*history_tokens, *accepted_tokens)
        ):
            duplicates.add(index)
            continue
        accepted_tokens.append(tokens)
    return duplicates


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)

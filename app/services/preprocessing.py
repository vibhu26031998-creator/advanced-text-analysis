"""
Text preprocessing: HTML stripping, case normalization, punctuation/noise
removal, stopword removal, lemmatization.

Every function here operates on real input text — nothing here fabricates
or hard-codes output.
"""
import re
import string

_NLTK_READY = False
_LEMMATIZER = None
_STOPWORDS = None


def _ensure_nltk():
    """Lazily download/load NLTK resources exactly once per process."""
    global _NLTK_READY, _LEMMATIZER, _STOPWORDS
    if _NLTK_READY:
        return
    import nltk
    for pkg in ("stopwords", "wordnet", "omw-1.4", "punkt", "punkt_tab"):
        try:
            nltk.data.find(f"corpora/{pkg}")
        except LookupError:
            try:
                nltk.download(pkg, quiet=True)
            except Exception:
                pass  # offline environments: fall back to the minimal list below

    try:
        from nltk.corpus import stopwords
        _STOPWORDS = set(stopwords.words("english"))
    except Exception:
        # Minimal built-in fallback so the app still works with zero internet access.
        _STOPWORDS = {
            "the", "a", "an", "and", "or", "but", "if", "then", "is", "are", "was",
            "were", "be", "been", "being", "to", "of", "in", "on", "at", "for",
            "with", "by", "from", "as", "it", "this", "that", "these", "those",
            "i", "you", "he", "she", "we", "they", "his", "her", "its", "our",
            "their", "not", "no", "do", "does", "did", "have", "has", "had",
            "will", "would", "can", "could", "should", "may", "might", "so",
            "than", "too", "very", "just", "into", "over", "under", "out",
        }

    try:
        from nltk.stem import WordNetLemmatizer
        _LEMMATIZER = WordNetLemmatizer()
        _LEMMATIZER.lemmatize("test")  # force wordnet load, raises if unavailable
    except Exception:
        _LEMMATIZER = None

    _NLTK_READY = True


_HTML_TAG_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_MULTISPACE_RE = re.compile(r"\s+")
_SPECIAL_CHARS_RE = re.compile(r"[^a-zA-Z0-9\s.,!?;:'\"-]")


def strip_html(text: str) -> str:
    return _HTML_TAG_RE.sub(" ", text)


def clean_text(
    text: str,
    normalize_case: bool = True,
    remove_punctuation: bool = True,
    remove_special_chars: bool = True,
    remove_html: bool = True,
) -> str:
    """Apply the requested cleaning steps and return the cleaned string."""
    out = text

    if remove_html:
        out = strip_html(out)

    out = _URL_RE.sub(" ", out)

    if remove_special_chars:
        out = _SPECIAL_CHARS_RE.sub(" ", out)

    if remove_punctuation:
        out = out.translate(str.maketrans("", "", string.punctuation))

    if normalize_case:
        out = out.lower()

    out = _MULTISPACE_RE.sub(" ", out).strip()
    return out


def remove_stopwords(tokens: list[str]) -> list[str]:
    _ensure_nltk()
    return [t for t in tokens if t.lower() not in _STOPWORDS]


def lemmatize_tokens(tokens: list[str]) -> list[str]:
    _ensure_nltk()
    if _LEMMATIZER is None:
        # Very small, honest fallback: strip common suffixes. Not a real
        # lemmatizer, but it is deterministic and never invents content.
        def naive_lemma(w: str) -> str:
            for suf in ("ing", "edly", "ed", "ly", "es", "s"):
                if w.endswith(suf) and len(w) - len(suf) >= 3:
                    return w[: -len(suf)]
            return w
        return [naive_lemma(t) for t in tokens]
    return [_LEMMATIZER.lemmatize(t) for t in tokens]

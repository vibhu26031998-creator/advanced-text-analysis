import re


def tokenize(text: str) -> list[str]:
    """Word-level tokenization with an NLTK-first, regex-fallback strategy."""
    try:
        import nltk
        try:
            nltk.data.find("tokenizers/punkt_tab")
        except LookupError:
            try:
                nltk.download("punkt_tab", quiet=True)
                nltk.download("punkt", quiet=True)
            except Exception:
                pass
        from nltk.tokenize import word_tokenize
        tokens = word_tokenize(text)
        return [t for t in tokens if re.search(r"[a-zA-Z0-9]", t)]
    except Exception:
        return re.findall(r"[A-Za-z0-9']+", text)

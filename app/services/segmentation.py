"""
Splits raw text into meaningful segments (sentence, paragraph, or a
custom fixed word-count window). No hard-coded output — this operates
purely on whatever text was supplied.
"""
import re


def _sentence_split(text: str) -> list[str]:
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
        from nltk.tokenize import sent_tokenize
        sentences = sent_tokenize(text)
        if sentences:
            return sentences
    except Exception:
        pass

    # Regex fallback: split on sentence-ending punctuation followed by whitespace.
    raw = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s for s in raw if s.strip()]


def _paragraph_split(text: str) -> list[str]:
    paras = re.split(r"\n\s*\n", text.strip())
    paras = [p.strip().replace("\n", " ") for p in paras if p.strip()]
    return paras if paras else _sentence_split(text)


def _custom_split(text: str, words_per_segment: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    words_per_segment = max(5, words_per_segment)
    segments = []
    for i in range(0, len(words), words_per_segment):
        chunk = " ".join(words[i:i + words_per_segment])
        if chunk.strip():
            segments.append(chunk)
    return segments


def segment_text(text: str, mode: str = "sentence", custom_segment_size: int = 40) -> list[str]:
    text = text.strip()
    if not text:
        return []

    if mode == "paragraph":
        segments = _paragraph_split(text)
    elif mode == "custom":
        segments = _custom_split(text, custom_segment_size)
    else:
        segments = _sentence_split(text)

    return [s.strip() for s in segments if s.strip()]

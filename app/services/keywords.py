"""
Keyword / key-phrase extraction. Uses the TF-IDF scores already computed
for the dataset (features.py) as the relevance signal, combined with raw
in-segment frequency counts. This is a genuine statistical method (not a
static list) and naturally surfaces different keywords for different text.
"""
from collections import Counter

from app.services.features import top_terms_for_row


def extract_segment_keywords(vectorizer, matrix, row_index: int, tokens: list[str], top_n: int = 8) -> list[dict]:
    top_terms = top_terms_for_row(vectorizer, matrix, row_index, top_n=top_n)
    freq = Counter(t.lower() for t in tokens)

    results = []
    for term, score in top_terms:
        # ngram terms (e.g. "smart manufacturing") won't be in the unigram
        # frequency counter directly — approximate with the first word's count.
        first_word = term.split()[0]
        frequency = freq.get(term, freq.get(first_word, 1))
        results.append({
            "keyword": term,
            "relevance_score": round(score, 4),
            "frequency": frequency,
        })
    return results

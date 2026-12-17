from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AnalysisConfig(BaseModel):
    """User-configurable pipeline settings — POSTed from the New Analysis page."""

    # Preprocessing
    normalize_case: bool = True
    remove_punctuation: bool = True
    remove_special_chars: bool = True
    remove_html: bool = True
    remove_stopwords: bool = True
    lemmatize: bool = True

    # Segmentation
    segmentation_mode: str = "sentence"   # sentence | paragraph | custom
    custom_segment_size: int = 40         # words per segment, if custom

    # Feature extraction
    use_tfidf: bool = True
    use_embeddings: bool = True

    # Analysis
    analyze_sentiment: bool = True
    analyze_keywords: bool = True
    analyze_topics: bool = True
    analyze_similarity: bool = True
    topic_count: int = 5


class SegmentDetail(BaseModel):
    id: int
    segment_index: int
    original_text: str
    processed_text: str
    tokens: list[str]
    lemmas: list[str]
    token_count: int
    sentiment_label: str | None = None
    sentiment_confidence: float | None = None
    keywords: list[dict]
    topic_label: str | None = None
    topic_probability: float | None = None

    class Config:
        from_attributes = True

import enum
from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Text, Float, ForeignKey, DateTime, Boolean, Enum
)
from sqlalchemy.orm import relationship

from app.database import Base


class UserRole(str, enum.Enum):
    admin = "admin"
    analyst = "analyst"
    business_user = "business_user"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.analyst, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    datasets = relationship("Dataset", back_populates="owner")


class DatasetStatus(str, enum.Enum):
    uploaded = "uploaded"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class Dataset(Base):
    """
    A Dataset represents one analysis run: either pasted text or an
    uploaded file (or fetched URL), plus everything computed from it.
    """
    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    source_type = Column(String(30), nullable=False)  # text | txt | csv | json | url
    source_ref = Column(String(500), nullable=True)   # filename or URL, if any
    raw_text = Column(Text, nullable=False)
    status = Column(Enum(DatasetStatus), default=DatasetStatus.uploaded, nullable=False)
    error_message = Column(Text, nullable=True)

    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    upload_date = Column(DateTime, default=datetime.utcnow)

    # Configuration used for this run (stored so history is reproducible)
    config_json = Column(Text, nullable=True)

    # Summary stats, filled in once processing completes
    total_words = Column(Integer, default=0)
    total_segments = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    unique_tokens = Column(Integer, default=0)
    processing_time_seconds = Column(Float, default=0.0)

    overall_sentiment = Column(String(20), nullable=True)
    positive_pct = Column(Float, default=0.0)
    negative_pct = Column(Float, default=0.0)
    neutral_pct = Column(Float, default=0.0)
    avg_confidence = Column(Float, default=0.0)

    sentiment_method = Column(String(120), nullable=True)     # e.g. "transformer:distilbert-sst2" or "vader-fallback"
    embedding_method = Column(String(120), nullable=True)     # e.g. "sentence-transformers:all-MiniLM-L6-v2" or "tfidf-fallback"
    topic_method = Column(String(60), nullable=True)          # "nmf" or "lda"

    owner = relationship("User", back_populates="datasets")
    segments = relationship("Segment", back_populates="dataset", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="dataset", cascade="all, delete-orphan")


class Segment(Base):
    __tablename__ = "segments"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=False)
    segment_index = Column(Integer, nullable=False)  # order within dataset

    original_text = Column(Text, nullable=False)
    processed_text = Column(Text, nullable=False)
    tokens_json = Column(Text, nullable=False)   # JSON list of tokens (post stopword/lemma)
    lemmas_json = Column(Text, nullable=False)   # JSON list of lemmas
    token_count = Column(Integer, default=0)

    top_tfidf_terms_json = Column(Text, nullable=True)  # JSON [[term, score], ...]

    created_at = Column(DateTime, default=datetime.utcnow)

    dataset = relationship("Dataset", back_populates="segments")
    sentiment = relationship("Sentiment", back_populates="segment", uselist=False, cascade="all, delete-orphan")
    keywords = relationship("Keyword", back_populates="segment", cascade="all, delete-orphan")
    topics = relationship("Topic", back_populates="segment", cascade="all, delete-orphan")


class Sentiment(Base):
    __tablename__ = "sentiments"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False, unique=True)
    label = Column(String(20), nullable=False)       # positive | negative | neutral
    confidence = Column(Float, nullable=False)
    method = Column(String(120), nullable=True)

    segment = relationship("Segment", back_populates="sentiment")


class Keyword(Base):
    __tablename__ = "keywords"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)
    keyword = Column(String(200), nullable=False)
    relevance_score = Column(Float, nullable=False)
    frequency = Column(Integer, nullable=False)

    segment = relationship("Segment", back_populates="keywords")


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)
    topic_index = Column(Integer, nullable=False)         # cluster/topic number within the dataset
    topic_label = Column(String(300), nullable=False)     # derived from top terms, never static
    probability_score = Column(Float, nullable=False)
    top_terms_json = Column(Text, nullable=True)

    segment = relationship("Segment", back_populates="topics")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=False)
    generated_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    generated_date = Column(DateTime, default=datetime.utcnow)
    pdf_path = Column(String(500), nullable=True)
    docx_path = Column(String(500), nullable=True)

    dataset = relationship("Dataset", back_populates="reports")

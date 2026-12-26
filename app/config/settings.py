from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Process configuration loaded once from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        populate_by_name=True,
    )

    app_name: str = "scrag"
    environment: str = "local"
    log_level: str = "INFO"
    database_url: str
    qdrant_url: str = "http://localhost:6333"
    pdf_max_pages: int = Field(default=500, alias="CSRAG_PDF_MAX_PAGES")
    pdf_max_file_size_mb: int = Field(default=50, alias="CSRAG_PDF_MAX_FILE_SIZE_MB")
    pdf_do_ocr: bool = Field(default=False, alias="CSRAG_PDF_DO_OCR")
    chunk_size_words: int = Field(default=600, alias="CSRAG_CHUNK_SIZE_WORDS")
    chunk_overlap_words: int = Field(default=100, alias="CSRAG_CHUNK_OVERLAP_WORDS")
    qdrant_collection: str = Field(default="documents", alias="CSRAG_QDRANT_COLLECTION")
    search_k: int = Field(default=10, alias="CSRAG_SEARCH_K")
    embedding_model: str = Field(default="text-embedding-3-small", alias="CSRAG_EMBEDDING_MODEL")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    decision_model: str = Field(default="gpt-6-luna", alias="CSRAG_DECISION_MODEL")
    grade_correct_threshold: float = Field(default=0.7, alias="CSRAG_GRADE_CORRECT_THRESHOLD")
    grade_incorrect_threshold: float = Field(default=0.3, alias="CSRAG_GRADE_INCORRECT_THRESHOLD")
    sentence_keep_threshold: float = Field(default=0.5, alias="CSRAG_SENTENCE_KEEP_THRESHOLD")
    utility_threshold: float = Field(default=0.5, alias="CSRAG_UTILITY_THRESHOLD")
    generation_model: str = Field(default="gpt-6.3-astra", alias="CSRAG_GENERATION_MODEL")
    rewrite_model: str = Field(default="gpt-6.3-astra", alias="CSRAG_REWRITE_MODEL")

    @field_validator("database_url")
    @classmethod
    def database_url_is_postgres(cls, value: str) -> str:
        if value.startswith("postgresql://") or value.startswith("postgresql+psycopg://"):
            return value
        raise ValueError("database_url must be a PostgreSQL URL")

    @field_validator("qdrant_url")
    @classmethod
    def qdrant_url_is_http(cls, value: str) -> str:
        if value.startswith("http://") or value.startswith("https://"):
            return value
        raise ValueError("qdrant_url must be an HTTP URL")

    @field_validator("pdf_max_pages", "pdf_max_file_size_mb")
    @classmethod
    def pdf_limits_are_positive(cls, value: int) -> int:
        if value > 0:
            return value
        raise ValueError("must be greater than 0")

    @field_validator("chunk_size_words", "chunk_overlap_words", "search_k")
    @classmethod
    def chunk_limits_are_positive(cls, value: int) -> int:
        if value > 0:
            return value
        raise ValueError("must be greater than 0")

    @field_validator(
        "grade_correct_threshold",
        "grade_incorrect_threshold",
        "sentence_keep_threshold",
        "utility_threshold",
    )
    @classmethod
    def thresholds_are_probabilities(cls, value: float) -> float:
        if 0 <= value <= 1:
            return value
        raise ValueError("must be between 0 and 1")

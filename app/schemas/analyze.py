from typing import Annotated

from pydantic import BaseModel, Field, field_validator, model_validator

BookId = Annotated[int, Field(strict=True, ge=1)]


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1)
    vocab_book_ids: list[BookId]
    phrase_book_ids: list[BookId]
    exclude_basic_words: bool = False

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str):
        if not value.strip():
            raise ValueError("Text must not be blank")
        return value

    @field_validator("vocab_book_ids", "phrase_book_ids")
    @classmethod
    def unique_ids(cls, value):
        unique = list(dict.fromkeys(value))
        if len(unique) > 3:
            raise ValueError("Select at most 3 distinct books of each type")
        return unique

    @model_validator(mode="after")
    def require_book(self):
        if not self.vocab_book_ids and not self.phrase_book_ids:
            raise ValueError("Select at least one book")
        return self


class BookSource(BaseModel):
    id: int
    name: str
    entry_numbers: list[int] | None = None


class BookCoverage(BookSource):
    covered_count: int
    coverage: float


class PhraseMatch(BaseModel):
    phrase: str
    text: str
    start_char: int
    end_char: int


class PhraseSupport(BaseModel):
    status: str
    reason: str


class BasicWordFilter(BaseModel):
    source_name: str
    source_url: str
    excluded_word_frequency: dict[str, int]


class AnalyzeResponse(BaseModel):
    basic_word_filter: BasicWordFilter | None = None
    coverage: float
    covered_count: int
    target_count: int
    expected_words: list[str]
    unknown_words: list[str]
    found_phrases: list[str]
    phrase_matches: list[PhraseMatch]
    phrase_support: dict[str, PhraseSupport]
    expected_word_frequency: dict[str, int]
    unknown_word_frequency: dict[str, int]
    phrase_frequency: dict[str, int]
    word_sources: dict[str, list[BookSource]]
    phrase_sources: dict[str, list[BookSource]]
    vocab_book_coverages: list[BookCoverage]
    phrase_book_coverages: list[BookCoverage]

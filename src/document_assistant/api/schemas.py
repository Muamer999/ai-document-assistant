from pydantic import BaseModel, ConfigDict, Field


class PageResponse(BaseModel):
    """Text and original page number of a PDF page."""

    page_number: int = Field(ge=1)
    text: str


class ExtractionResponse(BaseModel):
    """Response containing text extracted from an uploaded document."""

    filename: str
    text: str
    character_count: int
    pages: list[PageResponse] = Field(default_factory=list)


class IndexResponse(BaseModel):
    filename: str
    chunk_count: int


class SearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1)
    k: int = Field(default=3, ge=1)
    min_score: float | None = Field(default=None, ge=-1, le=1)

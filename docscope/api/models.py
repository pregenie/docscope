"""Pydantic models for API request/response"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DocumentFormat(str, Enum):
    """Document format types"""

    MARKDOWN = "markdown"
    TEXT = "text"
    HTML = "html"
    PDF = "pdf"
    JSON = "json"
    YAML = "yaml"
    CODE = "code"
    NOTEBOOK = "notebook"
    OFFICE = "office"
    IMAGE = "image"
    UNKNOWN = "unknown"


class DocumentStatus(str, Enum):
    """Document status"""

    PENDING = "pending"
    INDEXED = "indexed"
    FAILED = "failed"
    UPDATED = "updated"
    DELETED = "deleted"


# Request Models


class DocumentCreate(BaseModel):
    """Request model for creating a document"""

    path: str
    title: str
    content: str
    format: DocumentFormat
    tags: list[str] | None = []
    category: str | None = None
    metadata: dict[str, Any] | None = {}

    class Config:
        json_schema_extra = {
            "example": {
                "path": "/docs/guide.md",
                "title": "Getting Started Guide",
                "content": "# Getting Started\n\nWelcome to DocScope!",
                "format": "markdown",
                "tags": ["guide", "documentation"],
                "category": "tutorials",
            }
        }


class DocumentUpdate(BaseModel):
    """Request model for updating a document"""

    title: str | None = None
    content: str | None = None
    tags: list[str] | None = None
    category: str | None = None
    metadata: dict[str, Any] | None = None


class SearchRequest(BaseModel):
    """Request model for search"""

    query: str = Field(..., min_length=1, max_length=500)
    filters: dict[str, Any] | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
    sort_by: str | None = None
    facets: bool = True
    highlight: bool = True

    class Config:
        json_schema_extra = {
            "example": {
                "query": "authentication",
                "filters": {"format": "markdown"},
                "limit": 10,
                "offset": 0,
                "facets": True,
                "highlight": True,
            }
        }


class ScanRequest(BaseModel):
    """Request model for scanning documents"""

    paths: list[str]
    recursive: bool = True
    formats: list[str] | None = None
    incremental: bool = False
    since: datetime | None = None

    class Config:
        json_schema_extra = {
            "example": {
                "paths": ["/docs", "/README.md"],
                "recursive": True,
                "formats": ["md", "txt", "json"],
                "incremental": False,
            }
        }


class CategoryCreate(BaseModel):
    """Request model for creating a category"""

    name: str = Field(..., min_length=1, max_length=100)
    parent_id: str | None = None
    description: str | None = None
    color: str | None = None
    icon: str | None = None


class TagCreate(BaseModel):
    """Request model for creating a tag"""

    name: str = Field(..., min_length=1, max_length=50)
    color: str | None = None
    description: str | None = None


# Response Models


class DocumentResponse(BaseModel):
    """Response model for a document"""

    id: str
    path: str
    title: str
    content: str
    format: DocumentFormat
    size: int
    content_hash: str
    created_at: datetime
    modified_at: datetime
    indexed_at: datetime | None
    category: str | None
    tags: list[str]
    metadata: dict[str, Any]
    status: DocumentStatus

    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    """Response model for document list"""

    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int
    pages: int


class SearchResultItem(BaseModel):
    """Search result item"""

    document_id: str
    title: str
    path: str
    score: float
    snippet: str
    format: DocumentFormat
    category: str | None
    tags: list[str]
    highlights: list[str] | None = []
    modified_at: datetime | None = None

    class Config:
        from_attributes = True


class SearchResponse(BaseModel):
    """Response model for search results"""

    query: str
    results: list[SearchResultItem]
    total: int
    facets: dict[str, dict[str, int]] | None
    suggestions: list[str] | None
    duration: float


class ScanResponse(BaseModel):
    """Response model for scan operation"""

    total: int
    successful: int
    failed: int
    skipped: int
    errors: list[dict[str, str]]
    duration: float
    documents_found: int = 0
    new_documents: int = 0
    updated_documents: int = 0


class CategoryResponse(BaseModel):
    """Response model for a category"""

    id: str
    name: str
    parent_id: str | None
    description: str | None
    color: str | None
    icon: str | None
    document_count: int
    children: list["CategoryResponse"] | None = []

    class Config:
        from_attributes = True


class TagResponse(BaseModel):
    """Response model for a tag"""

    id: str
    name: str
    color: str | None
    description: str | None
    document_count: int
    usage_count: int

    class Config:
        from_attributes = True


class StatsResponse(BaseModel):
    """Response model for statistics"""

    documents: int
    categories: int
    tags: int
    index_size_mb: float
    database_size_mb: float | None
    formats: dict[str, int]
    last_scan: datetime | None
    last_index_update: datetime | None


class HealthResponse(BaseModel):
    """Response model for health check"""

    status: str
    version: str
    timestamp: datetime
    services: dict[str, bool]

    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": "2024-01-15T10:30:00Z",
                "services": {"database": True, "search_index": True, "scanner": True},
            }
        }


class ErrorResponse(BaseModel):
    """Response model for errors"""

    error: str
    message: str
    details: dict[str, Any] | None = None

    class Config:
        json_schema_extra = {
            "example": {
                "error": "NotFound",
                "message": "Document not found",
                "details": {"id": "doc123"},
            }
        }


class WebSocketMessage(BaseModel):
    """WebSocket message model"""

    type: str
    data: dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.now)


# Update forward references
CategoryResponse.model_rebuild()

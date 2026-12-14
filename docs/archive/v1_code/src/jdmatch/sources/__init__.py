"""공고 소스 (F1, D-018, D-019). 어떤 소스든 list[JobPosting] 을 돌려준다."""
from .base import PostingSource, get_source

__all__ = ["PostingSource", "get_source"]

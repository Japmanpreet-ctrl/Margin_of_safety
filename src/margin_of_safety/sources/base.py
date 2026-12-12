"""Base interfaces for primary-source adapters."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List


@dataclass
class SourceSearchResult:
    agency: str
    title: str
    url: str
    report_number: str = ""
    publication_date: str = ""
    pdf_url: str = ""
    abstract: str = ""
    source_type: str = "primary_report"
    copyright_or_license_status: str = "public_domain_us_gov"


class BaseSourceAdapter(ABC):
    """Abstract base class for official primary-source connectors."""

    agency: str = ""
    name: str = ""
    is_automated: bool = True

    @abstractmethod
    def search(self, query: str, limit: int = 5) -> List[SourceSearchResult]:
        """Search the official source for matching engineering reports."""

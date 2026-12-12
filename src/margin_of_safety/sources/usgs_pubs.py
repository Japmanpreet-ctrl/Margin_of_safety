"""USGS Publications Warehouse primary-source adapter."""

from typing import List
import urllib.parse

from margin_of_safety.sources.base import BaseSourceAdapter, SourceSearchResult
from margin_of_safety.sources.http_client import HttpClient


class UsgsPubsAdapter(BaseSourceAdapter):
    """Adapter for https://pubs.usgs.gov/documentation/web_service_documentation."""

    agency = "USGS"
    name = "USGS Publications Warehouse"
    is_automated = True
    BASE_URL = "https://pubs.er.usgs.gov/pubs-services/publication/"

    def __init__(self, client: HttpClient) -> None:
        self.client = client

    def search(self, query: str, limit: int = 5) -> List[SourceSearchResult]:
        params = urllib.parse.urlencode({"q": query, "page_size": str(limit)})
        url = f"{self.BASE_URL}?{params}"
        resp = self.client.get(url, allowed_content_types=("application/json",))
        payload = resp.json()
        return self.parse_results(payload, limit=limit)

    @classmethod
    def parse_results(cls, payload: dict, limit: int = 5) -> List[SourceSearchResult]:
        results: List[SourceSearchResult] = []
        for item in payload.get("records", [])[:limit]:
            index_id = item.get("indexId", "")
            title = item.get("title", "Untitled USGS Publication")
            pub_year = str(item.get("publicationYear", "") or "")
            pdf_url = ""
            for link in item.get("links", []) or []:
                if link.get("type", {}).get("text") == "Document" or str(link.get("url", "")).endswith(".pdf"):
                    pdf_url = link.get("url", "")
                    break
            results.append(
                SourceSearchResult(
                    agency=cls.agency,
                    title=title,
                    url=f"https://pubs.usgs.gov/publication/{index_id}" if index_id else "https://pubs.usgs.gov/",
                    report_number=str(item.get("seriesNumber", "") or index_id),
                    publication_date=pub_year,
                    pdf_url=pdf_url,
                    abstract=item.get("docAbstract", "") or "",
                    source_type="usgs_publication",
                    copyright_or_license_status="public_domain_us_gov",
                )
            )
        return results

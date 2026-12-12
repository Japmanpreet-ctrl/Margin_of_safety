"""NASA Technical Reports Server (NTRS) primary-source adapter."""

from typing import List
import urllib.parse

from margin_of_safety.sources.base import BaseSourceAdapter, SourceSearchResult
from margin_of_safety.sources.http_client import HttpClient


class NasaNtrsAdapter(BaseSourceAdapter):
    """Adapter for https://ntrs.nasa.gov/api/openapi/."""

    agency = "NASA"
    name = "NASA Technical Reports Server (NTRS)"
    is_automated = True
    BASE_URL = "https://ntrs.nasa.gov/api/citations/search"

    def __init__(self, client: HttpClient) -> None:
        self.client = client

    def search(self, query: str, limit: int = 5) -> List[SourceSearchResult]:
        params = urllib.parse.urlencode({"q": query, "page[size]": str(limit)})
        url = f"{self.BASE_URL}?{params}"
        resp = self.client.get(url, allowed_content_types=("application/json",))
        payload = resp.json()
        return self.parse_results(payload, limit=limit)

    @classmethod
    def parse_results(cls, payload: dict, limit: int = 5) -> List[SourceSearchResult]:
        results: List[SourceSearchResult] = []
        for item in payload.get("results", [])[:limit]:
            cid = item.get("id", "")
            title = item.get("title", "Untitled NASA Report")
            pub_date = ""
            dist = item.get("distributionDate") or ""
            if dist:
                pub_date = str(dist)[:10]
            pdf_url = ""
            for dl in item.get("downloads", []) or []:
                links = dl.get("links", {})
                if links.get("pdf"):
                    pdf_url = f"https://ntrs.nasa.gov{links['pdf']}"
                    break
            results.append(
                SourceSearchResult(
                    agency=cls.agency,
                    title=title,
                    url=f"https://ntrs.nasa.gov/citations/{cid}" if cid else "https://ntrs.nasa.gov/",
                    report_number=str(cid),
                    publication_date=pub_date,
                    pdf_url=pdf_url,
                    abstract=item.get("abstract", "") or "",
                    source_type="technical_report",
                    copyright_or_license_status="public_domain_us_gov",
                )
            )
        return results

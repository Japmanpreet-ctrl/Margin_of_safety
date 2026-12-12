"""NTSB CAROL / Developer Portal primary-source adapter."""

from typing import List
import urllib.parse

from margin_of_safety.sources.base import BaseSourceAdapter, SourceSearchResult
from margin_of_safety.sources.http_client import HttpClient


class NtsbAdapter(BaseSourceAdapter):
    """Adapter for NTSB CAROL public query endpoint with manual-ingestion fallback."""

    agency = "NTSB"
    name = "NTSB CAROL Investigation Database"
    is_automated = True
    BASE_URL = "https://data.ntsb.gov/carol-main-public/api/Query/Main"

    def __init__(self, client: HttpClient) -> None:
        self.client = client

    def search(self, query: str, limit: int = 5) -> List[SourceSearchResult]:
        params = urllib.parse.urlencode({"query": query, "pageSize": str(limit)})
        url = f"{self.BASE_URL}?{params}"
        resp = self.client.get(url, allowed_content_types=("application/json",))
        payload = resp.json()
        return self.parse_results(payload, limit=limit)

    @classmethod
    def parse_results(cls, payload: dict, limit: int = 5) -> List[SourceSearchResult]:
        results: List[SourceSearchResult] = []
        for item in payload.get("Results", [])[:limit]:
            ntsb_no = item.get("NtsbNo") or item.get("MKey") or ""
            event_date = str(item.get("EventDate", "") or "")[:10]
            city = item.get("City", "")
            state = item.get("State", "")
            loc = ", ".join(p for p in (city, state) if p)
            title = item.get("Title") or f"NTSB Investigation {ntsb_no} ({loc})".strip()
            results.append(
                SourceSearchResult(
                    agency=cls.agency,
                    title=title,
                    url=f"https://www.ntsb.gov/Pages/CAROL.aspx?ntsbno={ntsb_no}" if ntsb_no else "https://www.ntsb.gov/pages/CAROL.aspx",
                    report_number=str(ntsb_no),
                    publication_date=event_date,
                    pdf_url="",
                    abstract=item.get("ProbableCause", "") or "",
                    source_type="investigation_report",
                    copyright_or_license_status="public_domain_us_gov",
                )
            )
        return results

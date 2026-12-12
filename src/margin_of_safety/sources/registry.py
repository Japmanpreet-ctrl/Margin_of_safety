"""Registry of official primary sources and their integration status."""

from dataclasses import dataclass
from typing import Dict, List

from margin_of_safety.sources.base import BaseSourceAdapter
from margin_of_safety.sources.http_client import HttpClient
from margin_of_safety.sources.nasa_ntrs import NasaNtrsAdapter
from margin_of_safety.sources.ntsb import NtsbAdapter
from margin_of_safety.sources.usgs_pubs import UsgsPubsAdapter


@dataclass(frozen=True)
class SourceRegistryEntry:
    key: str
    agency: str
    name: str
    docs_url: str
    integration_status: str  # "automated" | "manual_ingestion"
    notes: str


REGISTRY_ENTRIES: List[SourceRegistryEntry] = [
    SourceRegistryEntry("nasa_ntrs", "NASA", "NASA Technical Reports Server", "https://ntrs.nasa.gov/api/openapi/", "automated", "Public JSON search API"),
    SourceRegistryEntry("usgs_pubs", "USGS", "USGS Publications Warehouse", "https://pubs.usgs.gov/documentation/web_service_documentation", "automated", "Public JSON search API"),
    SourceRegistryEntry("ntsb_carol", "NTSB", "NTSB CAROL & Developer Portal", "https://developer.ntsb.gov/", "automated", "Public query API + manual PDF fallback"),
    SourceRegistryEntry("noaa", "NOAA", "NOAA Technical Reports & Data", "https://www.noaa.gov/", "manual_ingestion", "Portal-based reports; manual URL/PDF ingestion"),
    SourceRegistryEntry("nist", "NIST", "NIST Structural & Disaster Studies", "https://www.nist.gov/", "manual_ingestion", "PDF investigation reports; manual ingestion"),
    SourceRegistryEntry("csb", "US CSB", "U.S. Chemical Safety Board", "https://www.csb.gov/investigations/", "manual_ingestion", "Website investigation reports & animations"),
    SourceRegistryEntry("usace", "USACE", "U.S. Army Corps of Engineers", "https://www.usace.army.mil/", "manual_ingestion", "Dam/levee engineering reports; manual ingestion"),
    SourceRegistryEntry("faa", "FAA", "Federal Aviation Administration", "https://www.faa.gov/", "manual_ingestion", "Airworthiness directives & safety reports"),
    SourceRegistryEntry("doe", "DOE", "Department of Energy", "https://www.energy.gov/", "manual_ingestion", "Grid & energy incident reports"),
]


def get_automated_adapters(client: HttpClient) -> Dict[str, BaseSourceAdapter]:
    """Return instantiated automated primary-source adapters."""
    return {
        "nasa_ntrs": NasaNtrsAdapter(client),
        "usgs_pubs": UsgsPubsAdapter(client),
        "ntsb_carol": NtsbAdapter(client),
    }

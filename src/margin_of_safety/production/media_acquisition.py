"""Public media retrieval with explicit rights and provenance."""
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MarginOfSafetyResearch/1.0"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read()


def query(url, params):
    payload = json.loads(fetch(url + "?" + urllib.parse.urlencode(params)))
    if payload.get("error"):
        raise RuntimeError(str(payload["error"].get("info", payload["error"])))
    return payload


@dataclass
class Media:
    title: str
    source: str
    download: str
    creator: str = ""
    date: str = ""
    rights: str = "unknown"
    local_path: str = ""
    sha256: str = ""


def nasa_images(term):
    data = query("https://images-api.nasa.gov/search", {"q": term, "media_type": "image"})
    result = []
    for item in data.get("collection", {}).get("items", [])[:5]:
        d = item.get("data", [{}])[0]
        links = item.get("links", [])
        if links:
            result.append(Media(d.get("title", ""), item.get("href", links[0].get("href", "")),
                                links[0].get("href", ""), d.get("photographer", ""),
                                d.get("date_created", "")))
    return result


def smithsonian(term, api_key):
    data = query("https://api.si.edu/openaccess/api/v1.0/search",
                 {"q": term, "api_key": api_key, "rows": 5})
    result = []
    for row in data.get("response", {}).get("rows", []):
        content = row.get("content", {}).get("descriptiveNonRepeating", {})
        for m in content.get("online_media", {}).get("media", []):
            if m.get("content") and m.get("usage", {}).get("access") == "CC0":
                result.append(Media(row.get("title", ""), content.get("record_link", ""),
                                    m["content"], rights="CC0"))
    return result


def commons(term):
    data = query("https://commons.wikimedia.org/w/api.php",
                 {"action": "query", "generator": "search", "gsrsearch": term,
                  "gsrnamespace": 6, "gsrlimit": 5, "prop": "imageinfo",
                  "iiprop": "url|extmetadata", "format": "json"})
    result = []
    for page in data.get("query", {}).get("pages", {}).values():
        info = page.get("imageinfo", [{}])[0]
        meta = info.get("extmetadata", {})
        get = lambda k: re.sub(r"<[^>]+>", "", meta.get(k, {}).get("value", ""))
        result.append(Media(page.get("title", ""), info.get("descriptionurl", ""),
                            info.get("url", ""), get("Artist"), get("DateTimeOriginal"),
                            get("LicenseShortName") or "unknown"))
    return result


def usgs(term):
    data = query("https://pubs.er.usgs.gov/pubs-services/publication/",
                 {"q": term, "page_size": 5})
    result = []
    for row in data.get("records", []):
        for link in row.get("links", []):
            url = link.get("url", "")
            if url.lower().endswith(".pdf"):
                result.append(Media(row.get("title", ""), "https://pubs.usgs.gov/publication/" +
                                    row.get("indexId", ""), url, date=str(row.get("publicationYear", ""))))
    return result


def ntsb_report(url, title, date=""):
    if urllib.parse.urlparse(url).hostname != "www.ntsb.gov":
        raise ValueError("Expected an NTSB report URL")
    return Media(title, url, url, "NTSB", date)


def cache_media(media, root):
    if not media.source or not media.download:
        raise ValueError("Missing source or download")
    content = fetch(media.download)
    if not content:
        raise ValueError("Empty download")
    digest = hashlib.sha256(content).hexdigest()
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / digest
    if not path.exists():
        path.write_bytes(content)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Cached content differs")
    media.local_path, media.sha256 = str(path), digest
    (root / (digest + ".json")).write_text(json.dumps(asdict(media), indent=2))
    return media


def eligible(media, required_terms):
    """Require explicit rights and caller-specified scene terms."""
    rights = media.rights.strip().lower()
    allowed = {"cc0", "public domain", "cc by 4.0", "cc by-sa 4.0"}
    return rights in allowed and all(t.lower() in media.title.lower() for t in required_terms)


def provenance(media):
    return asdict(media)


def verified_provenance(media, required_terms):
    """Return a manifest entry only for a relevant, cached, rights-cleared item."""
    if not eligible(media, required_terms) or not media.local_path or not media.sha256:
        raise ValueError("Media needs explicit rights, relevance and a cached file")
    path = Path(media.local_path)
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != media.sha256:
        raise ValueError("Cached media differs from its recorded digest")
    if not media.creator or not media.date or not media.source:
        raise ValueError("Creator, date and source are required")
    return provenance(media)

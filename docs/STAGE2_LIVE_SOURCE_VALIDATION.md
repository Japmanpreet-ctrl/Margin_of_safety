# Stage 2 Live Source Validation Report

**Date:** 2026-12-10  
**Environment:** Sandboxed macOS (`arm64`), `.venv/bin/python` (Python 3.12.16)

| Connector | Endpoint Tested | Result in Sandbox | Classification |
| :--- | :--- | :--- | :--- |
| `nasa_ntrs` | `https://ntrs.nasa.gov/api/citations/search?q=bridge&page%5Bsize%5D=1` | `HTTP Error 403: Forbidden` | `documentation_verified_only` |
| `usgs_pubs` | `https://pubs.er.usgs.gov/pubs-services/publication/?q=bridge&page_size=1` | `HTTP Error 403: Forbidden` | `documentation_verified_only` |
| `ntsb_carol` | `https://data.ntsb.gov/carol-main-public/api/Query/Main?query=bridge&pageSize=1` | `HTTP Error 403: Forbidden` | `documentation_verified_only` |

## Notes
- Outbound HTTP requests in this sandboxed environment are blocked (`HTTP 403: Forbidden`).
- Response parsing for all three adapters is verified offline via fixture tests in `tests/test_stage2_research.py`.
- Real production episodes must be researched from an environment with unrestricted outbound network access or via manual-ingestion PDFs.

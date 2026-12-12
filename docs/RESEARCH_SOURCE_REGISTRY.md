# Research Source Registry

| Key | Agency | Integration Status | Endpoint / Docs |
| :--- | :--- | :--- | :--- |
| `nasa_ntrs` | NASA | `automated` | `https://ntrs.nasa.gov/api/citations/search` |
| `usgs_pubs` | USGS | `automated` | `https://pubs.er.usgs.gov/pubs-services/publication/` |
| `ntsb_carol` | NTSB | `automated` | `https://data.ntsb.gov/carol-main-public/api/Query/Main` |
| `noaa` | NOAA | `manual_ingestion` | `https://www.noaa.gov/` |
| `nist` | NIST | `manual_ingestion` | `https://www.nist.gov/` |
| `csb` | US CSB | `manual_ingestion` | `https://www.csb.gov/investigations/` |
| `usace` | USACE | `manual_ingestion` | `https://www.usace.army.mil/` |
| `faa` | FAA | `manual_ingestion` | `https://www.faa.gov/` |
| `doe` | DOE | `manual_ingestion` | `https://www.energy.gov/` |

*Note: Automated adapters are tested against recorded/fixture payloads in offline unit tests. Live network calls require external internet access outside the sandbox.*

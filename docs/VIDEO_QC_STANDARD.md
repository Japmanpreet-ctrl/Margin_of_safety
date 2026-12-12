# Video QC Standard

Implemented in `src/margin_of_safety/quality/video_qc.py`:
1. **File Existence & Size:** Non-empty `.mp4`.
2. **Video Stream & Resolution:** `1080x1920` for `short` (`9:16`), `1920x1080` for `long` (`16:9`).
3. **Audio Stream:** Must be present (`aac`).
4. **Duration:** Must be `> 0.0s`.
5. **Approval Gate:** `approve_production()` raises `ProductionApprovalBlockedError` if the latest `video_qc_reports` row is missing or `FAIL`.

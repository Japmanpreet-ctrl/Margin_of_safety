# YouTube Publishing Workflow

1. Video must pass `VideoQC` (`PASS`).
2. `YouTubePublisher.register_for_review(job_id, video_path)` records SHA-256 checksum and sets `HUMAN_REVIEW_PENDING`.
3. Human runs `mos publish approve --publish-id <id>` -> sets `READY_FOR_PRIVATE_UPLOAD`.
4. `mos publish upload-private --publish-id <id>` runs in dry-run mode by default; `--live` requires `YOUTUBE_ENABLED=true`.
5. `privacyStatus` is forced to `"private"` by construction.

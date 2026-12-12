# Stage 5 Implementation — Safe YouTube Publishing & Daily Automation

- **Publishing Adapter:** `src/margin_of_safety/publishing/youtube.py` (`YouTubePublisher`) wrapping `porjo/youtubeuploader`.
- **Safety Defaults:** `YOUTUBE_ENABLED=false`, `YOUTUBE_UPLOAD_PRIVACY=private`, `YOUTUBE_AUTO_PUBLISH=false`, `YOUTUBE_AUTO_SCHEDULE=false`, `YOUTUBE_NOTIFY_SUBSCRIBERS=false`, `DAILY_AUTOMATION_ENABLED=false`.
- **Lifecycle:** `HUMAN_REVIEW_PENDING` -> `READY_FOR_PRIVATE_UPLOAD` -> `UPLOAD_IN_PROGRESS` -> `UPLOADED_PRIVATE`.
- **Database:** Migration v4 (`publishing_records`, `daily_runs`).

# Daily Automation (Local Mac LaunchAgent)

- **Plist:** `config/com.marginofsafety.daily.plist` (unloaded and `Disabled=true` by default).
- **Timezone:** `Asia/Kolkata` (`08:00` local time).
- **Boundary:** `DailyScheduler.run_once()` stops at `awaiting_human_approval` and never auto-approves or auto-uploads.
- **Limitation:** Local `launchd` requires the Mac to be awake.

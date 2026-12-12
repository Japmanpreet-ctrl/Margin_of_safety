# YouTube OAuth Setup Guide (Manual Steps)

1. Install `youtubeuploader`: `brew install youtubeuploader`.
2. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
3. Create an **OAuth Client ID** (Desktop / Web with redirect `http://localhost:8080/oauth2callback`).
4. Save `client_secrets.json` to `~/.config/margin-of-safety/client_secrets.json` (`chmod 600`).
5. Run interactive OAuth once to generate `request.token` at `~/.config/margin-of-safety/request.token`.
6. **Important:** Refresh tokens in Google Cloud Console *Testing* mode expire after **7 days** for YouTube upload scopes.

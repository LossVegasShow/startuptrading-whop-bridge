# Discord Server Guide banner

Header image for the server's Server Guide (Server Settings → Onboarding → Server Guide → Banner).
Discord asks for at least 1920x480 at 4:1.

| File | Use |
|---|---|
| `server-guide-banner-1920x480.gif` | Animated, 8 s seamless loop, 15 fps, ~8 MB. Upload this if Discord accepts a GIF here. |
| `server-guide-banner-1920x480.png` | Static. Upload this if the GIF is refused or shows only its first frame. |
| `server-guide-banner-3840x960.png` | Static at 2x, for anywhere that shows it larger. |
| `server-guide-banner-loop.mp4` | The same loop as H.264 video (Discord won't take video here; use it for posts and socials). |

Copy follows `marketing/brand_brief.md`: no profit, P&L or price claims, only what the
membership includes, and the risk line runs in the ticker. Market rows and the chart are
illustrative, not live data.

## Rebuild

`banner.html` draws every frame from `draw(t)`; `render.js` captures it with Playwright.

```bash
node render.js still 1 30 .        # still@1x.png
node render.js frames 1 30 /tmp/f  # 240 PNG frames for the loop
```

Then encode with ffmpeg (palettegen + paletteuse at 15 fps for the GIF, libx264 for the MP4).

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

APK_URL = "https://" + "github.com/" + "dilanmadushanka111h-png/stuff-backend/releases/download/v1.0.0/app-release.apk"

HTML_CONTENT = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>STUFF All-in-One | Official App Download</title>
<meta property="og:title" content="STUFF All-in-One — Official Android App" />
<meta property="og:description" content="Fast orders, live tracking & exclusive deals. Download the official dark-edition Android app now." />
<meta property="og:type" content="website" />
<meta name="theme-color" content="#010302" />
<style>
  body {{
    margin: 0; padding: 0; background: #010302; color: #fff;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    display: flex; align-items: center; justify-content: center; min-height: 100vh;
    background-image: radial-gradient(circle at 50% 20%, #0d381d 0%, #010302 70%);
  }}
  .card {{
    background: #060f0a; border: 1px solid rgba(57, 255, 20, 0.45);
    border-radius: 22px; padding: 36px 26px; max-width: 380px; width: 90%;
    text-align: center; box-shadow: 0 0 40px rgba(57, 255, 20, 0.15);
  }}
  .tag {{ color: #D4AF37; font-size: 11px; letter-spacing: 4px; font-weight: bold; }}
  h1 {{ color: #39FF14; font-size: 28px; margin: 12px 0 8px; letter-spacing: 2px; }}
  p {{ color: #b0b8b4; font-size: 14px; line-height: 1.6; margin-bottom: 26px; }}
  .btn {{
    display: block; background: #39FF14; color: #000; text-decoration: none;
    padding: 15px 20px; border-radius: 12px; font-weight: 900; font-size: 15px;
    letter-spacing: 1.5px; box-shadow: 0 4px 20px rgba(57, 255, 20, 0.35);
  }}
  .note {{ margin-top: 16px; font-size: 11px; color: #6c7a72; }}
</style>
</head>
<body>
  <div class="card">
    <div class="tag">OFFICIAL RELEASE</div>
    <h1>STUFF ALL-IN-ONE</h1>
    <p>Experience seamless ordering, instant digital receipts, and live delivery tracking in our dark-edition Android app.</p>
    <a class="btn" href="{APK_URL}">DOWNLOAD APK (v1.0.0)</a>
    <div class="note">Android 8.0+ • Verified & Secure Build</div>
  </div>
</body>
</html>"""

@router.get("/download", response_class=HTMLResponse)
async def download_app_page():
    return HTML_CONTENT

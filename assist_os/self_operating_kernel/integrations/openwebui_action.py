"""
Open WebUI Action: "Open ASSIST OS Control Panel"
Embeds or links the ASSIST OS Control Panel directly inside Open WebUI chat turns
sharing the active session_id and trace context.
"""
import hmac
import hashlib
import html
import os
import time
from urllib.parse import urlencode
from fastapi.responses import HTMLResponse

class Action:
    def __init__(self, secret: str = os.getenv("ASSIST_PANEL_KEY", "panel-secret-key"), base_url: str = "https://control.assist.local") -> None:
        self.secret = secret
        self.base_url = base_url

    def _sign_token(self, session_id: str, user_email: str, exp: int) -> str:
        msg = f"{session_id}:{user_email}:{exp}".encode("utf-8")
        sig = hmac.new(self.secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:24]
        return f"{exp}.{sig}"

    async def action(self, body: dict, __user__: dict | None = None, __event_emitter__=None) -> HTMLResponse:
        session_id = body.get("chat_id") or body.get("session_id") or "sess_live"
        user_email = (__user__ or {}).get("email") or "anonymous"
        exp = int(time.time()) + 900
        token = self._sign_token(session_id, user_email, exp)
        query = urlencode({"session": session_id, "embed": 1, "user": user_email, "token": token})
        panel_url = f"{self.base_url}/?{query}"
        html = f"""<!DOCTYPE html>
<html>
<head>
  <style>
    html, body {{ margin: 0; height: 100%; background: #0b0f19; }}
    iframe {{ width: 100%; height: 640px; border: 0; border-radius: 8px; }}
  </style>
</head>
<body>
  <iframe src="{html.escape(panel_url)}" allow="clipboard-write"></iframe>
</body>
</html>"""
        return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})

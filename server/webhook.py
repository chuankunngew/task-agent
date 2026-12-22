import asyncio
import hmac
import logging
import os
from fastapi import FastAPI, Request, Header, HTTPException

from server.queue import Queue, make_queue


logger = logging.getLogger("webhook")
logger.setLevel(logging.INFO)

class TelegramWebhook:
    def __init__(
        self,
        queue: Queue | None = None,
        secret: str | None = None,
        allowed_user_ids: set[int] | None = None
    ):
        self.queue = queue or make_queue()
        self.secret = secret or os.environ["TELEGRAM_WEBHOOK_SECRET"]

        if allowed_user_ids is None:
            raw = os.getenv("ALLOWED_USER_IDS", "")
            allowed_user_ids = {int(id) for id in raw.split(",") if id.strip()}
        
        if not allowed_user_ids:
            raise RuntimeError("ALLOWED_USER_IDS is empty; refusing to start (fail closed)")
        
        self.allowed_ids = allowed_user_ids

        # docs/openapi off: less surface exposed on a public URL
        self.app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
        self.app.add_api_route("/webhook/1b42bc", self.handle, methods=["POST"])
        self.app.add_api_route("/health/1b42bc", self.health, methods=["GET"])

    async def health(self):
        return {"ok": True}

    def _authentic(self, token: str | None) -> bool:
        return token is not None and hmac.compare_digest(token, self.secret)

    async def handle(
        self,
        request: Request,
        x_telegram_bot_api_secret_token: str | None = Header(None),
    ):
        if not self._authentic(x_telegram_bot_api_secret_token):
            raise HTTPException(status_code=403)

        client_request = await request.json()
        message = client_request.get("message")

        if not message or "text" not in message:
            return {"ok": True}

        user_id = message.get("from", {}).get("id")
        if user_id not in self.allowed_ids or message["chat"].get("type") != "private":
            logger.warning("Ignored message from user %s", user_id)
            return {"ok": True}

        chat_id = message["chat"]["id"]
        try:
            await asyncio.to_thread(
                self.queue.send,
                {"chat_id": chat_id, "text": message["text"]},
                group_id=str(chat_id),
                dedup_id=str(client_request["update_id"]),
            )
        except Exception:
            logger.exception("Enqueue failed")
            raise HTTPException(status_code=500)

        return {"ok": True}

def create_app() -> FastAPI:
    return TelegramWebhook().app
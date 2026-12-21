import httpx
import json
import logging
import os
import redis
import signal
from datetime import date

from lib.ai_model.agent import Agent
from lib.ai_model.model_call import build_agent
from server.queue import Queue, QueueMessage, make_queue

logger = logging.getLogger(__name__)

class HistoryStore:
    def __init__(
        self,
        url: str = "redis://localhost:6379/0",
        ttl: int = 48 * 60 * 60
    ):
        self.redis = redis.Redis.from_url(url, decode_responses=True)
        self.ttl = ttl

    @property
    def _key(self, chat_id: int) -> str:
        return f"history:{chat_id}:{date.today().isoformat()}"

    def load(self, chat_id: int) -> list[dict]:
        return [json.loads(message) for message in self.redis.lrange(self._key(chat_id), 0, -1)]

    def append(self, chat_id: int, messages: list[dict]) -> None:
        key = self._key(chat_id)
        self.redis.rpush(key, *[json.dumps(message) for message in messages])
        self.redis.expire(key, self.ttl)

class JobQueueWorker:
    def __init__(self, queue: Queue | None = None, history: HistoryStore | None = None):
        self.queue = queue or make_queue()
        self.history = history or HistoryStore(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self._running = False

        self.agent: Agent = build_agent()

    def send_telegram(self, chat_id: int, text: str) -> None:
        if not self.bot_token:
            logger.info(f"Could not find bot token, chat id: {chat_id}, message: {text}")
            return
        
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        for i in range(0, len(text), 4000):
            httpx.post(url, json={"chat_id": chat_id, "text": text[i:i+4000]}, timeout=15)

    def handle_job(self, job: dict) -> None:
        chat_id, text = job["chat_id"], job["text"]

        messages = self.history.load(chat_id)
        start = len(messages)
        messages.append({"role": "user", "content": text})

        reply = self.agent.run_turn(messages)

        self.history.append(chat_id, messages[start:])
        self.send_telegram(chat_id, reply)

    def _process(self, message: QueueMessage) -> None:
        try:
            self.handle_job(message.body)
        except Exception:
            logger.exception("Job failed")
            self.queue.fail(message)
            
            try:
                self.send_telegram(message.body["chat_id"], "Sorry, something went wrong.")
            except Exception:
                pass
        else:
            self.queue.ack(message)

    def stop(self, *_) -> None:
        logger.info("Shutting down after current job...")
        self._running = False

    def run(self) -> None:
        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)

        self.queue.recover()
        self._running = True

        logger.info("Job queue worker started, waiting for jobs...")

        while self._running:
            message = self.queue.receive(timeout=5)

            if message is not None:
                self._process(message)
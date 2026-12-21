import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

@dataclass
class QueueMessage:
    body: dict
    receipt: Any

class Queue(ABC):

    @abstractmethod
    def send(self, body: dict, group_id: str | None = None, dedup_id: str | None = None) -> None:
        ...

    @abstractmethod
    def receive(self, timeout:int = 5) -> QueueMessage | None:
        ...

    @abstractmethod
    def ack(self, message: QueueMessage) -> None:
        ...

    @abstractmethod
    def fail(self, message: QueueMessage) -> None:
        ...

    def recover(self) -> None:
        ...

class RedisQueue(Queue):
    def __init__(
        self,
        url: str = "redis://localhost:6379/0",
        queue: str = "queue:incoming",
        processing: str = "queue:processing",
        dead: str = "queue:dead"
    ):
        import redis
        self.redis = redis.Redis.from_url(url, decode_responses=True)
        self.queue, self.processing, self.dead = queue, processing, dead

    def send(self, body, group_id=None, dedup_id=None):
        self.redis.rpush(self.queue, json.dumps(body))

    def receive(self, timeout=5):
        raw = self.redis.blmove(self.queue, self.processing, timeout=timeout, src="LEFT", dest="RIGHT")

        return QueueMessage(body=json.loads(raw), receipt=raw) if raw else None

    def ack(self, message):
        self.redis.lrem(self.processing, 1, message.receipt)

    def fail(self, message):
        self.redis.rpush(self.dead, message.receipt)
        self.redis.lrem(self.processing, 1, message.receipt)

    def recover(self):
        while self.redis.lmove(self.processing, self.queue, src="RIGHT", dest="LEFT"):
            pass

class SQSQueue(Queue):
    def __init__(
        self, 
        queue_url: str,
        region: str = "ap-southeast-1",
        visibility_timeout: int = 120
    ):
        import boto3
        self.sqs = boto3.client("sqs", region_name=region)
        self.url = queue_url
        self.visibility_timeout = visibility_timeout
        self.is_fifo = queue_url.endswith(".fifo")

    def send(self, body, group_id=None, dedup_id=None):
        kwargs = {"QueueUrl": self.url, "MessageBody": json.dumps(body)}
        if self.is_fifo:
            kwargs["MessageGroupId"] = group_id or "default"

            if dedup_id:
                kwargs["MessageDeduplicationId"] = dedup_id

        self.sqs.send_message(**kwargs)

    def receive(self, timeout=5):
        response = self.sqs.receive_message(
            QueueUrl=self.url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=min(timeout, 20),
            VisibilityTimeout=self.visibility_timeout,
        )

        messages = response.get("Messages")
        if not messages:
            return None
        message = messages[0]

        return QueueMessage(body=json.loads(message["Body"]), receipt=message["ReceiptHandle"])

    def ack(self, message):
        self.sqs.delete_message(QueueUrl=self.url, ReceiptHandle=message.receipt)

    def fail(self, message):
        pass

def make_queue(backend: str | None = None, **kwargs) -> Queue:
    backend = (backend or os.getenv("QUEUE_BACKEND", "redis")).lower()

    if backend == "redis":
        return RedisQueue(
            url=os.getenv(
                "REDIS_URL", "redis://localhost:6379/0",
                **kwargs
            )
        )
    
    if backend == "sqs":
        return SQSQueue(
            queue_url=os.environ["SQS_QUEUE_URL"],
            region=os.getenv("AWS_REGION", "ap-southeast-1")
        )
    
    raise ValueError(f"Unknown queue backend: {backend}")
import asyncio
import json
import logging
import os

import aio_pika
from aio_pika.exceptions import AMQPException


QUEUE = "campus.post.match.v1"
PUBLISH_TIMEOUT = 1.0
logger = logging.getLogger("uvicorn.error")


async def publish(url: str, post_id: int, task_id: str) -> None:
    async with asyncio.timeout(PUBLISH_TIMEOUT):
        async with await aio_pika.connect(url) as connection:
            channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
            await channel.declare_queue(QUEUE, durable=True)
            await channel.default_exchange.publish(
                aio_pika.Message(
                    json.dumps({"post_id": post_id}).encode(),
                    message_id=task_id,
                    content_type="application/json",
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                ),
                routing_key=QUEUE,
                mandatory=True,
            )


def enqueue_match(post_id: int, request_id: str) -> str:
    url = os.getenv("RABBITMQ_URL")
    if not url:
        return "disabled"
    try:
        asyncio.run(publish(url, post_id, request_id))
    except (AMQPException, OSError, ValueError) as error:
        logger.warning(
            "request_id=%s post_id=%s rabbitmq=publish_failed error=%s",
            request_id, post_id, type(error).__name__,
        )
        return "unavailable"
    return "confirmed"

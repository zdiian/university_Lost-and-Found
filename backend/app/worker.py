import asyncio
import json
import logging
import os

import aio_pika
from mysql.connector import Error as MySQLError

from .db import connect
from .matching import QUEUE


logger = logging.getLogger("campus.worker")


def create_notifications(post_id: int) -> int:
    with connect() as db, db.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO notifications (recipient_id, lost_post_id, found_post_id)
            SELECT CASE WHEN source.type = 'lost' THEN source.publisher_id ELSE candidate.publisher_id END,
                   CASE WHEN source.type = 'lost' THEN source.id ELSE candidate.id END,
                   CASE WHEN source.type = 'found' THEN source.id ELSE candidate.id END
            FROM posts AS source
            JOIN posts AS candidate
              ON candidate.category = source.category
             AND candidate.campus = source.campus
             AND candidate.building = source.building
             AND candidate.publisher_id <> source.publisher_id
             AND ABS(DATEDIFF(candidate.occurred_on, source.occurred_on)) <= 3
            WHERE source.id = %s
              AND ((source.type = 'found' AND source.status = 'pending_claim'
                    AND candidate.type = 'lost' AND candidate.status = 'searching')
                OR (source.type = 'lost' AND source.status = 'searching'
                    AND candidate.type = 'found' AND candidate.status = 'pending_claim'))
            ORDER BY 1, 2, 3
            ON DUPLICATE KEY UPDATE notifications.id = notifications.id
            """,
            (post_id,),
        )
        created = cursor.rowcount
        db.commit()
        return created


async def handle_message(message: aio_pika.IncomingMessage) -> None:
    task_id = message.message_id or "-"
    try:
        data = json.loads(message.body)
        post_id = data.get("post_id") if isinstance(data, dict) else None
        if type(post_id) is not int or not 1 <= post_id <= 4_294_967_295:
            raise ValueError("Invalid post ID")
    except ValueError:
        logger.warning("task_id=%s outcome=invalid_message", task_id)
        await message.reject(requeue=False)
        return

    try:
        created = await asyncio.to_thread(create_notifications, post_id)
    except MySQLError as error:
        logger.warning("task_id=%s post_id=%s outcome=requeue mysql_errno=%s", task_id, post_id, error.errno)
        await asyncio.sleep(1)
        await message.reject(requeue=True)
        return
    await message.ack()
    logger.info("task_id=%s post_id=%s outcome=acked notifications_created=%s", task_id, post_id, created)


async def run() -> None:
    url = os.getenv("RABBITMQ_URL")
    if not url:
        raise SystemExit("Set RABBITMQ_URL in backend/.env")
    async with await aio_pika.connect_robust(url, timeout=5) as connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        queue = await channel.declare_queue(QUEUE, durable=True)
        await queue.consume(handle_message)
        logger.info("queue=%s outcome=ready", QUEUE)
        await asyncio.Future()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass

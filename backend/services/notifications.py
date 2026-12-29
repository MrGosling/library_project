import logging

logger = logging.getLogger(__name__)


def send_notification(user_id: int, message: str) -> None:
    """Заглушка отправки: почты в проекте нет, поэтому пишем в лог."""
    logger.info('Уведомление пользователю %s: %s', user_id, message)


def notify_book_read(user_id: int, book_id: int) -> None:
    """Уведомить о прочитанной книге. Сбой отправки не ломает операцию."""
    try:
        send_notification(user_id, f'Книга {book_id} прочитана')
    except Exception:
        logger.exception(
            'Не удалось отправить уведомление пользователю %s', user_id
        )

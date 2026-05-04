from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configuration for both the scheduler and the consumer.

    Values come from environment variables or a .env file.
    Neither service reads os.environ directly.
    """

    # Scheduler
    overdue_check_interval_minutes: int = 60
    daily_report_cron_hour: int = 8
    daily_report_cron_minute: int = 0

    # RabbitMQ
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    rabbitmq_exchange: str = "library.events"
    rabbitmq_queue: str = "library.worker"
    rabbitmq_prefetch_count: int = 10

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

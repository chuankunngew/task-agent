from lib.common.log_setup import configure_logging
from lib.postgres.connection import db
from server.message_handler import JobQueueWorker

def main() -> None:
    configure_logging()
    db.init_engine()

    JobQueueWorker().run()


if __name__ == "__main__":
    main()
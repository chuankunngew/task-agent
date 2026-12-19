from lib.common.log_setup import configure_logging
from lib.postgres.connection import db
from lib.ai_model.model_call import conversational_response

def main() -> None:
    configure_logging()
    db.init_engine()
    conversational_response()


if __name__ == "__main__":
    main()
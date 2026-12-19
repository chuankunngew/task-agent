import logging
from openai.types.responses import Response
from pathlib import Path

from util.constant import LOGGING_FILENAME

logger = logging.getLogger(__name__)

def configure_logging(level=logging.INFO):
    """Configure root logging once. Should only be called from the entry-point script."""
    project_root = Path(__file__).resolve().parents[2]
    log_file = project_root / LOGGING_FILENAME
    
    logging.basicConfig(
        filename=str(log_file),
        filemode='a',
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

def log_openai_token_usage_for_request(response: Response):
    """ 
    print out token usage for a request
    """
    logger.info(f"input tokens: {response.usage.input_tokens}")
    logger.info(f"cache write tokens: {response.usage.input_tokens_details.cache_write_tokens}")
    logger.info(f"output tokens: {response.usage.output_tokens}\n")

def log_openai_full_response(response: Response):
    """
    print out full response for a request
    """
    logger.info(f"response: {response}\n")

def log_message(message: str):
    """
    print out any messages
    """
    logger.info(f"message: {message}\n")
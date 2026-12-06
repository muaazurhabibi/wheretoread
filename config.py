import json

import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

CONFIG:dict[any, any] = {}

with open("settings.json", "r") as f:
    j = json.load(f)
CONFIG = j['settings']

logger.info(f"config: {CONFIG}")
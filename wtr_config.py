import json

import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

CONFIG:dict[any, any] = {}

def load_config():
    global CONFIG
    
    with open("settings.json", "r") as f:
        j = json.load(f)
    CONFIG = j['settings']

    logger.info(f"config: {CONFIG}")

def write_collection(coll_name:str):
    CONFIG["collections"].append(coll_name)

    js = {"settings": CONFIG}
    with open("settings.json", "w") as f:
        json.dump(js, f)

    logger.info(f"Wrote to config: {CONFIG}")
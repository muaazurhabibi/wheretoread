'''
loads the config file (settings.json) and presents it as a dictionary
'''

import json

# its logger
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# the config variable that every module calls
CONFIG:dict[any, any] = {}

# loads the config ( note call this BEFORE building the UI )
def load_config():
    global CONFIG
    
    with open("settings.json", "r") as f:
        j = json.load(f)
    CONFIG = j['settings']

    logger.info(f"config: {CONFIG}")

# simple helper to write a collection to the config file
def write_collection(coll_name:str):
    CONFIG["collections"].append(coll_name)

    js = {"settings": CONFIG}
    with open("settings.json", "w") as f:
        json.dump(js, f, indent=2)

    logger.info(f"Wrote to config: {CONFIG}")
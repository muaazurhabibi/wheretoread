import json

CONFIG:dict[any, any] = {}

def load_settings():
    j = json.load("settings.json")
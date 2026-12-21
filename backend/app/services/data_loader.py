import json
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parents[3]

# Dataset file paths
RESTAURANTS_FILE = BASE_DIR / "dataset" / "restaurants.json"
DISHES_FILE = BASE_DIR / "dataset" / "dishes.json"


def load_json(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


# Load restaurant and dish data
restaurants = load_json(RESTAURANTS_FILE)
dishes = load_json(DISHES_FILE)


def get_all_restaurants():
    return restaurants


def get_all_dishes():
    return dishes
import json
from pathlib import Path

PROJECT_DATASET_DIR = Path(__file__).resolve().parents[3] / "dataset"
PACKAGED_DATASET_DIR = Path(__file__).resolve().parents[1] / "data"


def _catalog_path(filename: str) -> Path:
    project_path = PROJECT_DATASET_DIR / filename
    if project_path.is_file():
        return project_path
    return PACKAGED_DATASET_DIR / filename


RESTAURANTS_FILE = _catalog_path("restaurants.json")
DISHES_FILE = _catalog_path("dishes.json")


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
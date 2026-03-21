import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

DATA_DIR = BASE_DIR / "FoodieQA"
IMAGES_DIR = DATA_DIR / "images"
TEXTQA_FILE = DATA_DIR / "textqa_tidy.json"
SIVQA_FILE = DATA_DIR / "sivqa_tidy.json"
MIVQA_FILE = DATA_DIR / "mivqa_tidy.json"

CACHE_DIR = BASE_DIR / "cache"
EMBEDDINGS_FILE = CACHE_DIR / "embeddings.npy"
METADATA_FILE = CACHE_DIR / "metadata.json"

MODEL_NAME = "openai/clip-vit-base-patch32"
EMBEDDING_DIM = 512

NEO4J_URI = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

USER_PROFILES = {
    "health_conscious": {
        "name": "健康饮食者",
        "preferences": {
            "low_oil": 0.8,
            "low_salt": 0.8,
            "high_protein": 0.7,
            "vegetable_preference": 0.9
        },
        "preferred_cuisines": ["粤菜", "苏菜", "浙菜"],
        "avoid_ingredients": []
    },
    "meat_lover": {
        "name": "肉食爱好者",
        "preferences": {
            "meat_preference": 0.9,
            "heavy_flavor": 0.7,
            "grilled_food": 0.8
        },
        "preferred_cuisines": ["川菜", "湘菜", "东北菜"],
        "avoid_ingredients": []
    },
    "spicy_food_fan": {
        "name": "辣味爱好者",
        "preferences": {
            "spicy_level": 0.9,
            "sichuan_cuisine": 0.8,
            "strong_flavor": 0.7
        },
        "preferred_cuisines": ["川菜", "湘菜", "贵州菜"],
        "avoid_ingredients": []
    },
    "light_eater": {
        "name": "清淡饮食者",
        "preferences": {
            "light_flavor": 0.9,
            "steamed_food": 0.8,
            "seafood_preference": 0.6
        },
        "preferred_cuisines": ["粤菜", "闽菜", "苏菜"],
        "avoid_ingredients": ["辣椒", "花椒"]
    }
}

QUESTION_TYPE_KEYWORDS = {
    "cuisine_type": ["菜系", "哪个菜系", "属于哪个", "什么菜系"],
    "main_ingredient": ["主要食材", "主料", "用什么", "基于什么食材", "含有"],
    "cooking_method": ["怎么做", "如何做", "做法", "烹饪方法", "制作"],
    "flavor": ["味道", "口感", "滋味", "什么味"],
    "region": ["哪个地方", "哪里", "地区", "产地"],
    "nutrition": ["营养", "热量", "成分", "功效"],
    "recommendation": ["推荐", "适合", "建议", "选择"]
}

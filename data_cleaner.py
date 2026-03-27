import json
from pathlib import Path
from typing import Dict, List
from collections import Counter
import config


CUISINE_NORMALIZATION = {
    "粤菜（广东等地）": "粤菜",
    "湘菜（湖南）": "湘菜",
    "川菜（四川，重庆）": "川菜",
    "苏菜（江苏）": "苏菜",
    "西北菜 （陕西，甘肃等地）": "西北菜",
    "上海菜": "苏菜",
    "上海本帮菜": "苏菜",
    "客家菜": "粤菜",
    "家常菜": "家常菜",
}

CUISINE_ALIASES = {
    "川菜": ["川菜", "四川菜", "川味", "麻辣", "巴蜀菜"],
    "粤菜": ["粤菜", "广东菜", "广式", "粤式", "客家菜"],
    "湘菜": ["湘菜", "湖南菜", "湘味"],
    "苏菜": ["苏菜", "江苏菜", "淮扬菜", "上海菜", "上海本帮菜"],
    "浙菜": ["浙菜", "浙江菜", "杭帮菜"],
    "闽菜": ["闽菜", "福建菜"],
    "鲁菜": ["鲁菜", "山东菜"],
    "徽菜": ["徽菜", "安徽菜"],
    "西北菜": ["西北菜", "陕西菜", "甘肃菜"],
    "东北菜": ["东北菜", "东北风味"],
    "新疆菜": ["新疆菜", "维吾尔菜"],
    "内蒙古菜": ["内蒙古菜", "蒙古菜"],
    "黔菜": ["黔菜", "贵州菜"],
    "赣菜": ["赣菜", "江西菜"],
}


class DataCleaner:
    def __init__(self, data_path: str = None):
        if data_path is None:
            data_path = str(config.BASE_DIR / "integrated_data" / "foods_integrated.json")
        self.data_path = Path(data_path)
        self.data: List[Dict] = []
        self.stats = {
            "original_count": 0,
            "cleaned_count": 0,
            "cuisine_normalized": 0,
            "ingredients_filled": 0,
        }
    
    def load_data(self) -> bool:
        if not self.data_path.exists():
            print(f"Data file not found: {self.data_path}")
            return False
        
        with open(self.data_path, 'r', encoding='utf-8') as f:
            self.data = json.load(f)
        
        self.stats["original_count"] = len(self.data)
        print(f"Loaded {len(self.data)} food items")
        return True
    
    def normalize_cuisine_names(self):
        normalized_count = 0
        
        for food in self.data:
            original_cuisine = food.get("cuisine_type", "")
            if original_cuisine in CUISINE_NORMALIZATION:
                food["cuisine_type"] = CUISINE_NORMALIZATION[original_cuisine]
                normalized_count += 1
        
        self.stats["cuisine_normalized"] = normalized_count
        print(f"Normalized {normalized_count} cuisine names")
    
    def fill_missing_ingredients(self):
        filled_count = 0
        
        ingredient_hints = {
            "红烧肉": ["五花肉", "酱油", "糖", "葱", "姜"],
            "宫保鸡丁": ["鸡肉", "花生", "干辣椒", "花椒", "葱"],
            "水煮鱼": ["鱼", "豆芽", "辣椒", "花椒", "豆瓣酱"],
            "麻婆豆腐": ["豆腐", "肉末", "豆瓣酱", "花椒", "葱"],
            "鱼香肉丝": ["猪肉", "木耳", "胡萝卜", "笋", "豆瓣酱"],
            "回锅肉": ["五花肉", "青椒", "蒜苗", "豆瓣酱"],
            "糖醋排骨": ["排骨", "糖", "醋", "番茄酱"],
            "剁椒鱼头": ["鱼头", "剁椒", "葱", "姜", "蒜"],
            "东坡肉": ["五花肉", "酱油", "糖", "黄酒"],
            "佛跳墙": ["鲍鱼", "海参", "鱼翅", "花胶", "干贝"],
            "清蒸鲈鱼": ["鲈鱼", "葱", "姜", "蒸鱼豉油"],
            "白切鸡": ["鸡", "姜", "葱", "酱油"],
            "口水鸡": ["鸡肉", "花生", "辣椒", "花椒", "芝麻"],
            "夫妻肺片": ["牛肉", "牛杂", "花椒", "辣椒", "花生"],
            "毛血旺": ["鸭血", "毛肚", "豆芽", "辣椒", "花椒"],
            "辣子鸡": ["鸡肉", "干辣椒", "花椒", "花生"],
            "酸菜鱼": ["鱼", "酸菜", "豆芽", "辣椒"],
            "蚂蚁上树": ["粉丝", "肉末", "豆瓣酱"],
            "干煸四季豆": ["四季豆", "肉末", "干辣椒"],
            "鱼香茄子": ["茄子", "肉末", "豆瓣酱"],
        }
        
        for food in self.data:
            food_name = food.get("food_name", "")
            ingredients = food.get("main_ingredients", [])
            
            if not ingredients or len(ingredients) == 0:
                if food_name in ingredient_hints:
                    food["main_ingredients"] = ingredient_hints[food_name]
                    filled_count += 1
        
        self.stats["ingredients_filled"] = filled_count
        print(f"Filled ingredients for {filled_count} food items")
    
    def standardize_data_format(self):
        for food in self.data:
            if "food_id" not in food:
                food["food_id"] = f"food_{self.data.index(food)}"
            
            if "main_ingredients" not in food or food["main_ingredients"] is None:
                food["main_ingredients"] = []
            
            if "cuisine_type" not in food or not food["cuisine_type"]:
                food["cuisine_type"] = "家常菜"
            
            if "steps" not in food:
                food["steps"] = []
            
            if "image_path" not in food:
                food["image_path"] = None
    
    def get_cuisine_distribution(self) -> Dict[str, int]:
        counter = Counter()
        for food in self.data:
            cuisine = food.get("cuisine_type", "未知")
            counter[cuisine] += 1
        return dict(counter.most_common())
    
    def get_ingredient_stats(self) -> Dict:
        total = len(self.data)
        with_ingredients = sum(1 for f in self.data if f.get("main_ingredients"))
        with_steps = sum(1 for f in self.data if f.get("steps"))
        
        return {
            "total_foods": total,
            "with_ingredients": with_ingredients,
            "with_steps": with_steps,
            "ingredient_coverage": with_ingredients / total if total > 0 else 0,
            "steps_coverage": with_steps / total if total > 0 else 0,
        }
    
    def save_data(self, output_path: str = None):
        if output_path is None:
            output_path = str(self.data_path)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        
        self.stats["cleaned_count"] = len(self.data)
        print(f"Saved {len(self.data)} food items to {output_path}")
    
    def save_stats(self, output_path: str = None):
        if output_path is None:
            output_path = str(config.BASE_DIR / "integrated_data" / "cleaning_stats.json")
        
        stats = {
            **self.stats,
            "cuisine_distribution": self.get_cuisine_distribution(),
            "ingredient_stats": self.get_ingredient_stats(),
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        
        print(f"Saved cleaning stats to {output_path}")
    
    def run(self):
        print("\n" + "=" * 60)
        print("数据清洗开始")
        print("=" * 60)
        
        if not self.load_data():
            return False
        
        print("\n【原始数据统计】")
        print(f"  总菜品数: {len(self.data)}")
        print(f"  菜系分布: {len(self.get_cuisine_distribution())} 种")
        
        print("\n【执行清洗操作】")
        self.normalize_cuisine_names()
        self.fill_missing_ingredients()
        self.standardize_data_format()
        
        print("\n【清洗后数据统计】")
        cuisine_dist = self.get_cuisine_distribution()
        print(f"  总菜品数: {len(self.data)}")
        print(f"  菜系种类: {len(cuisine_dist)}")
        print(f"  菜系分布:")
        for cuisine, count in list(cuisine_dist.items())[:15]:
            print(f"    {cuisine}: {count}")
        
        ingredient_stats = self.get_ingredient_stats()
        print(f"\n  食材覆盖率: {ingredient_stats['ingredient_coverage']*100:.1f}%")
        print(f"  做法覆盖率: {ingredient_stats['steps_coverage']*100:.1f}%")
        
        print("\n【保存清洗结果】")
        self.save_data()
        self.save_stats()
        
        print("\n" + "=" * 60)
        print("数据清洗完成")
        print("=" * 60)
        
        return True


def clean_data():
    cleaner = DataCleaner()
    cleaner.run()


if __name__ == "__main__":
    clean_data()

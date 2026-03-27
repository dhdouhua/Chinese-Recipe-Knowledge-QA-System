import json
from pathlib import Path
from typing import Dict, List, Optional, Union
from dataclasses import dataclass, asdict
import config


@dataclass
class Recipe:
    recipe_id: str
    name: str
    cuisine_type: str
    main_ingredients: List[str]
    auxiliary_ingredients: List[str]
    seasonings: List[str]
    steps: List[Dict]
    description: str
    image_url: str
    source_url: str
    tags: List[str]
    difficulty: str
    cooking_time: str
    servings: str


@dataclass
class FoodItem:
    food_id: str
    food_name: str
    cuisine_type: str
    main_ingredients: List[str]
    image_path: Optional[str] = None
    local_image_path: Optional[str] = None
    flavor: Optional[str] = None
    cooking_method: Optional[str] = None
    region: Optional[str] = None
    description: Optional[str] = None
    steps: Optional[List[Dict]] = None
    difficulty: Optional[str] = None
    cooking_time: Optional[str] = None
    tags: Optional[List[str]] = None
    source: Optional[str] = None
    nutrition: Optional[Dict] = None
    efficacy: Optional[List[str]] = None
    suitable_people: Optional[List[str]] = None
    taboos: Optional[List[str]] = None
    tips: Optional[List[str]] = None
    calories: Optional[str] = None
    protein: Optional[str] = None
    fat: Optional[str] = None
    carbs: Optional[str] = None
    seasonings: Optional[List[str]] = None
    auxiliary_ingredients: Optional[List[str]] = None


class DataIntegrator:
    def __init__(self):
        self.foods: Dict[str, FoodItem] = {}
        self.recipes: List[Union[Recipe, Dict]] = []
        
    def load_crawled_data(self, file_path: str = "crawled_data/meishijie_recipes.json"):
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            self.recipes = [Recipe(**r) for r in data]
        print(f"加载爬取数据: {len(self.recipes)} 条菜谱")
    
    def load_enhanced_data(self, file_path: str = "crawled_data/enhanced_recipes.json"):
        if not Path(file_path).exists():
            print(f"增强数据文件不存在: {file_path}")
            return
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for item in data:
            if isinstance(item, dict):
                self.recipes.append(item)
            else:
                print(f"跳过非字典类型数据: {type(item)}")
        
        print(f"加载增强版爬取数据: {len(self.recipes)} 条菜谱")
        
    def load_existing_foods(self):
        with open(config.TEXTQA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for item in data:
                food_name = item.get('food_name')
                if food_name and food_name not in self.foods:
                    self.foods[food_name] = FoodItem(
                        food_id=f"food_{len(self.foods)}",
                        food_name=food_name,
                        cuisine_type=item.get('cuisine_type', '未知'),
                        main_ingredients=[]
                    )
        
        with open(config.SIVQA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for item in data:
                food_meta = item.get('food_meta', {})
                if food_meta:
                    food_name = food_meta.get('food_name')
                    if food_name and food_name not in self.foods:
                        self.foods[food_name] = FoodItem(
                            food_id=f"food_{len(self.foods)}",
                            food_name=food_name,
                            cuisine_type=food_meta.get('food_type', '未知'),
                            main_ingredients=food_meta.get('main_ingredient', []),
                            image_path=food_meta.get('food_file')
                        )
        
        print(f"加载现有数据: {len(self.foods)} 个菜品")
    
    def merge_data(self):
        cuisine_mapping = {
            "川菜": ["麻辣", "水煮", "回锅", "鱼香", "宫保", "辣子", "毛血旺", "夫妻肺片", "口水鸡", "蚂蚁上树", "担担面", "酸菜鱼"],
            "粤菜": ["白切", "烧鹅", "叉烧", "煲仔", "清蒸", "豉油", "虾饺", "肠粉"],
            "湘菜": ["剁椒", "小炒肉", "口味虾", "腊肉", "永州血鸭"],
            "鲁菜": ["糖醋鲤鱼", "九转大肠", "葱烧", "德州扒鸡", "锅塌"],
            "苏菜": ["松鼠桂鱼", "盐水鸭", "狮子头", "大煮干丝", "无锡排骨"],
            "浙菜": ["东坡肉", "西湖醋鱼", "龙井虾仁", "叫花鸡", "宋嫂鱼羹"],
            "闽菜": ["佛跳墙", "沙茶", "海蛎煎", "荔枝肉", "土笋冻"],
            "徽菜": ["臭鳜鱼", "毛豆腐", "徽州一品锅", "黄山炖鸽"],
        }
        
        for recipe in self.recipes:
            if hasattr(recipe, 'to_dict'):
                recipe_data = recipe.to_dict()
            else:
                recipe_data = recipe if isinstance(recipe, dict) else vars(recipe)
            
            food_name = recipe_data.get('name', '')
            cuisine_type = recipe_data.get('cuisine_type', '家常菜')
            description = recipe_data.get('description', '')
            main_ingredients = recipe_data.get('main_ingredients', [])
            auxiliary_ingredients = recipe_data.get('auxiliary_ingredients', [])
            steps = recipe_data.get('steps', [])
            tags = recipe_data.get('tags', [])
            difficulty = recipe_data.get('difficulty', '')
            cooking_time = recipe_data.get('cooking_time', '')
            flavor = recipe_data.get('flavor', '')
            nutrition = recipe_data.get('nutrition', {})
            efficacy = recipe_data.get('efficacy', [])
            suitable_people = recipe_data.get('suitable_people', [])
            taboos = recipe_data.get('taboos', [])
            tips = recipe_data.get('tips', [])
            calories = recipe_data.get('calories', '')
            protein = recipe_data.get('protein', '')
            fat = recipe_data.get('fat', '')
            carbs = recipe_data.get('carbs', '')
            image_url = recipe_data.get('image_url', '')
            local_image_path = recipe_data.get('local_image_path', '')
            seasonings = recipe_data.get('seasonings', [])
            
            if cuisine_type == "家常菜":
                for cuisine, keywords in cuisine_mapping.items():
                    if any(kw in food_name or kw in description for kw in keywords):
                        cuisine_type = cuisine
                        break
            
            all_ingredients = main_ingredients + auxiliary_ingredients
            all_ingredients = [ing for ing in all_ingredients if ing and len(ing) > 1 and ing not in ['辅料：', '主料：']]
            
            if food_name in self.foods:
                existing = self.foods[food_name]
                if not existing.main_ingredients and all_ingredients:
                    existing.main_ingredients = all_ingredients
                if not existing.description and description:
                    existing.description = description
                if not existing.steps and steps:
                    existing.steps = steps
                if not existing.cooking_method and steps:
                    existing.cooking_method = self._extract_cooking_method(steps)
                if not existing.tags and tags:
                    existing.tags = tags
                if not existing.difficulty and difficulty:
                    existing.difficulty = difficulty
                if not existing.cooking_time and cooking_time:
                    existing.cooking_time = cooking_time
                if not existing.flavor and flavor:
                    existing.flavor = flavor
                if not existing.nutrition and nutrition:
                    existing.nutrition = nutrition
                if not existing.efficacy and efficacy:
                    existing.efficacy = efficacy
                if not existing.suitable_people and suitable_people:
                    existing.suitable_people = suitable_people
                if not existing.taboos and taboos:
                    existing.taboos = taboos
                if not existing.tips and tips:
                    existing.tips = tips
                if not existing.calories and calories:
                    existing.calories = calories
                if not existing.protein and protein:
                    existing.protein = protein
                if not existing.fat and fat:
                    existing.fat = fat
                if not existing.carbs and carbs:
                    existing.carbs = carbs
                if not existing.local_image_path and local_image_path:
                    existing.local_image_path = local_image_path
                if not existing.seasonings and seasonings:
                    existing.seasonings = seasonings
                if not existing.auxiliary_ingredients and auxiliary_ingredients:
                    existing.auxiliary_ingredients = auxiliary_ingredients
                existing.source = "enhanced_spider"
            else:
                self.foods[food_name] = FoodItem(
                    food_id=f"food_{len(self.foods)}",
                    food_name=food_name,
                    cuisine_type=cuisine_type,
                    main_ingredients=all_ingredients,
                    image_path=image_url if image_url else None,
                    local_image_path=local_image_path if local_image_path else None,
                    description=description,
                    steps=steps,
                    cooking_method=self._extract_cooking_method(steps),
                    difficulty=difficulty,
                    cooking_time=cooking_time,
                    tags=tags,
                    source="enhanced_spider",
                    flavor=flavor if flavor else None,
                    nutrition=nutrition if nutrition else None,
                    efficacy=efficacy if efficacy else None,
                    suitable_people=suitable_people if suitable_people else None,
                    taboos=taboos if taboos else None,
                    tips=tips if tips else None,
                    calories=calories if calories else None,
                    protein=protein if protein else None,
                    fat=fat if fat else None,
                    carbs=carbs if carbs else None,
                    seasonings=seasonings if seasonings else None,
                    auxiliary_ingredients=auxiliary_ingredients if auxiliary_ingredients else None
                )
        
        print(f"合并后总计: {len(self.foods)} 个菜品")
    
    def _extract_cooking_method(self, steps: List[Dict]) -> str:
        if not steps:
            return ""
        
        methods = []
        method_keywords = {
            "炒": ["炒", "翻炒", "爆炒"],
            "炖": ["炖", "焖", "煮", "煲"],
            "蒸": ["蒸"],
            "炸": ["炸", "煎", "烙"],
            "烤": ["烤", "烘"],
            "凉拌": ["凉拌", "拌"],
        }
        
        step_text = " ".join([s.get('content', '') for s in steps])
        for method, keywords in method_keywords.items():
            if any(kw in step_text for kw in keywords):
                methods.append(method)
        
        return "、".join(methods[:3]) if methods else ""
    
    def export_integrated_data(self, output_dir: str = "integrated_data"):
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        foods_list = []
        for food in self.foods.values():
            food_dict = asdict(food)
            foods_list.append(food_dict)
        
        with open(output_path / "foods_integrated.json", 'w', encoding='utf-8') as f:
            json.dump(foods_list, f, ensure_ascii=False, indent=2)
        
        cuisine_stats = {}
        for food in self.foods.values():
            cuisine = food.cuisine_type
            cuisine_stats[cuisine] = cuisine_stats.get(cuisine, 0) + 1
        
        stats = {
            "total_foods": len(self.foods),
            "foods_with_ingredients": len([f for f in self.foods.values() if f.main_ingredients]),
            "foods_with_steps": len([f for f in self.foods.values() if f.steps]),
            "foods_with_description": len([f for f in self.foods.values() if f.description]),
            "foods_with_images": len([f for f in self.foods.values() if f.local_image_path or f.image_path]),
            "foods_with_efficacy": len([f for f in self.foods.values() if f.efficacy]),
            "foods_with_nutrition": len([f for f in self.foods.values() if f.nutrition]),
            "foods_with_flavor": len([f for f in self.foods.values() if f.flavor]),
            "foods_with_tips": len([f for f in self.foods.values() if f.tips]),
            "cuisine_distribution": cuisine_stats
        }
        
        with open(output_path / "integration_stats.json", 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        
        print(f"\n数据已导出到: {output_path}")
        print(f"总菜品数: {stats['total_foods']}")
        print(f"有食材信息的: {stats['foods_with_ingredients']}")
        print(f"有做法步骤的: {stats['foods_with_steps']}")
        print(f"有描述的: {stats['foods_with_description']}")
        print(f"\n菜系分布:")
        for cuisine, count in sorted(cuisine_stats.items(), key=lambda x: -x[1])[:10]:
            print(f"  {cuisine}: {count}")
        
        return stats
    
    def generate_kg_data(self, output_dir: str = "integrated_data"):
        output_path = Path(output_dir)
        
        nodes = []
        edges = []
        node_ids = set()
        
        for food in self.foods.values():
            food_node_id = f"food_{food.food_id}"
            if food_node_id not in node_ids:
                food_properties = {
                    "cuisine_type": food.cuisine_type,
                    "description": food.description or "",
                    "cooking_method": food.cooking_method or "",
                    "difficulty": food.difficulty or "",
                    "cooking_time": food.cooking_time or ""
                }
                if food.flavor:
                    food_properties["flavor"] = food.flavor
                if food.calories:
                    food_properties["calories"] = food.calories
                if food.local_image_path:
                    food_properties["image_path"] = food.local_image_path
                    
                nodes.append({
                    "id": food_node_id,
                    "type": "Food",
                    "name": food.food_name,
                    "properties": food_properties
                })
                node_ids.add(food_node_id)
            
            cuisine_node_id = f"cuisine_{food.cuisine_type}"
            if cuisine_node_id not in node_ids:
                nodes.append({
                    "id": cuisine_node_id,
                    "type": "Cuisine",
                    "name": food.cuisine_type
                })
                node_ids.add(cuisine_node_id)
            
            edges.append({
                "source": food_node_id,
                "target": cuisine_node_id,
                "relation": "属于"
            })
            
            for ing in food.main_ingredients:
                ing = ing.strip()
                if ing and len(ing) > 1:
                    ing_node_id = f"ingredient_{ing}"
                    if ing_node_id not in node_ids:
                        nodes.append({
                            "id": ing_node_id,
                            "type": "Ingredient",
                            "name": ing
                        })
                        node_ids.add(ing_node_id)
                    
                    edges.append({
                        "source": food_node_id,
                        "target": ing_node_id,
                        "relation": "主要食材"
                    })
            
            if food.auxiliary_ingredients:
                for ing in food.auxiliary_ingredients:
                    ing = ing.strip()
                    if ing and len(ing) > 1:
                        ing_node_id = f"ingredient_{ing}"
                        if ing_node_id not in node_ids:
                            nodes.append({
                                "id": ing_node_id,
                                "type": "Ingredient",
                                "name": ing
                            })
                            node_ids.add(ing_node_id)
                        
                        edges.append({
                            "source": food_node_id,
                            "target": ing_node_id,
                            "relation": "辅助食材"
                        })
            
            if food.seasonings:
                for seasoning in food.seasonings:
                    seasoning = seasoning.strip()
                    if seasoning and len(seasoning) > 1:
                        seasoning_node_id = f"seasoning_{seasoning}"
                        if seasoning_node_id not in node_ids:
                            nodes.append({
                                "id": seasoning_node_id,
                                "type": "Seasoning",
                                "name": seasoning
                            })
                            node_ids.add(seasoning_node_id)
                        
                        edges.append({
                            "source": food_node_id,
                            "target": seasoning_node_id,
                            "relation": "调味料"
                        })
            
            if food.efficacy:
                for eff in food.efficacy:
                    eff = eff.strip()
                    if eff:
                        eff_node_id = f"efficacy_{eff}"
                        if eff_node_id not in node_ids:
                            nodes.append({
                                "id": eff_node_id,
                                "type": "Efficacy",
                                "name": eff
                            })
                            node_ids.add(eff_node_id)
                        
                        edges.append({
                            "source": food_node_id,
                            "target": eff_node_id,
                            "relation": "具有功效"
                        })
            
            if food.suitable_people:
                for people in food.suitable_people:
                    people = people.strip()
                    if people:
                        people_node_id = f"people_{people}"
                        if people_node_id not in node_ids:
                            nodes.append({
                                "id": people_node_id,
                                "type": "SuitablePeople",
                                "name": people
                            })
                            node_ids.add(people_node_id)
                        
                        edges.append({
                            "source": food_node_id,
                            "target": people_node_id,
                            "relation": "适宜人群"
                        })
            
            if food.flavor:
                flavor_node_id = f"flavor_{food.flavor}"
                if flavor_node_id not in node_ids:
                    nodes.append({
                        "id": flavor_node_id,
                        "type": "Flavor",
                        "name": food.flavor
                    })
                    node_ids.add(flavor_node_id)
                
                edges.append({
                    "source": food_node_id,
                    "target": flavor_node_id,
                    "relation": "口味"
                })
        
        kg_data = {
            "nodes": nodes,
            "edges": edges
        }
        
        with open(output_path / "knowledge_graph_data.json", 'w', encoding='utf-8') as f:
            json.dump(kg_data, f, ensure_ascii=False, indent=2)
        
        print(f"\n知识图谱数据已生成:")
        print(f"  节点数: {len(nodes)}")
        print(f"  边数: {len(edges)}")
        
        return kg_data


def run_integration(use_enhanced: bool = True):
    integrator = DataIntegrator()
    
    if use_enhanced:
        enhanced_file = "crawled_data/enhanced_recipes.json"
        if Path(enhanced_file).exists():
            integrator.load_enhanced_data(enhanced_file)
        else:
            print("未找到增强数据，尝试加载普通数据...")
            integrator.load_crawled_data()
    else:
        integrator.load_crawled_data()
    
    integrator.load_existing_foods()
    integrator.merge_data()
    
    stats = integrator.export_integrated_data()
    kg_data = integrator.generate_kg_data()
    
    return integrator


if __name__ == "__main__":
    run_integration()

from typing import List, Dict, Optional, Set
from dataclasses import dataclass, field
from collections import defaultdict
import config


@dataclass
class Node:
    id: str
    type: str
    properties: Dict = field(default_factory=dict)


@dataclass
class Relationship:
    source_id: str
    target_id: str
    rel_type: str
    properties: Dict = field(default_factory=dict)


class KnowledgeGraph:
    def __init__(self):
        self.nodes: Dict[str, Node] = {}
        self.relationships: List[Relationship] = []
        
        self.nodes_by_type: Dict[str, Set[str]] = defaultdict(set)
        self.outgoing: Dict[str, List[Relationship]] = defaultdict(list)
        self.incoming: Dict[str, List[Relationship]] = defaultdict(list)
        
        self.cuisine_index: Dict[str, Set[str]] = defaultdict(set)
        self.ingredient_index: Dict[str, Set[str]] = defaultdict(set)
    
    def add_node(self, node: Node):
        self.nodes[node.id] = node
        self.nodes_by_type[node.type].add(node.id)
    
    def add_relationship(self, rel: Relationship):
        self.relationships.append(rel)
        self.outgoing[rel.source_id].append(rel)
        self.incoming[rel.target_id].append(rel)
    
    def get_node(self, node_id: str) -> Optional[Node]:
        return self.nodes.get(node_id)
    
    def get_nodes_by_type(self, node_type: str) -> List[Node]:
        node_ids = self.nodes_by_type.get(node_type, set())
        return [self.nodes[nid] for nid in node_ids]
    
    def get_outgoing_relationships(self, node_id: str, rel_type: str = None) -> List[Relationship]:
        rels = self.outgoing.get(node_id, [])
        if rel_type:
            rels = [r for r in rels if r.rel_type == rel_type]
        return rels
    
    def get_incoming_relationships(self, node_id: str, rel_type: str = None) -> List[Relationship]:
        rels = self.incoming.get(node_id, [])
        if rel_type:
            rels = [r for r in rels if r.rel_type == rel_type]
        return rels
    
    def query_food_by_name(self, name: str) -> Optional[Node]:
        for node in self.get_nodes_by_type("Food"):
            if node.properties.get("name") == name:
                return node
        return None
    
    def query_foods_by_cuisine(self, cuisine: str) -> List[Node]:
        food_ids = self.cuisine_index.get(cuisine, set())
        return [self.nodes[fid] for fid in food_ids]
    
    def query_foods_by_ingredient(self, ingredient: str) -> List[Node]:
        food_ids = self.ingredient_index.get(ingredient, set())
        return [self.nodes[fid] for fid in food_ids]
    
    def get_food_ingredients(self, food_name: str) -> List[str]:
        food_node = self.query_food_by_name(food_name)
        if not food_node:
            return []
        
        ingredients = []
        for rel in self.get_outgoing_relationships(food_node.id, "CONTAINS_INGREDIENT"):
            target = self.nodes.get(rel.target_id)
            if target:
                ingredients.append(target.properties.get("name", ""))
        return ingredients
    
    def get_food_cuisine(self, food_name: str) -> Optional[str]:
        food_node = self.query_food_by_name(food_name)
        if not food_node:
            return None
        
        for rel in self.get_outgoing_relationships(food_node.id, "BELONGS_TO_CUISINE"):
            target = self.nodes.get(rel.target_id)
            if target:
                return target.properties.get("name", "")
        return None
    
    def get_cuisine_foods(self, cuisine: str) -> List[str]:
        foods = []
        cuisine_node = None
        
        for node in self.get_nodes_by_type("Cuisine"):
            if node.properties.get("name") == cuisine:
                cuisine_node = node
                break
        
        if not cuisine_node:
            return []
        
        for rel in self.get_incoming_relationships(cuisine_node.id, "BELONGS_TO_CUISINE"):
            source = self.nodes.get(rel.source_id)
            if source:
                foods.append(source.properties.get("name", ""))
        return foods
    
    def find_similar_foods_by_ingredients(self, food_name: str, top_k: int = 5) -> List[Dict]:
        ingredients = self.get_food_ingredients(food_name)
        if not ingredients:
            return []
        
        food_scores = defaultdict(int)
        for ing in ingredients:
            for food_node in self.query_foods_by_ingredient(ing):
                food_scores[food_node.properties.get("name", "")] += 1
        
        if food_name in food_scores:
            del food_scores[food_name]
        
        sorted_foods = sorted(food_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        return [{"food_name": f, "shared_ingredients": s} for f, s in sorted_foods]


def build_knowledge_graph(foods: Dict) -> KnowledgeGraph:
    kg = KnowledgeGraph()
    
    cuisine_counter = 0
    ingredient_counter = 0
    food_counter = 0
    
    cuisine_map = {}
    ingredient_map = {}
    
    for food_name, food in foods.items():
        food_id = f"food_{food_counter}"
        food_counter += 1
        
        food_node = Node(
            id=food_id,
            type="Food",
            properties={
                "name": food.food_name,
                "cuisine_type": food.cuisine_type,
                "food_id": food.food_id
            }
        )
        kg.add_node(food_node)
        
        cuisine_name = food.cuisine_type
        if cuisine_name not in cuisine_map:
            cuisine_id = f"cuisine_{cuisine_counter}"
            cuisine_counter += 1
            cuisine_map[cuisine_name] = cuisine_id
            
            cuisine_node = Node(
                id=cuisine_id,
                type="Cuisine",
                properties={"name": cuisine_name}
            )
            kg.add_node(cuisine_node)
        
        cuisine_id = cuisine_map[cuisine_name]
        kg.add_relationship(Relationship(
            source_id=food_id,
            target_id=cuisine_id,
            rel_type="BELONGS_TO_CUISINE"
        ))
        kg.cuisine_index[cuisine_name].add(food_id)
        
        for ingredient in food.main_ingredients:
            if ingredient not in ingredient_map:
                ing_id = f"ingredient_{ingredient_counter}"
                ingredient_counter += 1
                ingredient_map[ingredient] = ing_id
                
                ing_node = Node(
                    id=ing_id,
                    type="Ingredient",
                    properties={"name": ingredient}
                )
                kg.add_node(ing_node)
            
            ing_id = ingredient_map[ingredient]
            kg.add_relationship(Relationship(
                source_id=food_id,
                target_id=ing_id,
                rel_type="CONTAINS_INGREDIENT"
            ))
            kg.ingredient_index[ingredient].add(food_id)
    
    print(f"Built knowledge graph with {len(kg.nodes)} nodes and {len(kg.relationships)} relationships")
    return kg


def build_knowledge_graph_from_integrated(file_path: str = "integrated_data/foods_integrated.json") -> KnowledgeGraph:
    import json
    from pathlib import Path
    
    kg = KnowledgeGraph()
    
    cuisine_counter = 0
    ingredient_counter = 0
    food_counter = 0
    
    cuisine_map = {}
    ingredient_map = {}
    
    with open(file_path, 'r', encoding='utf-8') as f:
        foods_data = json.load(f)
    
    for food_data in foods_data:
        food_id = f"food_{food_counter}"
        food_counter += 1
        
        food_node = Node(
            id=food_id,
            type="Food",
            properties={
                "name": food_data.get("food_name", ""),
                "cuisine_type": food_data.get("cuisine_type", ""),
                "food_id": food_data.get("food_id", ""),
                "description": food_data.get("description", ""),
                "cooking_method": food_data.get("cooking_method", ""),
                "difficulty": food_data.get("difficulty", ""),
                "cooking_time": food_data.get("cooking_time", ""),
                "steps": food_data.get("steps", [])
            }
        )
        kg.add_node(food_node)
        
        cuisine_name = food_data.get("cuisine_type", "家常菜")
        if cuisine_name not in cuisine_map:
            cuisine_id = f"cuisine_{cuisine_counter}"
            cuisine_counter += 1
            cuisine_map[cuisine_name] = cuisine_id
            
            cuisine_node = Node(
                id=cuisine_id,
                type="Cuisine",
                properties={"name": cuisine_name}
            )
            kg.add_node(cuisine_node)
        
        cuisine_id = cuisine_map[cuisine_name]
        kg.add_relationship(Relationship(
            source_id=food_id,
            target_id=cuisine_id,
            rel_type="BELONGS_TO_CUISINE"
        ))
        kg.cuisine_index[cuisine_name].add(food_id)
        
        main_ingredients = food_data.get("main_ingredients", [])
        for ingredient in main_ingredients:
            ingredient = ingredient.strip()
            if not ingredient or len(ingredient) <= 1:
                continue
            if ingredient not in ingredient_map:
                ing_id = f"ingredient_{ingredient_counter}"
                ingredient_counter += 1
                ingredient_map[ingredient] = ing_id
                
                ing_node = Node(
                    id=ing_id,
                    type="Ingredient",
                    properties={"name": ingredient}
                )
                kg.add_node(ing_node)
            
            ing_id = ingredient_map[ingredient]
            kg.add_relationship(Relationship(
                source_id=food_id,
                target_id=ing_id,
                rel_type="CONTAINS_INGREDIENT"
            ))
            kg.ingredient_index[ingredient].add(food_id)
    
    print(f"Built knowledge graph with {len(kg.nodes)} nodes and {len(kg.relationships)} relationships")
    return kg


if __name__ == "__main__":
    integrated_file = Path("integrated_data/foods_integrated.json")
    
    if integrated_file.exists():
        print("Loading from integrated data...")
        kg = build_knowledge_graph_from_integrated(str(integrated_file))
    else:
        from data_processor import DataProcessor
        
        processor = DataProcessor()
        foods = processor.load_all_data()
        
        kg = build_knowledge_graph(foods)
    
    print("\nQuerying food '红烧肉':")
    food = kg.query_food_by_name("红烧肉")
    if food:
        print(f"  Found: {food.properties}")
        ingredients = kg.get_food_ingredients("红烧肉")
        print(f"  Ingredients: {ingredients}")
    
    print("\nQuerying foods by cuisine '川菜':")
    foods = kg.query_foods_by_cuisine("川菜")
    print(f"  Found {len(foods)} foods")
    
    print("\nQuerying foods by ingredient '鸡':")
    foods = kg.query_foods_by_ingredient("鸡")
    print(f"  Found {len(foods)} foods")

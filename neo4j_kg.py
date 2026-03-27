from typing import List, Dict, Optional
from neo4j import GraphDatabase
import json
import config


class Neo4jKnowledgeGraph:
    def __init__(self, uri: str = None, user: str = None, password: str = None):
        self.uri = uri or config.NEO4J_URI
        self.user = user or config.NEO4J_USER
        self.password = password or config.NEO4J_PASSWORD
        self.driver = None
        self._connect()
    
    def _connect(self):
        try:
            if self.password:
                self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
            else:
                self.driver = GraphDatabase.driver(self.uri)
            self.driver.verify_connectivity()
            print(f"Connected to Neo4j at {self.uri}")
        except Exception as e:
            print(f"Failed to connect to Neo4j: {e}")
            self.driver = None
    
    def close(self):
        if self.driver:
            self.driver.close()
    
    def clear_database(self):
        if not self.driver:
            return False
        
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        print("Database cleared")
        return True
    
    def create_constraints(self):
        if not self.driver:
            return False
        
        with self.driver.session() as session:
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (f:Food) REQUIRE f.id IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:Cuisine) REQUIRE c.name IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (i:Ingredient) REQUIRE i.name IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (r:Region) REQUIRE r.name IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (fl:Flavor) REQUIRE fl.name IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (cm:CookingMethod) REQUIRE cm.name IS UNIQUE")
        print("Constraints created")
        return True
    
    def add_food(self, food_id: str, name: str, cuisine_type: str, 
                 main_ingredients: List[str] = None, description: str = None,
                 cooking_method: str = None, difficulty: str = None,
                 cooking_time: str = None, steps: List[Dict] = None,
                 flavor: str = None, region: str = None, tags: List[str] = None):
        if not self.driver:
            return False
        
        with self.driver.session() as session:
            session.run("""
                MERGE (f:Food {id: $food_id})
                SET f.name = $name, 
                    f.cuisine_type = $cuisine_type,
                    f.description = $description,
                    f.cooking_method = $cooking_method,
                    f.difficulty = $difficulty,
                    f.cooking_time = $cooking_time,
                    f.flavor = $flavor,
                    f.region = $region,
                    f.steps = $steps,
                    f.tags = $tags
            """, food_id=food_id, name=name, cuisine_type=cuisine_type,
                 description=description, cooking_method=cooking_method,
                 difficulty=difficulty, cooking_time=cooking_time,
                 flavor=flavor, region=region, 
                 steps=[json.dumps(s, ensure_ascii=False) if isinstance(s, dict) else str(s) for s in (steps or [])],
                 tags=tags or [])
            
            session.run("""
                MERGE (c:Cuisine {name: $cuisine})
                MERGE (f:Food {id: $food_id})
                MERGE (f)-[:BELONGS_TO]->(c)
            """, cuisine=cuisine_type, food_id=food_id)
            
            if main_ingredients:
                for ingredient in main_ingredients:
                    if ingredient and len(ingredient.strip()) > 1:
                        session.run("""
                            MERGE (i:Ingredient {name: $ingredient})
                            MERGE (f:Food {id: $food_id})
                            MERGE (f)-[:CONTAINS]->(i)
                        """, ingredient=ingredient.strip(), food_id=food_id)
            
            if region:
                session.run("""
                    MERGE (r:Region {name: $region})
                    MERGE (f:Food {id: $food_id})
                    MERGE (f)-[:ORIGINATES_FROM]->(r)
                """, region=region, food_id=food_id)
            
            if flavor:
                session.run("""
                    MERGE (fl:Flavor {name: $flavor})
                    MERGE (f:Food {id: $food_id})
                    MERGE (f)-[:HAS_FLAVOR]->(fl)
                """, flavor=flavor, food_id=food_id)
            
            if cooking_method:
                session.run("""
                    MERGE (cm:CookingMethod {name: $cooking_method})
                    MERGE (f:Food {id: $food_id})
                    MERGE (f)-[:COOKED_BY]->(cm)
                """, cooking_method=cooking_method, food_id=food_id)
        
        return True
    
    def get_food_by_name(self, name: str) -> Optional[Dict]:
        if not self.driver:
            return None
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food {name: $name})
                RETURN f.id as id, f.name as name, f.cuisine_type as cuisine_type
            """, name=name)
            record = result.single()
            if record:
                return dict(record)
        return None
    
    def get_food_cuisine(self, food_name: str) -> Optional[str]:
        if not self.driver:
            return None
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food {name: $name})-[:BELONGS_TO]->(c:Cuisine)
                RETURN c.name as cuisine
            """, name=food_name)
            record = result.single()
            if record:
                return record["cuisine"]
        return None
    
    def get_food_ingredients(self, food_name: str) -> List[str]:
        if not self.driver:
            return []
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food {name: $name})-[:CONTAINS]->(i:Ingredient)
                RETURN i.name as ingredient
            """, name=food_name)
            return [record["ingredient"] for record in result]
    
    def get_food_full_info(self, food_name: str) -> Optional[Dict]:
        if not self.driver:
            return None
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food {name: $name})
                RETURN f.id as id, f.name as name, f.cuisine_type as cuisine_type,
                       f.description as description, f.cooking_method as cooking_method,
                       f.difficulty as difficulty, f.cooking_time as cooking_time,
                       f.flavor as flavor, f.region as region, f.steps as steps, f.tags as tags
            """, name=food_name)
            record = result.single()
            if record:
                food_info = dict(record)
                food_info["main_ingredients"] = self.get_food_ingredients(food_name)
                return food_info
        return None
    
    def get_food_steps(self, food_name: str) -> List[Dict]:
        if not self.driver:
            return []
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food {name: $name})
                RETURN f.steps as steps
            """, name=food_name)
            record = result.single()
            if record and record["steps"]:
                steps = record["steps"]
                if isinstance(steps, list):
                    parsed_steps = []
                    for step in steps:
                        if isinstance(step, dict):
                            parsed_steps.append(step)
                        elif isinstance(step, str):
                            try:
                                parsed = json.loads(step)
                                if isinstance(parsed, dict):
                                    parsed_steps.append(parsed)
                                else:
                                    parsed_steps.append({"content": step})
                            except (json.JSONDecodeError, TypeError):
                                parsed_steps.append({"content": step})
                    return parsed_steps
                elif isinstance(steps, str):
                    try:
                        return json.loads(steps)
                    except (json.JSONDecodeError, TypeError):
                        return [{"content": steps}]
        return []
    
    def get_foods_by_cuisine(self, cuisine: str, limit: int = 20) -> List[Dict]:
        if not self.driver:
            return []
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food)-[:BELONGS_TO]->(c:Cuisine {name: $cuisine})
                RETURN f.id as id, f.name as name, f.cuisine_type as cuisine_type
                LIMIT $limit
            """, cuisine=cuisine, limit=limit)
            return [dict(record) for record in result]
    
    def get_foods_by_ingredient(self, ingredient: str, limit: int = 20) -> List[Dict]:
        if not self.driver:
            return []
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food)-[:CONTAINS]->(i:Ingredient {name: $ingredient})
                RETURN f.id as id, f.name as name, f.cuisine_type as cuisine_type
                LIMIT $limit
            """, ingredient=ingredient, limit=limit)
            return [dict(record) for record in result]
    
    def get_similar_foods_by_ingredients(self, food_name: str, limit: int = 5) -> List[Dict]:
        if not self.driver:
            return []
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food {name: $name})-[:CONTAINS]->(i:Ingredient)<-[:CONTAINS]-(other:Food)
                WHERE other.name <> $name
                RETURN other.name as food_name, count(i) as shared_ingredients
                ORDER BY shared_ingredients DESC
                LIMIT $limit
            """, name=food_name, limit=limit)
            return [dict(record) for record in result]
    
    def get_all_cuisines(self) -> List[str]:
        if not self.driver:
            return []
        
        with self.driver.session() as session:
            result = session.run("MATCH (c:Cuisine) RETURN c.name as name ORDER BY c.name")
            return [record["name"] for record in result]
    
    def get_all_foods(self, limit: int = 100) -> List[Dict]:
        if not self.driver:
            return []
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:Food)
                RETURN f.id as id, f.name as name, f.cuisine_type as cuisine_type
                LIMIT $limit
            """, limit=limit)
            return [dict(record) for record in result]
    
    def get_stats(self) -> Dict:
        if not self.driver:
            return {"connected": False}
        
        with self.driver.session() as session:
            food_count = session.run("MATCH (f:Food) RETURN count(f) as count").single()["count"]
            cuisine_count = session.run("MATCH (c:Cuisine) RETURN count(c) as count").single()["count"]
            ingredient_count = session.run("MATCH (i:Ingredient) RETURN count(i) as count").single()["count"]
            
            return {
                "connected": True,
                "food_count": food_count,
                "cuisine_count": cuisine_count,
                "ingredient_count": ingredient_count
            }
    
    def get_graph_data(self, limit: int = 100, cuisine: str = None) -> Dict:
        if not self.driver:
            return {"nodes": [], "edges": []}
        
        with self.driver.session() as session:
            nodes = []
            edges = []
            node_ids = set()
            
            if cuisine:
                food_result = session.run("""
                    MATCH (f:Food)-[:BELONGS_TO]->(c:Cuisine {name: $cuisine})
                    RETURN f.id as id, f.name as name, f.cuisine_type as cuisine_type
                    LIMIT $limit
                """, cuisine=cuisine, limit=limit)
            else:
                food_result = session.run("""
                    MATCH (f:Food)
                    RETURN f.id as id, f.name as name, f.cuisine_type as cuisine_type
                    LIMIT $limit
                """, limit=limit)
            
            for record in food_result:
                node_id = f"food_{record['id']}"
                if node_id not in node_ids:
                    nodes.append({
                        "id": node_id,
                        "label": record["name"],
                        "type": "Food",
                        "cuisine": record["cuisine_type"]
                    })
                    node_ids.add(node_id)
            
            food_ids = [n["id"].replace("food_", "") for n in nodes if n["type"] == "Food"]
            
            if food_ids:
                cuisine_result = session.run("""
                    MATCH (f:Food)-[:BELONGS_TO]->(c:Cuisine)
                    WHERE f.id IN $food_ids
                    RETURN DISTINCT c.name as name
                """, food_ids=food_ids)
                
                for record in cuisine_result:
                    node_id = f"cuisine_{record['name']}"
                    if node_id not in node_ids:
                        nodes.append({
                            "id": node_id,
                            "label": record["name"],
                            "type": "Cuisine"
                        })
                        node_ids.add(node_id)
                
                ingredient_result = session.run("""
                    MATCH (f:Food)-[:CONTAINS]->(i:Ingredient)
                    WHERE f.id IN $food_ids
                    RETURN DISTINCT i.name as name
                """, food_ids=food_ids)
                
                for record in ingredient_result:
                    node_id = f"ingredient_{record['name']}"
                    if node_id not in node_ids:
                        nodes.append({
                            "id": node_id,
                            "label": record["name"],
                            "type": "Ingredient"
                        })
                        node_ids.add(node_id)
                
                belongs_result = session.run("""
                    MATCH (f:Food)-[:BELONGS_TO]->(c:Cuisine)
                    WHERE f.id IN $food_ids
                    RETURN f.id as food_id, c.name as cuisine_name
                """, food_ids=food_ids)
                
                for record in belongs_result:
                    edges.append({
                        "source": f"food_{record['food_id']}",
                        "target": f"cuisine_{record['cuisine_name']}",
                        "type": "BELONGS_TO"
                    })
                
                contains_result = session.run("""
                    MATCH (f:Food)-[:CONTAINS]->(i:Ingredient)
                    WHERE f.id IN $food_ids
                    RETURN f.id as food_id, i.name as ingredient_name
                """, food_ids=food_ids)
                
                for record in contains_result:
                    edges.append({
                        "source": f"food_{record['food_id']}",
                        "target": f"ingredient_{record['ingredient_name']}",
                        "type": "CONTAINS"
                    })
            
            return {"nodes": nodes, "edges": edges}
    
    def search_food_graph(self, food_name: str, depth: int = 1) -> Dict:
        if not self.driver:
            return {"nodes": [], "edges": []}
        
        with self.driver.session() as session:
            nodes = []
            edges = []
            node_ids = set()
            
            food_result = session.run("""
                MATCH (f:Food)
                WHERE f.name CONTAINS $name
                RETURN f.id as id, f.name as name, f.cuisine_type as cuisine_type
                LIMIT 10
            """, name=food_name)
            
            food_ids = []
            for record in food_result:
                node_id = f"food_{record['id']}"
                if node_id not in node_ids:
                    nodes.append({
                        "id": node_id,
                        "label": record["name"],
                        "type": "Food",
                        "cuisine": record["cuisine_type"]
                    })
                    node_ids.add(node_id)
                    food_ids.append(record["id"])
            
            if food_ids:
                cuisine_result = session.run("""
                    MATCH (f:Food)-[:BELONGS_TO]->(c:Cuisine)
                    WHERE f.id IN $food_ids
                    RETURN DISTINCT f.id as food_id, c.name as cuisine_name
                """, food_ids=food_ids)
                
                for record in cuisine_result:
                    cuisine_node_id = f"cuisine_{record['cuisine_name']}"
                    if cuisine_node_id not in node_ids:
                        nodes.append({
                            "id": cuisine_node_id,
                            "label": record["cuisine_name"],
                            "type": "Cuisine"
                        })
                        node_ids.add(cuisine_node_id)
                    
                    edges.append({
                        "source": f"food_{record['food_id']}",
                        "target": cuisine_node_id,
                        "type": "BELONGS_TO"
                    })
                
                ingredient_result = session.run("""
                    MATCH (f:Food)-[:CONTAINS]->(i:Ingredient)
                    WHERE f.id IN $food_ids
                    RETURN DISTINCT f.id as food_id, i.name as ingredient_name
                """, food_ids=food_ids)
                
                for record in ingredient_result:
                    ing_node_id = f"ingredient_{record['ingredient_name']}"
                    if ing_node_id not in node_ids:
                        nodes.append({
                            "id": ing_node_id,
                            "label": record["ingredient_name"],
                            "type": "Ingredient"
                        })
                        node_ids.add(ing_node_id)
                    
                    edges.append({
                        "source": f"food_{record['food_id']}",
                        "target": ing_node_id,
                        "type": "CONTAINS"
                    })
                
                if depth >= 2:
                    similar_result = session.run("""
                        MATCH (f:Food)-[:CONTAINS]->(i:Ingredient)<-[:CONTAINS]-(other:Food)
                        WHERE f.id IN $food_ids AND NOT other.id IN $food_ids
                        RETURN DISTINCT other.id as id, other.name as name, other.cuisine_type as cuisine_type
                        LIMIT 10
                    """, food_ids=food_ids)
                    
                    for record in similar_result:
                        node_id = f"food_{record['id']}"
                        if node_id not in node_ids:
                            nodes.append({
                                "id": node_id,
                                "label": record["name"],
                                "type": "Food",
                                "cuisine": record["cuisine_type"],
                                "similar": True
                            })
                            node_ids.add(node_id)
            
            return {"nodes": nodes, "edges": edges}
    
    def import_from_data_processor(self, foods: Dict):
        if not self.driver:
            print("No Neo4j connection")
            return False
        
        print("Importing data to Neo4j...")
        self.clear_database()
        self.create_constraints()
        
        count = 0
        for food_name, food in foods.items():
            self.add_food(
                food_id=food.food_id,
                name=food.food_name,
                cuisine_type=food.cuisine_type,
                main_ingredients=food.main_ingredients
            )
            count += 1
            if count % 100 == 0:
                print(f"  Imported {count} foods...")
        
        print(f"Import completed: {count} foods")
        return True
    
    def import_from_integrated_data(self, file_path: str = "integrated_data/foods_integrated.json"):
        if not self.driver:
            print("No Neo4j connection")
            return False
        
        import json
        from pathlib import Path
        
        if not Path(file_path).exists():
            print(f"File not found: {file_path}")
            return False
        
        print("Importing integrated data to Neo4j...")
        self.clear_database()
        self.create_constraints()
        
        with open(file_path, 'r', encoding='utf-8') as f:
            foods_data = json.load(f)
        
        count = 0
        for food in foods_data:
            self.add_food(
                food_id=food.get("food_id", f"food_{count}"),
                name=food.get("food_name", ""),
                cuisine_type=food.get("cuisine_type", "家常菜"),
                main_ingredients=food.get("main_ingredients", []),
                description=food.get("description"),
                cooking_method=food.get("cooking_method"),
                difficulty=food.get("difficulty"),
                cooking_time=food.get("cooking_time"),
                steps=food.get("steps"),
                flavor=food.get("flavor"),
                region=food.get("region"),
                tags=food.get("tags")
            )
            count += 1
            if count % 500 == 0:
                print(f"  Imported {count} foods...")
        
        stats = self.get_stats()
        print(f"Import completed: {count} foods")
        print(f"Stats: {stats}")
        return True


def test_connection():
    kg = Neo4jKnowledgeGraph()
    if kg.driver:
        stats = kg.get_stats()
        print(f"Connection successful!")
        print(f"Stats: {stats}")
        kg.close()
        return True
    else:
        print("Connection failed!")
        return False


if __name__ == "__main__":
    test_connection()

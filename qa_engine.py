import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import numpy as np
from pathlib import Path
import json

import config
from data_processor import DataProcessor, FoodItem
from knowledge_graph import KnowledgeGraph, build_knowledge_graph, build_knowledge_graph_from_integrated
from neo4j_kg import Neo4jKnowledgeGraph
from clip_extractor import CLIPExtractor
from vector_search import VectorSearch
from question_classifier_ml import HybridQuestionClassifier


@dataclass
class AnswerResult:
    answer: str
    confidence: float
    question_type: str
    related_foods: List[Dict]
    reasoning: str
    source: str


class QuestionClassifier:
    def __init__(self, use_ml: bool = True):
        self.type_keywords = config.QUESTION_TYPE_KEYWORDS
        self.ml_classifier = HybridQuestionClassifier(use_ml=use_ml) if use_ml else None
        self._use_ml = use_ml
    
    def classify(self, question: str) -> str:
        if self._use_ml and self.ml_classifier:
            return self.ml_classifier.classify(question)
        
        question = question.strip()
        
        for q_type, keywords in self.type_keywords.items():
            for kw in keywords:
                if kw in question:
                    return q_type
        
        return "open_qa"
    
    def extract_food_name(self, question: str) -> Optional[str]:
        if self.ml_classifier:
            return self.ml_classifier.extract_food_name(question)
        return self._extract_food_name_basic(question)
    
    def _extract_food_name_basic(self, question: str) -> Optional[str]:
        patterns = [
            r"(.+?)属于",
            r"(.+?)是",
            r"(.+?)需要",
            r"(.+?)怎么做",
            r"(.+?)的",
            r"(.+?)有什么",
        ]
        
        for pattern in patterns:
            match = re.search(pattern, question)
            if match:
                food_name = match.group(1).strip()
                if len(food_name) >= 2:
                    return food_name
        
        return None
    
    def extract_ingredient(self, question: str) -> Optional[str]:
        if self.ml_classifier:
            return self.ml_classifier.extract_ingredient(question)
        return self._extract_ingredient_basic(question)
    
    def _extract_ingredient_basic(self, question: str) -> Optional[str]:
        patterns = [
            r"含有(.+?)",
            r"包含(.+?)",
            r"用(.+?)做",
            r"(.+?)做的",
        ]
        
        for pattern in patterns:
            match = re.search(pattern, question)
            if match:
                return match.group(1).strip()
        
        return None


class QAEngine:
    def __init__(self, use_cache: bool = True, use_neo4j: bool = True, use_ml_classifier: bool = True):
        self.integrated_data: List[Dict] = []
        self.foods_dict: Dict[str, Dict] = {}
        
        integrated_file = Path("integrated_data/foods_integrated.json")
        
        self.neo4j_kg = None
        self.kg = None
        
        if use_neo4j:
            self._init_neo4j(integrated_file)
        
        if integrated_file.exists():
            self._load_integrated_data(integrated_file)
            if not self.neo4j_kg:
                self.kg = build_knowledge_graph_from_integrated(str(integrated_file))
        else:
            self.data_processor = DataProcessor()
            self.foods = self.data_processor.load_all_data()
            if not self.neo4j_kg:
                self.kg = build_knowledge_graph(self.foods)
        
        self.classifier = QuestionClassifier(use_ml=use_ml_classifier)
        
        self.clip = CLIPExtractor()
        self.vector_search = VectorSearch()
        
        self._initialized = False
        self._init_vector_search(use_cache)
    
    def _load_integrated_data(self, file_path: Path):
        with open(file_path, 'r', encoding='utf-8') as f:
            self.integrated_data = json.load(f)
        
        for food in self.integrated_data:
            name = food.get("food_name", "")
            if name:
                self.foods_dict[name] = food
        
        print(f"Loaded {len(self.integrated_data)} foods from integrated data")
    
    def get_food_by_name(self, name: str) -> Optional[Dict]:
        if self.neo4j_kg:
            return self.neo4j_kg.get_food_full_info(name)
        return self.foods_dict.get(name)
    
    def _init_neo4j(self, integrated_file: Path):
        try:
            self.neo4j_kg = Neo4jKnowledgeGraph()
            stats = self.neo4j_kg.get_stats()
            if stats.get("connected"):
                if stats.get("food_count", 0) < 1000:
                    print(f"Neo4j has only {stats.get('food_count', 0)} foods, reimporting...")
                    self.neo4j_kg.import_from_integrated_data(str(integrated_file))
                else:
                    print(f"Neo4j connected with {stats['food_count']} foods")
            else:
                print("Neo4j not connected")
                self.neo4j_kg = None
        except Exception as e:
            print(f"Neo4j initialization failed: {e}")
            self.neo4j_kg = None
    
    def _init_vector_search(self, use_cache: bool):
        if use_cache and self.vector_search.load_index():
            self._initialized = True
            return
        
        print("Building vector search index...")
        foods_with_images = self.data_processor.get_foods_with_images()
        
        if not foods_with_images:
            print("No foods with images found")
            return
        
        embeddings = []
        metadata = []
        
        for food in foods_with_images:
            image_path = config.DATA_DIR / food.image_path
            if image_path.exists():
                try:
                    emb = self.clip.extract_image_features(image_path)
                    embeddings.append(emb)
                    metadata.append({
                        'food_id': food.food_id,
                        'food_name': food.food_name,
                        'cuisine_type': food.cuisine_type,
                        'main_ingredients': food.main_ingredients,
                        'image_path': food.image_path
                    })
                except Exception as e:
                    print(f"Error processing {food.food_name}: {e}")
        
        if embeddings:
            embeddings = np.array(embeddings)
            self.vector_search.build_index(embeddings, metadata)
            self.vector_search.save_index()
            self._initialized = True
    
    def answer(self, question: str, user_profile: str = "health_conscious",
               image_path: str = None) -> AnswerResult:
        q_type = self.classifier.classify(question)
        
        if image_path:
            return self._answer_with_image(question, image_path, q_type, user_profile)
        
        if q_type == "cuisine_type":
            return self._answer_cuisine_type(question)
        elif q_type == "main_ingredient":
            return self._answer_ingredient(question)
        elif q_type == "cooking_method":
            return self._answer_cooking_method(question)
        elif q_type == "flavor":
            return self._answer_flavor(question)
        elif q_type == "region":
            return self._answer_region(question)
        elif q_type == "recommendation":
            return self._answer_recommendation(question, user_profile)
        else:
            return self._answer_open(question)
    
    def _answer_cuisine_type(self, question: str) -> AnswerResult:
        food_name = self.classifier.extract_food_name(question)
        
        if food_name:
            if self.neo4j_kg:
                cuisine = self.neo4j_kg.get_food_cuisine(food_name)
                if cuisine:
                    return AnswerResult(
                        answer=f"{food_name}属于{cuisine}菜系。",
                        confidence=0.9,
                        question_type="cuisine_type",
                        related_foods=[{"name": food_name, "cuisine": cuisine}],
                        reasoning=f"从Neo4j知识图谱中查询到{food_name}的菜系信息",
                        source="neo4j_knowledge_graph"
                    )
            
            food = self.kg.query_food_by_name(food_name)
            if food:
                cuisine = self.kg.get_food_cuisine(food_name)
                if cuisine:
                    return AnswerResult(
                        answer=f"{food_name}属于{cuisine}菜系。",
                        confidence=0.9,
                        question_type="cuisine_type",
                        related_foods=[{"name": food_name, "cuisine": cuisine}],
                        reasoning=f"从知识图谱中查询到{food_name}的菜系信息",
                        source="knowledge_graph"
                    )
        
        text_embedding = self.clip.extract_text_features(question)
        results = self.vector_search.search(text_embedding, top_k=3)
        
        if results:
            top_result = results[0]
            return AnswerResult(
                answer=f"根据相似度检索，这道菜可能是{top_result['food_name']}，属于{top_result['cuisine_type']}。",
                confidence=top_result['similarity'],
                question_type="cuisine_type",
                related_foods=results,
                reasoning="通过CLIP文本特征检索相似食物",
                source="vector_search"
            )
        
        return AnswerResult(
            answer="抱歉，我无法确定这道菜的菜系信息。",
            confidence=0.0,
            question_type="cuisine_type",
            related_foods=[],
            reasoning="未找到相关信息",
            source="none"
        )
    
    def _answer_ingredient(self, question: str) -> AnswerResult:
        food_name = self.classifier.extract_food_name(question)
        ingredient = self.classifier.extract_ingredient(question)
        
        if food_name:
            if self.neo4j_kg:
                ingredients = self.neo4j_kg.get_food_ingredients(food_name)
                if ingredients:
                    return AnswerResult(
                        answer=f"{food_name}的主要食材包括：{', '.join(ingredients)}。",
                        confidence=0.85,
                        question_type="main_ingredient",
                        related_foods=[{"name": food_name, "ingredients": ingredients}],
                        reasoning=f"从Neo4j知识图谱中查询到{food_name}的食材信息",
                        source="neo4j_knowledge_graph"
                    )
            
            ingredients = self.kg.get_food_ingredients(food_name)
            if ingredients:
                return AnswerResult(
                    answer=f"{food_name}的主要食材包括：{', '.join(ingredients)}。",
                    confidence=0.85,
                    question_type="main_ingredient",
                    related_foods=[{"name": food_name, "ingredients": ingredients}],
                    reasoning=f"从知识图谱中查询到{food_name}的食材信息",
                    source="knowledge_graph"
                )
        
        if ingredient:
            if self.neo4j_kg:
                foods = self.neo4j_kg.get_foods_by_ingredient(ingredient, limit=5)
                if foods:
                    food_names = [f["name"] for f in foods]
                    return AnswerResult(
                        answer=f"含有{ingredient}的菜品有：{', '.join(food_names)}等。",
                        confidence=0.8,
                        question_type="main_ingredient",
                        related_foods=[{"name": name, "ingredient": ingredient} for name in food_names],
                        reasoning=f"从Neo4j知识图谱中查询含有{ingredient}的菜品",
                        source="neo4j_knowledge_graph"
                    )
            
            foods = self.kg.query_foods_by_ingredient(ingredient)
            if foods:
                food_names = [f.properties.get("name", "") for f in foods[:5]]
                return AnswerResult(
                    answer=f"含有{ingredient}的菜品有：{', '.join(food_names)}等。",
                    confidence=0.8,
                    question_type="main_ingredient",
                    related_foods=[{"name": name, "ingredient": ingredient} for name in food_names],
                    reasoning=f"从知识图谱中查询含有{ingredient}的菜品",
                    source="knowledge_graph"
                )
        
        return AnswerResult(
            answer="抱歉，我无法确定相关食材信息。",
            confidence=0.0,
            question_type="main_ingredient",
            related_foods=[],
            reasoning="未找到相关信息",
            source="none"
        )
    
    def _answer_cooking_method(self, question: str) -> AnswerResult:
        food_name = self.classifier.extract_food_name(question)
        
        if food_name:
            food = self.get_food_by_name(food_name)
            if food:
                steps = food.get("steps", [])
                ingredients = food.get("main_ingredients", [])
                cuisine_type = food.get("cuisine_type", "家常菜")
                
                if steps:
                    import ast
                    steps_list = []
                    if isinstance(steps, str):
                        try:
                            steps_list = ast.literal_eval(steps)
                            if not isinstance(steps_list, list):
                                steps_list = []
                        except:
                            steps_list = []
                    elif isinstance(steps, list):
                        steps_list = steps
                    
                    if steps_list:
                        steps_text_parts = []
                        for i, s in enumerate(steps_list[:10]):
                            if isinstance(s, dict):
                                step_num = s.get('step', i+1)
                                content = s.get('content', '')
                            elif isinstance(s, str):
                                step_num = i + 1
                                content = s
                            else:
                                continue
                            steps_text_parts.append(f"{step_num}. {content}")
                        
                        steps_text = "\n".join(steps_text_parts)
                        answer = f"【{food_name}】\n\n菜系：{cuisine_type}\n\n主要食材：{', '.join(ingredients) if ingredients else '未知'}\n\n做法步骤：\n{steps_text}"
                        if len(steps_list) > 10:
                            answer += f"\n... (共{len(steps_list)}步)"
                        return AnswerResult(
                            answer=answer,
                            confidence=0.9,
                            question_type="cooking_method",
                            related_foods=[{"name": food_name, "cuisine": cuisine_type, "steps_count": len(steps_list)}],
                            reasoning="从Neo4j知识图谱中获取详细做法步骤" if self.neo4j_kg else "从整合数据中获取详细做法步骤",
                            source="neo4j_knowledge_graph" if self.neo4j_kg else "integrated_data"
                        )
                
                return AnswerResult(
                    answer=f"{food_name}是一道{cuisine_type}菜品，主要食材包括{', '.join(ingredients) if ingredients else '未知'}。暂无详细做法步骤。",
                    confidence=0.7,
                    question_type="cooking_method",
                    related_foods=[{"name": food_name, "cuisine": cuisine_type}],
                    reasoning="从Neo4j知识图谱中获取菜品基本信息" if self.neo4j_kg else "从整合数据中获取菜品基本信息",
                    source="neo4j_knowledge_graph" if self.neo4j_kg else "integrated_data"
                )
        
        text_embedding = self.clip.extract_text_features(question)
        results = self.vector_search.search(text_embedding, top_k=3)
        
        if results:
            top_result = results[0]
            return AnswerResult(
                answer=f"您可能在问{top_result['food_name']}，这是一道{top_result['cuisine_type']}菜品。",
                confidence=top_result['similarity'] * 0.7,
                question_type="cooking_method",
                related_foods=results,
                reasoning="通过语义检索找到相关菜品",
                source="vector_search"
            )
        
        return AnswerResult(
            answer="抱歉，我无法找到相关菜品的做法信息。",
            confidence=0.0,
            question_type="cooking_method",
            related_foods=[],
            reasoning="未找到相关信息",
            source="none"
        )
    
    def _answer_flavor(self, question: str) -> AnswerResult:
        food_name = self.classifier.extract_food_name(question)
        
        if food_name:
            food = self.get_food_by_name(food_name)
            if food:
                cuisine_type = food.get("cuisine_type", "家常菜")
                cooking_method = food.get("cooking_method", "")
                
                flavor_desc = {
                    "川菜": "麻辣鲜香，口味浓郁",
                    "粤菜": "清淡鲜美，注重原味",
                    "湘菜": "香辣开胃，口味偏重",
                    "鲁菜": "咸鲜为主，注重汤菜",
                    "苏菜": "清淡甜润，注重刀工",
                    "浙菜": "鲜嫩软滑，口味清淡",
                    "闽菜": "鲜香清淡，善用海鲜",
                    "徽菜": "重油重色，味道醇厚",
                    "家常菜": "家常口味，老少皆宜"
                }
                
                flavor = flavor_desc.get(cuisine_type, "具有独特的风味特点")
                method_str = f"，烹饪方式以{cooking_method}为主" if cooking_method else ""
                
                return AnswerResult(
                    answer=f"{food_name}是一道{cuisine_type}菜品，{flavor}{method_str}。",
                    confidence=0.7,
                    question_type="flavor",
                    related_foods=[{"name": food_name, "cuisine": cuisine_type}],
                    reasoning="从Neo4j知识图谱中查询菜品风味信息" if self.neo4j_kg else "根据菜系和烹饪方式推断风味特点",
                    source="neo4j_knowledge_graph" if self.neo4j_kg else "integrated_data"
                )
        
        return AnswerResult(
            answer="抱歉，我无法确定这道菜的风味特点。",
            confidence=0.0,
            question_type="flavor",
            related_foods=[],
            reasoning="未找到相关信息",
            source="none"
        )
    
    def _answer_region(self, question: str) -> AnswerResult:
        food_name = self.classifier.extract_food_name(question)
        
        if food_name:
            food = self.get_food_by_name(food_name)
            if food:
                cuisine_type = food.get("cuisine_type", "家常菜")
                
                region_map = {
                    "川菜": "四川、重庆地区",
                    "粤菜": "广东地区",
                    "湘菜": "湖南地区",
                    "鲁菜": "山东地区",
                    "苏菜": "江苏地区",
                    "浙菜": "浙江地区",
                    "闽菜": "福建地区",
                    "徽菜": "安徽地区",
                    "家常菜": "全国各地"
                }
                
                region = region_map.get(cuisine_type, "中国")
                
                return AnswerResult(
                    answer=f"{food_name}是{region}的特色菜品，属于{cuisine_type}。",
                    confidence=0.85,
                    question_type="region",
                    related_foods=[{"name": food_name, "cuisine": cuisine_type, "region": region}],
                    reasoning="从Neo4j知识图谱中查询菜品所属菜系和地区" if self.neo4j_kg else "从整合数据中查询菜品所属菜系和地区",
                    source="neo4j_knowledge_graph" if self.neo4j_kg else "integrated_data"
                )
        
        return AnswerResult(
            answer="抱歉，我无法确定这道菜的地区信息。",
            confidence=0.0,
            question_type="region",
            related_foods=[],
            reasoning="未找到相关信息",
            source="none"
        )
    
    def _answer_recommendation(self, question: str, user_profile: str) -> AnswerResult:
        profile = config.USER_PROFILES.get(user_profile, config.USER_PROFILES["health_conscious"])
        preferred_cuisines = profile.get("preferred_cuisines", [])
        
        recommended_foods = []
        
        if self.neo4j_kg:
            for cuisine in preferred_cuisines:
                foods = self.neo4j_kg.get_foods_by_cuisine(cuisine, limit=3)
                for food in foods:
                    recommended_foods.append({
                        "name": food.get("name", ""),
                        "cuisine": cuisine
                    })
        elif self.kg:
            for cuisine in preferred_cuisines:
                foods = self.kg.query_foods_by_cuisine(cuisine)
                for food in foods[:3]:
                    recommended_foods.append({
                        "name": food.properties.get("name", ""),
                        "cuisine": cuisine
                    })
        
        if recommended_foods:
            food_names = [f["name"] for f in recommended_foods[:5]]
            return AnswerResult(
                answer=f"根据您的偏好（{profile['name']}），我推荐以下菜品：{', '.join(food_names)}。",
                confidence=0.75,
                question_type="recommendation",
                related_foods=recommended_foods[:5],
                reasoning=f"根据用户画像'{profile['name']}'推荐适合的菜品",
                source="recommendation"
            )
        
        return AnswerResult(
            answer="抱歉，我暂时无法为您推荐合适的菜品。",
            confidence=0.0,
            question_type="recommendation",
            related_foods=[],
            reasoning="未找到匹配的推荐",
            source="none"
        )
    
    def _answer_open(self, question: str) -> AnswerResult:
        text_embedding = self.clip.extract_text_features(question)
        results = self.vector_search.search(text_embedding, top_k=5)
        
        if results:
            top_result = results[0]
            related_names = [r['food_name'] for r in results]
            
            return AnswerResult(
                answer=f"您的问题可能与{top_result['food_name']}相关，这是一道{top_result['cuisine_type']}菜品。其他相关菜品包括：{', '.join(related_names[1:])}。",
                confidence=top_result['similarity'],
                question_type="open_qa",
                related_foods=results,
                reasoning="通过CLIP语义检索找到相关菜品",
                source="vector_search"
            )
        
        return AnswerResult(
            answer="抱歉，我无法理解您的问题。请尝试询问关于菜品菜系、食材或做法的问题。",
            confidence=0.0,
            question_type="open_qa",
            related_foods=[],
            reasoning="无法匹配问题类型",
            source="none"
        )
    
    def _answer_with_image(self, question: str, image_path: str, 
                           q_type: str, user_profile: str) -> AnswerResult:
        try:
            image_embedding = self.clip.extract_image_features(image_path)
        except Exception as e:
            return AnswerResult(
                answer=f"无法处理图片：{str(e)}",
                confidence=0.0,
                question_type=q_type,
                related_foods=[],
                reasoning="图片处理失败",
                source="none"
            )
        
        results = self.vector_search.search(image_embedding, top_k=5)
        
        if not results:
            return AnswerResult(
                answer="抱歉，我无法识别图片中的食物。",
                confidence=0.0,
                question_type=q_type,
                related_foods=[],
                reasoning="图片检索无结果",
                source="none"
            )
        
        top_result = results[0]
        
        if q_type == "cuisine_type":
            return AnswerResult(
                answer=f"图片中的食物可能是{top_result['food_name']}，属于{top_result['cuisine_type']}。",
                confidence=top_result['similarity'],
                question_type=q_type,
                related_foods=results,
                reasoning="通过CLIP图像特征检索识别食物",
                source="image_search"
            )
        else:
            ingredients = top_result.get('main_ingredients', [])
            ingredient_str = ', '.join(ingredients) if ingredients else '未知'
            
            return AnswerResult(
                answer=f"图片中的食物可能是{top_result['food_name']}，属于{top_result['cuisine_type']}，主要食材包括：{ingredient_str}。",
                confidence=top_result['similarity'],
                question_type=q_type,
                related_foods=results,
                reasoning="通过CLIP图像特征检索识别食物并获取相关信息",
                source="image_search"
            )


if __name__ == "__main__":
    qa = QAEngine()
    
    test_questions = [
        "红烧肉属于哪个菜系?",
        "宫保鸡丁需要哪些食材?",
        "推荐一些适合健康饮食的菜品",
        "水煮鱼怎么做?",
    ]
    
    for q in test_questions:
        print(f"\n问题: {q}")
        result = qa.answer(q)
        print(f"回答: {result.answer}")
        print(f"置信度: {result.confidence:.2f}")
        print(f"来源: {result.source}")

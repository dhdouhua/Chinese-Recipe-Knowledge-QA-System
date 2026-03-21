import json
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
import config


@dataclass
class FoodItem:
    food_id: str
    food_name: str
    cuisine_type: str
    main_ingredients: List[str]
    image_path: Optional[str] = None
    flavor: Optional[str] = None
    cooking_method: Optional[str] = None
    region: Optional[str] = None
    text_embedding: Optional[List[float]] = None
    image_embedding: Optional[List[float]] = None


@dataclass
class QuestionItem:
    question_id: str
    question: str
    question_type: str
    choices: List[str]
    answer: str
    food_name: Optional[str] = None
    cuisine_type: Optional[str] = None
    image_paths: Optional[List[str]] = None


class DataProcessor:
    def __init__(self):
        self.foods: Dict[str, FoodItem] = {}
        self.text_questions: List[QuestionItem] = []
        self.sivqa_questions: List[QuestionItem] = []
        self.mivqa_questions: List[QuestionItem] = []
        
    def load_all_data(self) -> Dict[str, FoodItem]:
        self._load_textqa()
        self._load_sivqa()
        self._load_mivqa()
        return self.foods
    
    def _load_textqa(self):
        with open(config.TEXTQA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for item in data:
            question = QuestionItem(
                question_id=item.get('question_id', ''),
                question=item['question'],
                question_type=item.get('question_type', 'unknown'),
                choices=item.get('choices', []),
                answer=str(item.get('answer', '')),
                food_name=item.get('food_name'),
                cuisine_type=item.get('cuisine_type')
            )
            self.text_questions.append(question)
            
            if question.food_name and question.food_name not in self.foods:
                food = FoodItem(
                    food_id=f"food_{len(self.foods)}",
                    food_name=question.food_name,
                    cuisine_type=question.cuisine_type or "未知",
                    main_ingredients=[]
                )
                self.foods[question.food_name] = food
    
    def _load_sivqa(self):
        with open(config.SIVQA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for item in data:
            question = QuestionItem(
                question_id=item.get('question_id', ''),
                question=item['question'],
                question_type=item.get('question_type', 'unknown'),
                choices=item.get('choices', []),
                answer=str(item.get('answer', '')),
                food_name=item.get('food_name'),
                image_paths=[item['food_meta']['food_file']] if item.get('food_meta') else None
            )
            self.sivqa_questions.append(question)
            
            food_meta = item.get('food_meta', {})
            if food_meta:
                food_name = food_meta.get('food_name')
                if food_name and food_name not in self.foods:
                    food = FoodItem(
                        food_id=f"food_{len(self.foods)}",
                        food_name=food_name,
                        cuisine_type=food_meta.get('food_type', '未知'),
                        main_ingredients=food_meta.get('main_ingredient', []),
                        image_path=food_meta.get('food_file')
                    )
                    self.foods[food_name] = food
                elif food_name in self.foods:
                    self.foods[food_name].image_path = food_meta.get('food_file')
                    if not self.foods[food_name].main_ingredients:
                        self.foods[food_name].main_ingredients = food_meta.get('main_ingredient', [])
    
    def _load_mivqa(self):
        with open(config.MIVQA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for item in data:
            question = QuestionItem(
                question_id=item.get('question_id', ''),
                question=item['question'],
                question_type=item.get('question_type', 'unknown'),
                choices=item.get('choices', []),
                answer=str(item.get('answer', '')),
                image_paths=item.get('images', [])
            )
            self.mivqa_questions.append(question)
    
    def get_food_by_name(self, name: str) -> Optional[FoodItem]:
        return self.foods.get(name)
    
    def get_foods_by_cuisine(self, cuisine: str) -> List[FoodItem]:
        return [f for f in self.foods.values() if cuisine in f.cuisine_type]
    
    def get_foods_by_ingredient(self, ingredient: str) -> List[FoodItem]:
        return [f for f in self.foods.values() 
                if any(ingredient in ing for ing in f.main_ingredients)]
    
    def get_all_questions(self) -> List[QuestionItem]:
        return self.text_questions + self.sivqa_questions + self.mivqa_questions
    
    def get_questions_by_type(self, q_type: str) -> List[QuestionItem]:
        all_questions = self.get_all_questions()
        return [q for q in all_questions if q.question_type == q_type]
    
    def get_foods_with_images(self) -> List[FoodItem]:
        return [f for f in self.foods.values() if f.image_path]
    
    def export_food_metadata(self) -> List[Dict]:
        return [asdict(f) for f in self.foods.values()]


if __name__ == "__main__":
    processor = DataProcessor()
    foods = processor.load_all_data()
    print(f"Loaded {len(foods)} unique foods")
    print(f"Text questions: {len(processor.text_questions)}")
    print(f"Single-image VQA questions: {len(processor.sivqa_questions)}")
    print(f"Multi-image VQA questions: {len(processor.mivqa_questions)}")
    
    foods_with_images = processor.get_foods_with_images()
    print(f"Foods with images: {len(foods_with_images)}")

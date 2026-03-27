import pickle
import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from collections import Counter

import jieba
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.pipeline import Pipeline

import config


class MLQuestionClassifier:
    def __init__(self, model_type: str = "logistic"):
        self.model_type = model_type
        self.pipeline: Optional[Pipeline] = None
        self.label_map: Dict[str, int] = {}
        self.reverse_label_map: Dict[int, str] = {}
        self._build_label_map()
        self._build_pipeline()
    
    def _build_label_map(self):
        labels = [
            "cuisine_type",
            "main_ingredient", 
            "cooking_method",
            "flavor",
            "region",
            "nutrition",
            "recommendation",
            "open_qa"
        ]
        self.label_map = {label: i for i, label in enumerate(labels)}
        self.reverse_label_map = {i: label for label, i in self.label_map.items()}
    
    def _build_pipeline(self):
        vectorizer = TfidfVectorizer(
            tokenizer=self._tokenize,
            max_features=5000,
            ngram_range=(1, 2),
            min_df=1,
            max_df=0.95
        )
        
        if self.model_type == "logistic":
            classifier = LogisticRegression(
                max_iter=1000,
                multi_class='multinomial',
                solver='lbfgs',
                C=1.0
            )
        elif self.model_type == "naive_bayes":
            classifier = MultinomialNB(alpha=0.1)
        elif self.model_type == "svm":
            classifier = LinearSVC(
                max_iter=2000,
                C=0.5,
                dual='auto'
            )
        elif self.model_type == "random_forest":
            classifier = RandomForestClassifier(
                n_estimators=100,
                max_depth=20,
                random_state=42,
                n_jobs=-1
            )
        else:
            classifier = LogisticRegression(max_iter=1000)
        
        self.pipeline = Pipeline([
            ('tfidf', vectorizer),
            ('classifier', classifier)
        ])
    
    def _tokenize(self, text: str) -> List[str]:
        tokens = jieba.lcut(text)
        tokens = [t.strip() for t in tokens if len(t.strip()) > 0]
        return tokens
    
    def _generate_training_data(self) -> Tuple[List[str], List[str]]:
        questions = []
        labels = []
        
        cuisine_questions = [
            "红烧肉属于哪个菜系?", "宫保鸡丁属于什么菜系?", "水煮鱼是哪个菜系的?",
            "东坡肉属于哪个菜系?", "麻婆豆腐是什么菜系?", "鱼香肉丝属于哪个菜系?",
            "回锅肉是什么菜系?", "糖醋排骨属于哪个菜系?", "佛跳墙属于什么菜系?",
            "剁椒鱼头是哪个菜系的?", "这道菜属于哪个菜系?", "是什么菜系的?",
            "属于哪个菜系", "属于什么菜系", "是哪个菜系的", "是什么菜系",
            "这道菜是川菜吗?", "这道菜是粤菜吗?", "属于川菜还是湘菜?",
            "这道菜来自哪个菜系?", "请告诉我这道菜的菜系"
        ]
        questions.extend(cuisine_questions)
        labels.extend(["cuisine_type"] * len(cuisine_questions))
        
        ingredient_questions = [
            "宫保鸡丁的主要食材是什么?", "水煮鱼需要哪些食材?", "麻婆豆腐的主料是什么?",
            "红烧肉用什么食材?", "鱼香肉丝的主要食材有哪些?", "回锅肉的主料是什么?",
            "糖醋排骨需要什么食材?", "剁椒鱼头的主要食材是什么?", "主要食材是什么?",
            "主料有哪些?", "用什么食材做的?", "这道菜的主要原料是什么?",
            "需要准备什么食材?", "食材有哪些?", "主料是什么?",
            "这道菜用了什么食材?", "原料是什么?", "用什么材料做的?"
        ]
        questions.extend(ingredient_questions)
        labels.extend(["main_ingredient"] * len(ingredient_questions))
        
        cooking_questions = [
            "红烧肉怎么做?", "宫保鸡丁如何制作?", "水煮鱼的做法是什么?",
            "麻婆豆腐怎么做?", "东坡肉如何做?", "这道菜怎么做?",
            "做法是什么?", "如何制作?", "烹饪方法是什么?",
            "怎么做这道菜?", "请告诉我做法", "制作步骤是什么?",
            "怎么烹饪?", "如何做这道菜?", "做法步骤",
            "教我怎么做", "怎么做才好吃?", "制作方法"
        ]
        questions.extend(cooking_questions)
        labels.extend(["cooking_method"] * len(cooking_questions))
        
        flavor_questions = [
            "这道菜什么味道?", "红烧肉的口感如何?", "水煮鱼是什么味道?",
            "麻婆豆腐的味道怎么样?", "这道菜是什么口味?", "口感如何?",
            "味道怎么样?", "是什么味道?", "口味是什么?",
            "这道菜辣吗?", "味道如何?", "口感特点是什么?",
            "是什么风味?", "味道特点", "口感怎么样?"
        ]
        questions.extend(flavor_questions)
        labels.extend(["flavor"] * len(flavor_questions))
        
        region_questions = [
            "这道菜是哪里的?", "红烧肉是哪个地方的菜?", "宫保鸡丁是哪里的特色菜?",
            "水煮鱼来自哪个地区?", "东坡肉是哪里的名菜?", "佛跳墙是哪个地方的菜?",
            "这道菜来自哪里?", "是哪个地方的特色?", "产地在哪里?",
            "这道菜发源于哪里?", "是哪里的特产?", "来自哪个地区?",
            "这道菜起源于哪里?", "是哪个地区的菜?"
        ]
        questions.extend(region_questions)
        labels.extend(["region"] * len(region_questions))
        
        nutrition_questions = [
            "这道菜有什么营养?", "红烧肉的热量是多少?", "这道菜的营养价值如何?",
            "吃了有什么好处?", "营养成分是什么?", "热量高吗?",
            "这道菜健康吗?", "营养价值", "有什么功效?",
            "蛋白质含量高吗?", "脂肪含量怎么样?", "营养如何?"
        ]
        questions.extend(nutrition_questions)
        labels.extend(["nutrition"] * len(nutrition_questions))
        
        recommendation_questions = [
            "推荐一些川菜", "有什么好吃的?", "推荐适合健康饮食的菜品",
            "有什么好吃的湘菜?", "推荐一些辣味菜品", "有什么清淡的菜推荐?",
            "给我推荐几道菜", "适合吃什么?", "有什么推荐的?",
            "推荐一道好吃的菜", "今天吃什么?", "帮我推荐一些菜",
            "有什么特色菜推荐?", "推荐一些家常菜", "适合夏天吃的菜"
        ]
        questions.extend(recommendation_questions)
        labels.extend(["recommendation"] * len(recommendation_questions))
        
        open_questions = [
            "介绍一下川菜", "说说红烧肉", "这道菜怎么样?",
            "川菜有什么特点?", "粤菜和川菜有什么区别?", "这道菜好吃吗?",
            "这道菜有名吗?", "川菜有哪些代表菜?", "什么是苏菜?",
            "这道菜有什么故事?", "介绍一下这道菜", "这道菜的来历是什么?"
        ]
        questions.extend(open_questions)
        labels.extend(["open_qa"] * len(open_questions))
        
        return questions, labels
    
    def train(self, custom_data: Tuple[List[str], List[str]] = None) -> Dict:
        if custom_data:
            questions, labels = custom_data
        else:
            questions, labels = self._generate_training_data()
        
        X_train, X_test, y_train, y_test = train_test_split(
            questions, labels, test_size=0.2, random_state=42, stratify=labels
        )
        
        self.pipeline.fit(X_train, y_train)
        
        train_score = self.pipeline.score(X_train, y_train)
        test_score = self.pipeline.score(X_test, y_test)
        
        y_pred = self.pipeline.predict(X_test)
        report = classification_report(y_test, y_pred, output_dict=True, zero_division=0)
        
        cv_scores = cross_val_score(self.pipeline, questions, labels, cv=5)
        
        return {
            "train_accuracy": train_score,
            "test_accuracy": test_score,
            "cv_mean": cv_scores.mean(),
            "cv_std": cv_scores.std(),
            "classification_report": report,
            "training_samples": len(questions)
        }
    
    def predict(self, question: str) -> str:
        if self.pipeline is None:
            return "open_qa"
        
        prediction = self.pipeline.predict([question])[0]
        return prediction
    
    def predict_proba(self, question: str) -> Dict[str, float]:
        if self.pipeline is None:
            return {"open_qa": 1.0}
        
        if hasattr(self.pipeline.named_steps['classifier'], 'predict_proba'):
            proba = self.pipeline.predict_proba([question])[0]
            classes = self.pipeline.named_steps['classifier'].classes_
            return {cls: float(p) for cls, p in zip(classes, proba)}
        else:
            pred = self.predict(question)
            return {pred: 1.0}
    
    def classify_with_confidence(self, question: str) -> Tuple[str, float]:
        proba = self.predict_proba(question)
        best_label = max(proba, key=proba.get)
        confidence = proba[best_label]
        return best_label, confidence
    
    def save_model(self, path: str = None):
        if path is None:
            path = str(config.BASE_DIR / "cache" / "question_classifier.pkl")
        
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        
        model_data = {
            'pipeline': self.pipeline,
            'label_map': self.label_map,
            'reverse_label_map': self.reverse_label_map,
            'model_type': self.model_type
        }
        
        with open(path, 'wb') as f:
            pickle.dump(model_data, f)
        
        return path
    
    def load_model(self, path: str = None) -> bool:
        if path is None:
            path = str(config.BASE_DIR / "cache" / "question_classifier.pkl")
        
        if not Path(path).exists():
            return False
        
        with open(path, 'rb') as f:
            model_data = pickle.load(f)
        
        self.pipeline = model_data['pipeline']
        self.label_map = model_data['label_map']
        self.reverse_label_map = model_data['reverse_label_map']
        self.model_type = model_data.get('model_type', 'logistic')
        
        return True
    
    def load_or_train(self, path: str = None):
        if path is None:
            path = str(config.BASE_DIR / "cache" / "question_classifier.pkl")
        
        if self.load_model(path):
            print(f"Loaded question classifier from {path}")
        else:
            print("Training new question classifier...")
            metrics = self.train()
            print(f"Training accuracy: {metrics['train_accuracy']:.4f}")
            print(f"Test accuracy: {metrics['test_accuracy']:.4f}")
            print(f"CV accuracy: {metrics['cv_mean']:.4f} (+/- {metrics['cv_std']:.4f})")
            self.save_model(path)


class HybridQuestionClassifier:
    def __init__(self, use_ml: bool = True, ml_weight: float = 0.6):
        self.use_ml = use_ml
        self.ml_weight = ml_weight
        self.keyword_weight = 1 - ml_weight
        
        self.keyword_rules = config.QUESTION_TYPE_KEYWORDS
        
        self.ml_classifier = None
        if use_ml:
            self.ml_classifier = MLQuestionClassifier()
            self.ml_classifier.load_or_train()
        
        self.food_names = self._load_food_names()
    
    def _load_food_names(self) -> set:
        food_names = set()
        integrated_file = Path("integrated_data/foods_integrated.json")
        if integrated_file.exists():
            import json
            with open(integrated_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for food in data:
                    name = food.get("food_name", "")
                    if name:
                        food_names.add(name)
        return food_names
    
    def _keyword_classify(self, question: str) -> Tuple[str, float]:
        question = question.strip()
        
        for q_type, keywords in self.keyword_rules.items():
            for kw in keywords:
                if kw in question:
                    return q_type, 0.9
        
        return "open_qa", 0.3
    
    def classify(self, question: str) -> str:
        if not self.use_ml or self.ml_classifier is None:
            q_type, _ = self._keyword_classify(question)
            return q_type
        
        ml_type, ml_conf = self.ml_classifier.classify_with_confidence(question)
        kw_type, kw_conf = self._keyword_classify(question)
        
        if kw_conf >= 0.9:
            return kw_type
        
        if ml_conf >= 0.7:
            return ml_type
        
        if ml_type == kw_type:
            return ml_type
        
        return ml_type
    
    def classify_with_details(self, question: str) -> Dict:
        result = {
            "question": question,
            "final_type": None,
            "ml_prediction": None,
            "ml_confidence": None,
            "keyword_prediction": None,
            "keyword_confidence": None
        }
        
        if self.ml_classifier:
            ml_type, ml_conf = self.ml_classifier.classify_with_confidence(question)
            result["ml_prediction"] = ml_type
            result["ml_confidence"] = ml_conf
        
        kw_type, kw_conf = self._keyword_classify(question)
        result["keyword_prediction"] = kw_type
        result["keyword_confidence"] = kw_conf
        
        result["final_type"] = self.classify(question)
        
        return result
    
    def extract_food_name(self, question: str) -> Optional[str]:
        if self.food_names:
            sorted_names = sorted(self.food_names, key=len, reverse=True)
            for name in sorted_names:
                if name in question:
                    return name
        
        patterns = [
            r"(.+?)属于",
            r"(.+?)是",
            r"(.+?)需要",
            r"(.+?)怎么做",
            r"(.+?)的",
            r"(.+?)有什么",
            r"(.+?)怎么样",
            r"(.+?)怎么",
        ]
        
        for pattern in patterns:
            match = re.search(pattern, question)
            if match:
                food_name = match.group(1).strip()
                if len(food_name) >= 2 and len(food_name) <= 10:
                    return food_name
        
        return None
    
    def extract_ingredient(self, question: str) -> Optional[str]:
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


def evaluate_classifier():
    classifier = MLQuestionClassifier()
    metrics = classifier.train()
    
    print("\n" + "=" * 60)
    print("问题分类器评估报告")
    print("=" * 60)
    
    print(f"\n模型类型: {classifier.model_type}")
    print(f"训练样本数: {metrics['training_samples']}")
    print(f"训练准确率: {metrics['train_accuracy']:.4f}")
    print(f"测试准确率: {metrics['test_accuracy']:.4f}")
    print(f"交叉验证准确率: {metrics['cv_mean']:.4f} (+/- {metrics['cv_std']:.4f})")
    
    print("\n分类报告:")
    report = metrics['classification_report']
    for label, scores in report.items():
        if isinstance(scores, dict):
            print(f"  {label}:")
            print(f"    precision: {scores.get('precision', 0):.4f}")
            print(f"    recall: {scores.get('recall', 0):.4f}")
            print(f"    f1-score: {scores.get('f1-score', 0):.4f}")
    
    test_questions = [
        "红烧肉属于哪个菜系?",
        "宫保鸡丁的主要食材是什么?",
        "水煮鱼怎么做?",
        "这道菜是哪里的?",
        "推荐一些川菜",
        "这道菜什么味道?",
        "有什么好吃的?",
    ]
    
    print("\n测试预测:")
    for q in test_questions:
        pred, conf = classifier.classify_with_confidence(q)
        print(f"  '{q}' -> {pred} (confidence: {conf:.4f})")
    
    print("\n" + "=" * 60)
    
    return metrics


if __name__ == "__main__":
    evaluate_classifier()

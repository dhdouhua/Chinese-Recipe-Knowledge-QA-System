import json
import time
import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict, field
from pathlib import Path
from collections import defaultdict
import config
from qa_engine import QAEngine, AnswerResult
from data_processor import DataProcessor


@dataclass
class TestCase:
    question: str
    expected_answer: str
    question_type: str
    food_name: Optional[str] = None
    cuisine_type: Optional[str] = None
    image_path: Optional[str] = None


@dataclass
class EvaluationResult:
    question: str
    predicted_answer: str
    expected_answer: str
    question_type: str
    is_correct: bool
    confidence: float
    response_time: float
    source: str
    match_type: str
    error: Optional[str] = None


@dataclass
class EvaluationReport:
    total_questions: int
    correct_count: int
    accuracy: float
    avg_response_time: float
    min_response_time: float
    max_response_time: float
    accuracy_by_type: Dict[str, Dict[str, float]]
    response_time_by_type: Dict[str, Dict[str, float]]
    source_distribution: Dict[str, int]
    confidence_stats: Dict[str, float]
    results: List[EvaluationResult] = field(default_factory=list)


class TestQuestionSet:
    def __init__(self):
        self.test_cases: List[TestCase] = []
        self._build_test_set()
    
    def _build_test_set(self):
        self._add_cuisine_type_questions()
        self._add_ingredient_questions()
        self._add_cooking_method_questions()
        self._add_region_questions()
        self._add_recommendation_questions()
        self._add_open_questions()
    
    def _add_cuisine_type_questions(self):
        questions = [
            ("红烧肉属于哪个菜系?", "苏菜", "cuisine_type", "红烧肉"),
            ("宫保鸡丁属于什么菜系?", "川菜", "cuisine_type", "宫保鸡丁"),
            ("水煮鱼是哪个菜系的?", "川菜", "cuisine_type", "水煮鱼"),
            ("东坡肉属于哪个菜系?", "浙菜", "cuisine_type", "东坡肉"),
            ("麻婆豆腐是什么菜系?", "川菜", "cuisine_type", "麻婆豆腐"),
            ("鱼香肉丝属于哪个菜系?", "川菜", "cuisine_type", "鱼香肉丝"),
            ("回锅肉是什么菜系?", "川菜", "cuisine_type", "回锅肉"),
            ("糖醋排骨属于哪个菜系?", "苏菜", "cuisine_type", "糖醋排骨"),
            ("佛跳墙属于什么菜系?", "闽菜", "cuisine_type", "佛跳墙"),
            ("剁椒鱼头是哪个菜系的?", "湘菜", "cuisine_type", "剁椒鱼头"),
        ]
        for q, ans, q_type, food in questions:
            self.test_cases.append(TestCase(q, ans, q_type, food))
    
    def _add_ingredient_questions(self):
        questions = [
            ("宫保鸡丁的主要食材是什么?", "鸡肉", "main_ingredient", "宫保鸡丁"),
            ("水煮鱼需要哪些食材?", "鱼", "main_ingredient", "水煮鱼"),
            ("麻婆豆腐的主料是什么?", "豆腐", "main_ingredient", "麻婆豆腐"),
            ("红烧肉用什么食材?", "五花肉", "main_ingredient", "红烧肉"),
            ("鱼香肉丝的主要食材有哪些?", "猪肉", "main_ingredient", "鱼香肉丝"),
            ("回锅肉的主料是什么?", "猪肉", "main_ingredient", "回锅肉"),
            ("糖醋排骨需要什么食材?", "排骨", "main_ingredient", "糖醋排骨"),
            ("剁椒鱼头的主要食材是什么?", "鱼头", "main_ingredient", "剁椒鱼头"),
        ]
        for q, ans, q_type, food in questions:
            self.test_cases.append(TestCase(q, ans, q_type, food))
    
    def _add_cooking_method_questions(self):
        questions = [
            ("红烧肉怎么做?", "", "cooking_method", "红烧肉"),
            ("宫保鸡丁如何制作?", "", "cooking_method", "宫保鸡丁"),
            ("水煮鱼的做法是什么?", "", "cooking_method", "水煮鱼"),
            ("麻婆豆腐怎么做?", "", "cooking_method", "麻婆豆腐"),
            ("东坡肉如何做?", "", "cooking_method", "东坡肉"),
        ]
        for q, ans, q_type, food in questions:
            self.test_cases.append(TestCase(q, ans, q_type, food))
    
    def _add_region_questions(self):
        questions = [
            ("红烧肉是哪个地方的菜?", "", "region", "红烧肉"),
            ("宫保鸡丁是哪里的特色菜?", "", "region", "宫保鸡丁"),
            ("水煮鱼来自哪个地区?", "", "region", "水煮鱼"),
            ("东坡肉是哪里的名菜?", "", "region", "东坡肉"),
            ("佛跳墙是哪个地方的菜?", "", "region", "佛跳墙"),
        ]
        for q, ans, q_type, food in questions:
            self.test_cases.append(TestCase(q, ans, q_type, food))
    
    def _add_recommendation_questions(self):
        questions = [
            ("推荐一些川菜", "川菜", "recommendation"),
            ("推荐适合健康饮食的菜品", "粤菜", "recommendation"),
            ("有什么好吃的湘菜?", "湘菜", "recommendation"),
            ("推荐一些辣味菜品", "川菜", "recommendation"),
            ("有什么清淡的菜推荐?", "粤菜", "recommendation"),
        ]
        for q, ans, q_type in questions:
            self.test_cases.append(TestCase(q, ans, q_type))
    
    def _add_open_questions(self):
        questions = [
            ("有什么好吃的?", "", "open_qa"),
            ("今天吃什么?", "", "open_qa"),
            ("介绍一下川菜", "川菜", "open_qa"),
            ("有什么特色菜?", "", "open_qa"),
        ]
        for q, ans, q_type in questions:
            self.test_cases.append(TestCase(q, ans, q_type))
    
    def get_cases_by_type(self, q_type: str) -> List[TestCase]:
        return [tc for tc in self.test_cases if tc.question_type == q_type]
    
    def get_all_cases(self) -> List[TestCase]:
        return self.test_cases


class AnswerMatcher:
    @staticmethod
    def exact_match(predicted: str, expected: str) -> bool:
        return predicted.strip() == expected.strip()
    
    @staticmethod
    def contains_match(predicted: str, expected: str) -> bool:
        if not expected:
            return True
        predicted_lower = predicted.lower()
        expected_lower = expected.lower()
        return expected_lower in predicted_lower
    
    @staticmethod
    def cuisine_match(predicted: str, expected_cuisine: str) -> bool:
        predicted_lower = predicted.lower()
        expected_lower = expected_cuisine.lower()
        if expected_lower in predicted_lower:
            return True
        cuisine_aliases = {
            "川菜": ["川菜", "四川菜", "川味", "麻辣"],
            "粤菜": ["粤菜", "广东菜", "广式", "粤式"],
            "湘菜": ["湘菜", "湖南菜", "湘味"],
            "苏菜": ["苏菜", "江苏菜", "淮扬菜"],
            "浙菜": ["浙菜", "浙江菜", "杭帮菜"],
            "闽菜": ["闽菜", "福建菜"],
            "鲁菜": ["鲁菜", "山东菜"],
            "徽菜": ["徽菜", "安徽菜"],
        }
        aliases = cuisine_aliases.get(expected_cuisine, [expected_cuisine])
        return any(alias.lower() in predicted_lower for alias in aliases)
    
    @staticmethod
    def ingredient_match(predicted: str, expected_ingredient: str) -> bool:
        predicted_lower = predicted.lower()
        expected_lower = expected_ingredient.lower()
        if expected_lower in predicted_lower:
            return True
        ingredient_aliases = {
            "鸡肉": ["鸡肉", "鸡丁", "鸡块", "鸡胸肉", "鸡腿肉"],
            "猪肉": ["猪肉", "肉丝", "肉片", "五花肉", "里脊"],
            "鱼": ["鱼", "鱼肉", "鱼片", "鱼头", "鲈鱼", "草鱼"],
            "豆腐": ["豆腐", "豆花", "豆制品"],
            "排骨": ["排骨", "肋排", "猪排"],
        }
        aliases = ingredient_aliases.get(expected_ingredient, [expected_ingredient])
        return any(alias.lower() in predicted_lower for alias in aliases)


class Evaluator:
    def __init__(self, qa_engine: QAEngine):
        self.qa_engine = qa_engine
        self.test_set = TestQuestionSet()
        self.matcher = AnswerMatcher()
        self.results: List[EvaluationResult] = []
    
    def evaluate_single(self, test_case: TestCase) -> EvaluationResult:
        start_time = time.time()
        error = None
        
        try:
            if test_case.image_path:
                result = self.qa_engine.answer(
                    test_case.question,
                    image_path=test_case.image_path
                )
            else:
                result = self.qa_engine.answer(test_case.question)
        except Exception as e:
            result = AnswerResult(
                answer=f"错误: {str(e)}",
                confidence=0.0,
                question_type=test_case.question_type,
                related_foods=[],
                reasoning="",
                source="error"
            )
            error = str(e)
        
        response_time = time.time() - start_time
        
        is_correct, match_type = self._check_answer(
            result.answer,
            test_case.expected_answer,
            test_case.question_type
        )
        
        return EvaluationResult(
            question=test_case.question,
            predicted_answer=result.answer,
            expected_answer=test_case.expected_answer,
            question_type=test_case.question_type,
            is_correct=is_correct,
            confidence=result.confidence,
            response_time=response_time,
            source=result.source,
            match_type=match_type,
            error=error
        )
    
    def _check_answer(self, predicted: str, expected: str, q_type: str) -> Tuple[bool, str]:
        if not expected:
            if predicted and "抱歉" not in predicted and "无法" not in predicted:
                return True, "no_expected"
            return False, "no_expected"
        
        if q_type == "cuisine_type":
            if self.matcher.cuisine_match(predicted, expected):
                return True, "cuisine_match"
        elif q_type == "main_ingredient":
            if self.matcher.ingredient_match(predicted, expected):
                return True, "ingredient_match"
        elif q_type == "recommendation":
            if self.matcher.contains_match(predicted, expected):
                return True, "contains_match"
        else:
            if self.matcher.contains_match(predicted, expected):
                return True, "contains_match"
        
        if self.matcher.exact_match(predicted, expected):
            return True, "exact_match"
        
        return False, "no_match"
    
    def evaluate_all(self, test_cases: List[TestCase] = None) -> EvaluationReport:
        if test_cases is None:
            test_cases = self.test_set.get_all_cases()
        
        self.results = []
        for tc in test_cases:
            result = self.evaluate_single(tc)
            self.results.append(result)
        
        return self._generate_report()
    
    def evaluate_by_type(self, q_type: str) -> EvaluationReport:
        test_cases = self.test_set.get_cases_by_type(q_type)
        return self.evaluate_all(test_cases)
    
    def _generate_report(self) -> EvaluationReport:
        if not self.results:
            return EvaluationReport(
                total_questions=0,
                correct_count=0,
                accuracy=0.0,
                avg_response_time=0.0,
                min_response_time=0.0,
                max_response_time=0.0,
                accuracy_by_type={},
                response_time_by_type={},
                source_distribution={},
                confidence_stats={}
            )
        
        total = len(self.results)
        correct = sum(1 for r in self.results if r.is_correct)
        
        response_times = [r.response_time for r in self.results]
        avg_time = sum(response_times) / total
        min_time = min(response_times)
        max_time = max(response_times)
        
        accuracy_by_type = defaultdict(lambda: {"correct": 0, "total": 0})
        time_by_type = defaultdict(list)
        source_dist = defaultdict(int)
        confidences = []
        
        for r in self.results:
            accuracy_by_type[r.question_type]["total"] += 1
            if r.is_correct:
                accuracy_by_type[r.question_type]["correct"] += 1
            time_by_type[r.question_type].append(r.response_time)
            source_dist[r.source] += 1
            confidences.append(r.confidence)
        
        accuracy_by_type_final = {}
        for q_type, stats in accuracy_by_type.items():
            accuracy_by_type_final[q_type] = {
                "accuracy": stats["correct"] / stats["total"] if stats["total"] > 0 else 0,
                "correct": stats["correct"],
                "total": stats["total"]
            }
        
        response_time_by_type = {}
        for q_type, times in time_by_type.items():
            response_time_by_type[q_type] = {
                "avg": sum(times) / len(times),
                "min": min(times),
                "max": max(times)
            }
        
        confidence_stats = {
            "avg": sum(confidences) / len(confidences),
            "min": min(confidences),
            "max": max(confidences)
        }
        
        return EvaluationReport(
            total_questions=total,
            correct_count=correct,
            accuracy=correct / total if total > 0 else 0,
            avg_response_time=avg_time,
            min_response_time=min_time,
            max_response_time=max_time,
            accuracy_by_type=accuracy_by_type_final,
            response_time_by_type=response_time_by_type,
            source_distribution=dict(source_dist),
            confidence_stats=confidence_stats,
            results=self.results
        )
    
    def export_report(self, report: EvaluationReport, output_path: str = None) -> str:
        if output_path is None:
            output_path = str(config.BASE_DIR / "evaluation_report.json")
        
        report_dict = {
            "summary": {
                "total_questions": report.total_questions,
                "correct_count": report.correct_count,
                "accuracy": round(report.accuracy * 100, 2),
                "avg_response_time": round(report.avg_response_time, 4),
                "min_response_time": round(report.min_response_time, 4),
                "max_response_time": round(report.max_response_time, 4)
            },
            "accuracy_by_type": {
                k: {
                    "accuracy": round(v["accuracy"] * 100, 2),
                    "correct": v["correct"],
                    "total": v["total"]
                }
                for k, v in report.accuracy_by_type.items()
            },
            "response_time_by_type": {
                k: {kk: round(vv, 4) for kk, vv in v.items()}
                for k, v in report.response_time_by_type.items()
            },
            "source_distribution": report.source_distribution,
            "confidence_stats": {
                k: round(v, 4) for k, v in report.confidence_stats.items()
            },
            "detailed_results": [
                {
                    "question": r.question,
                    "predicted_answer": r.predicted_answer,
                    "expected_answer": r.expected_answer,
                    "question_type": r.question_type,
                    "is_correct": r.is_correct,
                    "confidence": round(r.confidence, 4),
                    "response_time": round(r.response_time, 4),
                    "source": r.source,
                    "match_type": r.match_type,
                    "error": r.error
                }
                for r in report.results
            ]
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report_dict, f, ensure_ascii=False, indent=2)
        
        return output_path
    
    def print_report(self, report: EvaluationReport):
        print("\n" + "=" * 60)
        print("中文食谱问答系统评估报告")
        print("=" * 60)
        
        print(f"\n【总体统计】")
        print(f"  总问题数: {report.total_questions}")
        print(f"  正确数: {report.correct_count}")
        print(f"  准确率: {report.accuracy * 100:.2f}%")
        print(f"  平均响应时间: {report.avg_response_time:.4f}s")
        print(f"  最小响应时间: {report.min_response_time:.4f}s")
        print(f"  最大响应时间: {report.max_response_time:.4f}s")
        
        print(f"\n【按问题类型统计】")
        for q_type, stats in report.accuracy_by_type.items():
            print(f"  {q_type}:")
            print(f"    准确率: {stats['accuracy'] * 100:.2f}% ({stats['correct']}/{stats['total']})")
            if q_type in report.response_time_by_type:
                time_stats = report.response_time_by_type[q_type]
                print(f"    平均响应时间: {time_stats['avg']:.4f}s")
        
        print(f"\n【数据来源分布】")
        for source, count in report.source_distribution.items():
            print(f"  {source}: {count}")
        
        print(f"\n【置信度统计】")
        print(f"  平均置信度: {report.confidence_stats['avg']:.4f}")
        print(f"  最小置信度: {report.confidence_stats['min']:.4f}")
        print(f"  最大置信度: {report.confidence_stats['max']:.4f}")
        
        print("\n" + "=" * 60)


class PerformanceBenchmark:
    def __init__(self, qa_engine: QAEngine):
        self.qa_engine = qa_engine
    
    def benchmark_response_time(self, questions: List[str], iterations: int = 3) -> Dict:
        results = []
        
        for q in questions:
            times = []
            for _ in range(iterations):
                start = time.time()
                self.qa_engine.answer(q)
                times.append(time.time() - start)
            
            avg_time = sum(times) / len(times)
            results.append({
                "question": q,
                "avg_time": avg_time,
                "min_time": min(times),
                "max_time": max(times),
                "iterations": iterations
            })
        
        return {
            "total_questions": len(questions),
            "iterations_per_question": iterations,
            "overall_avg_time": sum(r["avg_time"] for r in results) / len(results),
            "results": results
        }
    
    def benchmark_by_type(self, iterations: int = 3) -> Dict:
        test_questions = {
            "cuisine_type": "红烧肉属于哪个菜系?",
            "main_ingredient": "宫保鸡丁的主要食材是什么?",
            "cooking_method": "水煮鱼怎么做?",
            "region": "东坡肉是哪里的名菜?",
            "recommendation": "推荐一些川菜",
            "open_qa": "有什么好吃的?"
        }
        
        results = {}
        for q_type, question in test_questions.items():
            times = []
            for _ in range(iterations):
                start = time.time()
                self.qa_engine.answer(question)
                times.append(time.time() - start)
            
            results[q_type] = {
                "question": question,
                "avg_time": sum(times) / len(times),
                "min_time": min(times),
                "max_time": max(times)
            }
        
        return results


def run_evaluation():
    print("初始化问答引擎...")
    qa_engine = QAEngine(use_cache=True, use_neo4j=True)
    
    print("创建评估器...")
    evaluator = Evaluator(qa_engine)
    
    print("开始评估...")
    report = evaluator.evaluate_all()
    
    evaluator.print_report(report)
    
    output_path = evaluator.export_report(report)
    print(f"\n评估报告已保存到: {output_path}")
    
    return report


if __name__ == "__main__":
    run_evaluation()

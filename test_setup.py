import sys
from pathlib import Path

print("=" * 60)
print("中文食谱知识问答系统 - 环境测试")
print("=" * 60)

print("\n1. 测试Python版本...")
print(f"   Python版本: {sys.version}")

print("\n2. 测试必要模块导入...")
modules_to_test = [
    ("json", "JSON处理"),
    ("pathlib", "路径处理"),
    ("typing", "类型提示"),
    ("dataclasses", "数据类"),
    ("collections", "集合工具"),
]

basic_ok = True
for module, desc in modules_to_test:
    try:
        __import__(module)
        print(f"   ✓ {desc} ({module})")
    except ImportError as e:
        print(f"   ✗ {desc} ({module}): {e}")
        basic_ok = False

print("\n3. 测试第三方模块...")
third_party = [
    ("numpy", "数值计算"),
    ("PIL", "图像处理"),
]

third_ok = True
for module, desc in third_party:
    try:
        __import__(module)
        print(f"   ✓ {desc} ({module})")
    except ImportError as e:
        print(f"   ✗ {desc} ({module}): {e}")
        third_ok = False

print("\n4. 测试PyTorch和Transformers...")
try:
    import torch
    print(f"   ✓ PyTorch版本: {torch.__version__}")
    if torch.cuda.is_available():
        print(f"   ✓ CUDA可用: {torch.cuda.get_device_name(0)}")
    else:
        print(f"   ! CUDA不可用，将使用CPU运行")
except ImportError:
    print("   ✗ PyTorch未安装")

try:
    import transformers
    print(f"   ✓ Transformers版本: {transformers.__version__}")
except ImportError:
    print("   ✗ Transformers未安装")

print("\n5. 测试FastAPI...")
try:
    import fastapi
    print(f"   ✓ FastAPI版本: {fastapi.__version__}")
except ImportError:
    print("   ✗ FastAPI未安装")

print("\n6. 测试数据集...")
data_dir = Path(__file__).parent / "FoodieQA"
if data_dir.exists():
    print(f"   ✓ 数据目录存在: {data_dir}")
    
    textqa = data_dir / "textqa_tidy.json"
    sivqa = data_dir / "sivqa_tidy.json"
    mivqa = data_dir / "mivqa_tidy.json"
    images = data_dir / "images"
    
    if textqa.exists():
        print(f"   ✓ textqa_tidy.json 存在")
    if sivqa.exists():
        print(f"   ✓ sivqa_tidy.json 存在")
    if mivqa.exists():
        print(f"   ✓ mivqa_tidy.json 存在")
    if images.exists():
        image_count = len(list(images.glob("*")))
        print(f"   ✓ images目录存在，包含 {image_count} 个文件")
else:
    print(f"   ✗ 数据目录不存在: {data_dir}")

print("\n7. 测试数据处理模块...")
try:
    from data_processor import DataProcessor
    processor = DataProcessor()
    foods = processor.load_all_data()
    print(f"   ✓ 成功加载 {len(foods)} 个食物数据")
    print(f"   ✓ 文本问答: {len(processor.text_questions)} 条")
    print(f"   ✓ 单图VQA: {len(processor.sivqa_questions)} 条")
    print(f"   ✓ 多图VQA: {len(processor.mivqa_questions)} 条")
except Exception as e:
    print(f"   ✗ 数据处理测试失败: {e}")

print("\n8. 测试知识图谱模块...")
try:
    from knowledge_graph import build_knowledge_graph
    kg = build_knowledge_graph(foods)
    print(f"   ✓ 知识图谱节点数: {len(kg.nodes)}")
    print(f"   ✓ 知识图谱关系数: {len(kg.relationships)}")
except Exception as e:
    print(f"   ✗ 知识图谱测试失败: {e}")

print("\n" + "=" * 60)
print("测试完成!")
print("=" * 60)

print("\n提示:")
print("- 如果所有测试通过，可以运行 'python main.py' 启动服务")
print("- 或者运行 'start.bat' 一键启动")
print("- 服务启动后访问 http://localhost:8000 使用系统")

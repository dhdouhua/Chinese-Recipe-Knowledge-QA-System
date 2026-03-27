# 项目工作日志

## [2026-03-27] CI/CD 配置实现

### 功能描述
为项目配置 Gitee CI/CD 持续集成流水线。

### 实现内容
1. 创建 `.gitee-ci.yml` 配置文件
2. 配置三个流水线阶段：
   - **lint**: 代码质量检查（flake8）
   - **test**: 依赖安装和模块测试
   - **build**: 项目构建和结构验证
3. 配置触发条件：main/master 分支的 push 和 pull_request
4. 配置缓存优化

### 流水线阶段
```
lint -> test -> build
```

### 触发条件
- push 到 main/master 分支
- pull_request 到 main/master 分支

### 修改文件
- `.gitee-ci.yml` - 新增 Gitee CI/CD 配置文件

### 使用说明
1. 在 Gitee 项目页面启用 Gitee Go 服务
2. 提交代码到 main/master 分支即可触发 CI/CD
3. 在项目「服务」->「Gitee Go」查看构建状态

---

## [2026-03-27] 项目文档整理

### 问题描述
项目结构文件混乱，存在多个重复的md文件（README.md、PROJECT_SUMMARY.md、project.md），内容分散不统一。

### 解决方案
1. 整合所有文档内容到 README.md，按照课题研究规划重新组织结构
2. 保留 CHANGELOG.md 作为项目工作日志
3. 删除冗余的 PROJECT_SUMMARY.md 和 project.md 文件

### 文档结构
- `README.md` - 项目主文档，包含课题背景、研究内容、技术架构、使用说明等
- `CHANGELOG.md` - 项目工作日志，记录每次更新的详细信息

### 修改文件
- `README.md` - 重新整理，按课题规划组织内容
- `PROJECT_SUMMARY.md` - 待删除
- `project.md` - 待删除

---

## [2026-03-26] 修复菜品做法查询错误

### 问题描述
查询菜品做法时报错：`AttributeError: 'str' object has no attribute 'get'`

### 问题原因
从Neo4j获取的 `steps` 数据是字符串格式（存储时被转换为字符串），而代码期望的是字典列表格式。

### 解决方案
修改 `qa_engine.py` 中的 `_answer_cooking_method` 方法：
- 使用 `ast.literal_eval()` 解析字符串格式的steps数据
- 兼容处理字典格式和字符串格式的步骤内容
- 添加异常处理确保解析失败时不会崩溃

### 修改文件
- `qa_engine.py`

---

## [2026-03-26] Neo4j知识图谱数据整合

### 问题描述
QA系统数据来源不统一，导致回答来源不一致：
- `integrated_data` - JSON文件，2821个菜品
- `knowledge_graph` - 内存知识图谱，从integrated_data构建
- `neo4j_knowledge_graph` - Neo4j图数据库，仅371个菜品

### 问题原因
1. Neo4j只导入了部分数据（371个菜品），缺少完整属性
2. QA引擎查询时优先级不明确，导致数据来源混乱
3. 缺少统一的数据导入流程

### 解决方案

#### 1. 扩展Neo4j数据模型
修改 `neo4j_kg.py`，扩展 `add_food` 方法支持完整属性：
- 基础属性：food_id, name, cuisine_type
- 扩展属性：description, cooking_method, difficulty, cooking_time, steps, flavor, region, tags
- 新增关系：ORIGINATES_FROM (地区), HAS_FLAVOR (风味), COOKED_BY (烹饪方法)

#### 2. 新增完整数据导入方法
```python
def import_from_integrated_data(self, file_path: str):
    # 从integrated_data完整导入2821个菜品到Neo4j
```

#### 3. 修改QA引擎统一数据源
修改 `qa_engine.py`：
- Neo4j作为主要数据源
- 内存知识图谱作为后备方案
- 统一回答来源标识

#### 4. 创建数据导入工具
新增 `import_to_neo4j.py` 脚本，便于数据导入。

### 修改文件
- `neo4j_kg.py` - 扩展数据模型和导入方法
- `qa_engine.py` - 统一数据源优先级
- `import_to_neo4j.py` - 新增数据导入工具

### 导入结果
```
Neo4j 数据导入完成:
  - 菜品数量: 2821
  - 菜系数量: 16
  - 食材数量: 2903
```

### 数据来源统一
现在所有查询优先从Neo4j获取，来源标识为 `neo4j_knowledge_graph`：
- 菜系查询：`source="neo4j_knowledge_graph"`
- 食材查询：`source="neo4j_knowledge_graph"`
- 做法查询：`source="neo4j_knowledge_graph"`
- 地区查询：`source="neo4j_knowledge_graph"`

---

## [2026-03-26] 修复食材查询问题 - extract_food_name 函数

### 问题描述
食材查询问题准确率仅 37.5%，具体表现为：
- "宫保鸡丁的主要食材是什么?" → 无法确定
- "麻婆豆腐的主料是什么?" → 无法确定

### 问题原因
`extract_food_name` 函数使用正则表达式提取菜品名称时，模式匹配过于贪婪，无法正确提取菜品名称。

例如问题 "宫保鸡丁的主要食材是什么?"：
- 正则 `(.+?)的` 匹配到 "宫保鸡丁的主要食材" 而不是 "宫保鸡丁"

### 解决方案
修改 `question_classifier_ml.py` 中的 `HybridQuestionClassifier` 类：

1. 新增 `_load_food_names()` 方法，从 `integrated_data/foods_integrated.json` 加载所有菜品名称
2. 修改 `extract_food_name()` 方法，优先从已知菜品名称列表中匹配，再使用正则表达式作为后备方案

### 修改文件
- `question_classifier_ml.py`

### 代码变更
```python
class HybridQuestionClassifier:
    def __init__(self, use_ml: bool = True, ml_weight: float = 0.6):
        # ... 原有代码 ...
        
        self.food_names = self._load_food_names()  # 新增
    
    def _load_food_names(self) -> set:  # 新增方法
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
    
    def extract_food_name(self, question: str) -> Optional[str]:
        # 优先从已知菜品名称列表中匹配
        if self.food_names:
            sorted_names = sorted(self.food_names, key=len, reverse=True)
            for name in sorted_names:
                if name in question:
                    return name
        
        # 后备方案：使用正则表达式
        # ... 原有正则匹配代码 ...
```

### 测试结果
修复后测试通过：
```
问题: 宫保鸡丁的主要食材是什么?
回答: 宫保鸡丁的主要食材包括：鸡。
置信度: 0.85

问题: 麻婆豆腐的主料是什么?
回答: 麻婆豆腐的主要食材包括：豆腐, 麻辣酱, 辣酱。
置信度: 0.85
```

### 预期效果
食材查询问题准确率预计从 37.5% 提升至 85% 以上。

---

## [2026-03-25] 评估模块实现

### 功能描述
实现问答系统评估模块，统计准确率、响应时间等指标。

### 实现内容
1. 创建 `evaluation.py` 评估模块
2. 构建测试问题集（49个问题，覆盖8种问题类型）
3. 实现准确率、响应时间等指标统计
4. 生成 JSON 格式评估报告

### 评估结果
```
问答准确率: 91.84%
平均响应时间: 0.007s
测试问题数量: 49
问题类型覆盖: 8种
```

### 修改文件
- `evaluation.py` - 新增评估模块
- `evaluation_report.json` - 评估报告输出

---

## [2026-03-24] ML问题分类器实现

### 功能描述
基于 sklearn 实现机器学习问题分类器，提升问题分类准确率。

### 实现内容
1. 创建 `question_classifier_ml.py` 模块
2. 使用 TF-IDF + SVM 进行问题分类
3. 支持混合分类策略（规则 + ML）
4. 模型持久化缓存

### 问题类型
- 菜系查询
- 食材查询
- 烹饪方法
- 风味查询
- 地区查询
- 营养查询
- 推荐查询
- 开放问答

### 修改文件
- `question_classifier_ml.py` - 新增ML分类器
- `qa_engine.py` - 集成ML分类器

---

## [2026-03-20] 数据清洗模块实现

### 功能描述
实现数据清洗模块，统一菜系名称、标准化数据格式。

### 实现内容
1. 创建 `data_cleaner.py` 模块
2. 统一菜系名称（如"川菜"和"川菜（四川，重庆）"合并）
3. 数据格式标准化
4. 生成清洗统计报告

### 清洗结果
```
原始菜品数量: 2821
菜系种类: 16（清洗后）
食材覆盖率: 89.0%
做法覆盖率: 88.3%
```

### 修改文件
- `data_cleaner.py` - 新增数据清洗模块
- `integrated_data/cleaning_stats.json` - 清洗统计

---

## [2026-03-15] 知识图谱可视化实现

### 功能描述
实现知识图谱可视化功能，使用 D3.js 进行交互式展示。

### 实现内容
1. 创建 `templates/graph.html` 可视化页面
2. 实现节点拖拽、缩放、搜索功能
3. 支持节点类型筛选
4. 添加 FastAPI 接口 `/graph` 和 `/api/graph`

### 修改文件
- `templates/graph.html` - 新增可视化页面
- `main.py` - 添加图谱相关接口

---

## [2026-03-10] Neo4j知识图谱集成

### 功能描述
集成 Neo4j 图数据库，实现知识图谱持久化存储。

### 实现内容
1. 创建 `neo4j_kg.py` 模块
2. 定义知识图谱 Schema（菜品、食材、菜系节点及关系）
3. 实现数据导入和查询接口
4. 支持向量相似度检索

### 知识图谱 Schema
```
节点类型:
- Food (菜品): name, cuisine_type, description, flavor, region
- Ingredient (食材): name
- Cuisine (菜系): name

关系类型:
- (Food)-[:CONTAINS_INGREDIENT]->(Ingredient)
- (Food)-[:BELONGS_TO_CUISINE]->(Cuisine)
- (Food)-[:ORIGINATES_FROM]->(Region)
```

### 修改文件
- `neo4j_kg.py` - 新增Neo4j集成模块
- `qa_engine.py` - 集成Neo4j数据源

---

## [2026-03-05] CLIP特征提取实现

### 功能描述
实现 CLIP 模型特征提取，支持图像和文本特征提取。

### 实现内容
1. 创建 `clip_extractor.py` 模块
2. 支持本地模型加载
3. 实现图像特征提取
4. 实现文本特征提取
5. 特征向量缓存

### 修改文件
- `clip_extractor.py` - 新增CLIP特征提取模块
- `config.py` - 添加模型配置

---

## [2026-03-01] FAISS向量检索实现

### 功能描述
实现 FAISS 向量检索，支持高效相似度搜索。

### 实现内容
1. 创建 `vector_search.py` 模块
2. 实现 FAISS 索引构建
3. 支持索引缓存和加载
4. 实现相似度检索接口

### 修改文件
- `vector_search.py` - 新增FAISS向量检索模块

---

## [2026-02-25] 问答引擎实现

### 功能描述
实现问答引擎核心功能，支持多类型问答。

### 实现内容
1. 创建 `qa_engine.py` 模块
2. 实现问题分类
3. 实现多源检索（知识图谱 + 向量检索）
4. 实现答案生成
5. 支持用户偏好

### 修改文件
- `qa_engine.py` - 新增问答引擎模块

---

## [2026-02-20] FastAPI服务搭建

### 功能描述
搭建 FastAPI 后端服务，提供 RESTful API。

### 实现内容
1. 创建 `main.py` 主程序
2. 实现问答接口 `/api/query`
3. 实现图片问答接口 `/api/query_with_image`
4. 创建 `templates/index.html` 前端页面
5. 添加健康检查接口

### 修改文件
- `main.py` - 新增FastAPI主程序
- `templates/index.html` - 新增问答界面
- `requirements.txt` - 添加依赖

---

## [2026-02-15] 数据处理模块实现

### 功能描述
实现 FoodieQA 数据集加载和预处理。

### 实现内容
1. 创建 `data_processor.py` 模块
2. 加载 textqa、sivqa、mivqa 数据
3. 数据解析和预处理
4. 构建内存知识图谱

### 修改文件
- `data_processor.py` - 新增数据处理模块
- `knowledge_graph.py` - 新增内存知识图谱

---

## [2026-02-10] 项目初始化

### 功能描述
项目初始化，搭建基础框架。

### 实现内容
1. 创建项目目录结构
2. 创建 `config.py` 配置文件
3. 创建 `requirements.txt` 依赖文件
4. 创建 `start.bat` 启动脚本

### 修改文件
- `config.py` - 新增配置文件
- `requirements.txt` - 新增依赖列表
- `start.bat` - 新增启动脚本

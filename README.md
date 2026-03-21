# 中文食谱知识问答系统

基于 **CLIP 视觉大模型** 和 **知识图谱** 的多模态智能食谱问答系统，实现中文食谱的自然语言问答、图像识别、知识图谱可视化等功能。

## 功能特点

- 🔍 **多类型问答**: 支持菜系查询、食材查询、做法步骤、风味特点、地区查询、菜品推荐等多种问题类型
- 🖼️ **图像识别**: 基于 CLIP 模型的图像特征提取和相似度检索
- 📊 **知识图谱**: 支持内存知识图谱和 Neo4j 图数据库
- 🎯 **用户画像**: 支持健康饮食者、肉食爱好者、辣味爱好者、清淡饮食者等用户偏好
- 📈 **评估模块**: 内置准确率、响应时间等评估指标

## 技术架构

```
┌─────────────────────────────────────────────────────────────┐
│                        用户界面层                            │
│  ┌─────────────────┐  ┌─────────────────────────────────┐  │
│  │   问答界面       │  │      知识图谱可视化              │  │
│  └─────────────────┘  └─────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                        API 服务层 (FastAPI)                  │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                        问答引擎层                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ 问题分类器    │  │ 多源检索     │  │ 答案生成     │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│  Neo4j 知识图谱  │ │  FAISS 向量检索  │ │  CLIP 特征提取  │
└─────────────────┘ └─────────────────┘ └─────────────────┘
```

## 数据统计

| 数据项 | 数量 |
|--------|------|
| 菜品总数 | 2821 |
| 菜系种类 | 10+ |
| 知识图谱节点 | 5746 |
| 知识图谱关系 | 14389 |
| 向量索引 | 84 |

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/your-username/Chinese-Recipe-Knowledge-QA-System.git
cd Chinese-Recipe-Knowledge-QA-System
```

### 2. 创建虚拟环境

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 下载 CLIP 模型

将 CLIP 模型下载到 `models/clip-vit-base-patch32` 目录，或修改 `config.py` 中的模型路径。

### 5. 准备数据

将 FoodieQA 数据集放入 `FoodieQA/` 目录:
- `textqa_tidy.json`
- `sivqa_tidy.json`
- `mivqa_tidy.json`
- `images/`

### 6. 启动 Neo4j (可选)

```bash
# 下载并解压 Neo4j
# 修改 conf/neo4j.conf:
# dbms.security.auth_enabled=false

# 启动服务
neo4j console
```

### 7. 运行项目

```bash
python main.py
```

访问地址:
- 问答系统: http://localhost:8000
- 知识图谱: http://localhost:8000/graph
- API 文档: http://localhost:8000/docs

## 项目结构

```
Chinese-Recipe-Knowledge-QA-System/
├── main.py                 # FastAPI 主程序
├── config.py               # 配置文件
├── data_processor.py       # 数据处理模块
├── clip_extractor.py       # CLIP 特征提取
├── vector_search.py        # FAISS 向量检索
├── knowledge_graph.py      # 内存知识图谱
├── neo4j_kg.py             # Neo4j 知识图谱
├── qa_engine.py            # 问答引擎
├── evaluation.py           # 评估模块
├── data_integrator.py      # 数据整合脚本
├── meishijie_spider.py     # 菜谱爬虫
├── requirements.txt        # 依赖列表
│
├── templates/
│   ├── index.html          # 问答界面
│   └── graph.html          # 知识图谱可视化
│
├── FoodieQA/               # 数据集
├── models/                 # 本地模型
├── cache/                  # 缓存文件
├── integrated_data/        # 整合后的数据
└── crawled_data/           # 爬取的数据
```

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 问答系统首页 |
| `/graph` | GET | 知识图谱可视化页面 |
| `/api/query` | POST | 文本问答接口 |
| `/api/query_with_image` | POST | 图片问答接口 |
| `/api/foods` | GET | 菜品列表 |
| `/api/cuisines` | GET | 菜系列表 |
| `/api/graph` | GET | 图谱数据接口 |

## 问题类型支持

| 类型 | 关键词 | 示例 |
|------|--------|------|
| 菜系查询 | 菜系、属于哪个 | 红烧肉属于哪个菜系？ |
| 食材查询 | 主要食材、主料 | 宫保鸡丁需要哪些食材？ |
| 烹饪方法 | 怎么做、做法 | 水煮鱼怎么做？ |
| 风味查询 | 味道、口感 | 这道菜什么味道？ |
| 地区查询 | 哪个地方、哪里 | 东坡肉是哪里的菜？ |
| 推荐查询 | 推荐、适合 | 推荐一些川菜 |

## 评估模块

运行评估:

```bash
python evaluation.py
```

评估报告将保存到 `evaluation_report.json`。

## 数据爬取

爬取美食杰菜谱数据:

```bash
python meishijie_spider.py
```

整合数据:

```bash
python data_integrator.py
```

## 依赖项

- Python 3.8+
- FastAPI
- Neo4j (可选)
- PyTorch
- Transformers
- FAISS
- CLIP

## 参考资料

- [CLIP 论文](https://arxiv.org/abs/2103.00020)
- [Neo4j 文档](https://neo4j.com/docs/)
- [FAISS 文档](https://github.com/facebookresearch/faiss)
- [FastAPI 文档](https://fastapi.tiangolo.com/)
- [FoodieQA 数据集](https://huggingface.co/datasets/lyan62/FoodieQA)

## License

MIT License

## 致谢

- [FoodieQA](https://huggingface.co/datasets/lyan62/FoodieQA) - 多模态中文食谱数据集
- [美食杰](https://www.meishijie.cc/) - 菜谱数据来源

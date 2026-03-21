import os
import shutil
from pathlib import Path
from typing import Optional, List
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

import config
from qa_engine import QAEngine, AnswerResult


app = FastAPI(
    title="中文食谱知识问答系统",
    description="基于CLIP视觉大模型和知识图谱的智能食谱问答系统",
    version="1.0.0"
)

static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

templates_dir = Path(__file__).parent / "templates"
templates_dir.mkdir(exist_ok=True)
templates = Jinja2Templates(directory=str(templates_dir))

upload_dir = Path(__file__).parent / "uploads"
upload_dir.mkdir(exist_ok=True)

qa_engine: Optional[QAEngine] = None


class QueryRequest(BaseModel):
    question: str
    user_profile: str = "health_conscious"


class QueryResponse(BaseModel):
    answer: str
    confidence: float
    question_type: str
    related_foods: List[dict]
    reasoning: str
    source: str


@app.on_event("startup")
async def startup_event():
    global qa_engine
    print("Initializing QA Engine...")
    qa_engine = QAEngine(use_cache=True)
    print("QA Engine initialized!")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "user_profiles": config.USER_PROFILES
    })


@app.post("/api/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    if not qa_engine:
        raise HTTPException(status_code=503, detail="QA Engine not initialized")
    
    result = qa_engine.answer(request.question, request.user_profile)
    
    return QueryResponse(
        answer=result.answer,
        confidence=result.confidence,
        question_type=result.question_type,
        related_foods=result.related_foods,
        reasoning=result.reasoning,
        source=result.source
    )


@app.post("/api/query_with_image", response_model=QueryResponse)
async def query_with_image(
    question: str = Form(...),
    user_profile: str = Form("health_conscious"),
    image: UploadFile = File(None)
):
    if not qa_engine:
        raise HTTPException(status_code=503, detail="QA Engine not initialized")
    
    image_path = None
    if image and image.filename:
        file_ext = os.path.splitext(image.filename)[1]
        image_path = upload_dir / f"temp_{os.urandom(8).hex()}{file_ext}"
        
        with open(image_path, "wb") as f:
            shutil.copyfileobj(image.file, f)
    
    try:
        result = qa_engine.answer(question, user_profile, str(image_path) if image_path else None)
        
        return QueryResponse(
            answer=result.answer,
            confidence=result.confidence,
            question_type=result.question_type,
            related_foods=result.related_foods,
            reasoning=result.reasoning,
            source=result.source
        )
    finally:
        if image_path and image_path.exists():
            os.remove(image_path)


@app.get("/api/foods")
async def list_foods(cuisine: Optional[str] = None, limit: int = 20):
    if not qa_engine:
        raise HTTPException(status_code=503, detail="QA Engine not initialized")
    
    foods = list(qa_engine.foods.values())
    
    if cuisine:
        foods = [f for f in foods if cuisine in f.cuisine_type]
    
    foods = foods[:limit]
    
    return {
        "foods": [
            {
                "name": f.food_name,
                "cuisine": f.cuisine_type,
                "ingredients": f.main_ingredients,
                "image_path": f.image_path
            }
            for f in foods
        ],
        "total": len(foods)
    }


@app.get("/api/cuisines")
async def list_cuisines():
    if not qa_engine:
        raise HTTPException(status_code=503, detail="QA Engine not initialized")
    
    if qa_engine.neo4j_kg and qa_engine.neo4j_kg.driver:
        cuisines = qa_engine.neo4j_kg.get_all_cuisines()
        return {"cuisines": cuisines, "source": "neo4j"}
    
    cuisines = set()
    for food in qa_engine.foods.values():
        cuisines.add(food.cuisine_type)
    
    return {"cuisines": sorted(list(cuisines)), "source": "memory"}


@app.get("/api/user_profiles")
async def list_user_profiles():
    return {"profiles": config.USER_PROFILES}


@app.get("/health")
async def health_check():
    neo4j_status = "connected" if qa_engine and qa_engine.neo4j_kg and qa_engine.neo4j_kg.driver else "disconnected"
    return {
        "status": "healthy",
        "qa_engine": "initialized" if qa_engine else "not_initialized",
        "neo4j": neo4j_status
    }


@app.get("/api/graph")
async def get_knowledge_graph(limit: int = 50, cuisine: str = None):
    if not qa_engine or not qa_engine.neo4j_kg or not qa_engine.neo4j_kg.driver:
        raise HTTPException(status_code=503, detail="Neo4j not connected")
    
    graph_data = qa_engine.neo4j_kg.get_graph_data(limit=limit, cuisine=cuisine)
    return graph_data


@app.get("/api/graph/search")
async def search_knowledge_graph(food_name: str, depth: int = 1):
    if not qa_engine or not qa_engine.neo4j_kg or not qa_engine.neo4j_kg.driver:
        raise HTTPException(status_code=503, detail="Neo4j not connected")
    
    graph_data = qa_engine.neo4j_kg.search_food_graph(food_name, depth=depth)
    return graph_data


@app.get("/graph", response_class=HTMLResponse)
async def graph_page(request: Request):
    return templates.TemplateResponse("graph.html", {
        "request": request,
        "cuisines": qa_engine.neo4j_kg.get_all_cuisines() if qa_engine and qa_engine.neo4j_kg else []
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

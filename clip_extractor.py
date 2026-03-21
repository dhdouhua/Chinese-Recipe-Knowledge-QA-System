import torch
import numpy as np
from PIL import Image
from pathlib import Path
from typing import List, Dict, Optional, Union
import json
import config
import os

CLIP_AVAILABLE = False
try:
    from transformers import AutoProcessor, AutoModel
    CLIP_AVAILABLE = True
except ImportError:
    print("Transformers not available, using fallback mode")


class CLIPExtractor:
    _instance = None
    _initialized = False
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, model_name: str = None, device: str = None, offline_mode: bool = False):
        if self._initialized:
            return
        
        self.model_name = model_name or config.MODEL_NAME
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.offline_mode = offline_mode or not CLIP_AVAILABLE
        self.model = None
        self.processor = None
        self.embedding_dim = config.EMBEDDING_DIM
        
        if not self.offline_mode and CLIP_AVAILABLE:
            self._load_model()
        
        self._initialized = True
    
    def _load_model(self):
        print(f"Loading CLIP model: {self.model_name} on {self.device}")
        
        local_model_path = Path(__file__).parent / "models" / "clip-vit-base-patch32"
        
        if local_model_path.exists():
            print(f"Found local model at: {local_model_path}")
            try:
                self.processor = AutoProcessor.from_pretrained(str(local_model_path))
                self.model = AutoModel.from_pretrained(str(local_model_path)).to(self.device)
                self.model.eval()
                self.model_name = str(local_model_path)
                print(f"Successfully loaded local CLIP model!")
                return
            except Exception as e:
                print(f"Failed to load local model: {str(e)[:100]}")
        
        models_to_try = [
            self.model_name,
            "openai/clip-vit-base-patch16",
            "openai/clip-vit-large-patch14",
        ]
        
        for model_name in models_to_try:
            try:
                print(f"Trying to load: {model_name}")
                self.processor = AutoProcessor.from_pretrained(model_name)
                self.model = AutoModel.from_pretrained(model_name).to(self.device)
                self.model.eval()
                self.model_name = model_name
                print(f"Successfully loaded: {model_name}")
                return
            except Exception as e:
                print(f"Failed to load {model_name}: {str(e)[:100]}")
                continue
        
        print("Warning: Could not load any CLIP model, using fallback mode")
        self.offline_mode = True
        self.model = None
        self.processor = None
    
    def extract_image_features(self, image_path: Union[str, Path]) -> np.ndarray:
        if self.offline_mode or self.model is None:
            return self._fallback_image_features(image_path)
        
        if isinstance(image_path, str):
            image_path = Path(image_path)
        
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")
        
        image = Image.open(image_path).convert('RGB')
        
        with torch.no_grad():
            inputs = self.processor(images=image, return_tensors="pt").to(self.device)
            outputs = self.model.get_image_features(pixel_values=inputs['pixel_values'])
            features = outputs.pooler_output
            features = features / features.norm(dim=-1, keepdim=True)
        
        return features.squeeze().cpu().numpy()
    
    def extract_text_features(self, text: str) -> np.ndarray:
        if self.offline_mode or self.model is None:
            return self._fallback_text_features(text)
        
        with torch.no_grad():
            inputs = self.processor(text=[text], return_tensors="pt", padding=True).to(self.device)
            outputs = self.model.get_text_features(
                input_ids=inputs.get('input_ids'),
                attention_mask=inputs.get('attention_mask')
            )
            features = outputs.pooler_output
            features = features / features.norm(dim=-1, keepdim=True)
        
        return features.squeeze().cpu().numpy()
    
    def _fallback_text_features(self, text: str) -> np.ndarray:
        np.random.seed(hash(text) % (2**32))
        features = np.random.randn(self.embedding_dim).astype('float32')
        features = features / np.linalg.norm(features)
        return features
    
    def _fallback_image_features(self, image_path: Union[str, Path]) -> np.ndarray:
        if isinstance(image_path, str):
            image_path = Path(image_path)
        
        if image_path.exists():
            np.random.seed(hash(str(image_path)) % (2**32))
        else:
            np.random.seed(42)
        
        features = np.random.randn(self.embedding_dim).astype('float32')
        features = features / np.linalg.norm(features)
        return features
    
    def extract_batch_text_features(self, texts: List[str]) -> np.ndarray:
        if self.offline_mode or self.model is None:
            return np.array([self._fallback_text_features(t) for t in texts])
        
        with torch.no_grad():
            inputs = self.processor(text=texts, return_tensors="pt", padding=True, truncation=True).to(self.device)
            outputs = self.model.get_text_features(
                input_ids=inputs.get('input_ids'),
                attention_mask=inputs.get('attention_mask')
            )
            features = outputs.pooler_output
            features = features / features.norm(dim=-1, keepdim=True)
        
        return features.cpu().numpy()
    
    def extract_batch_image_features(self, image_paths: List[Union[str, Path]]) -> np.ndarray:
        if self.offline_mode or self.model is None:
            return np.array([self._fallback_image_features(p) for p in image_paths])
        
        images = []
        for path in image_paths:
            try:
                img = Image.open(path).convert('RGB')
                images.append(img)
            except Exception as e:
                print(f"Error loading image {path}: {e}")
                images.append(Image.new('RGB', (224, 224), (0, 0, 0)))
        
        with torch.no_grad():
            inputs = self.processor(images=images, return_tensors="pt", padding=True).to(self.device)
            outputs = self.model.get_image_features(pixel_values=inputs['pixel_values'])
            features = outputs.pooler_output
            features = features / features.norm(dim=-1, keepdim=True)
        
        return features.cpu().numpy()
    
    def compute_similarity(self, features1: np.ndarray, features2: np.ndarray) -> float:
        return float(np.dot(features1, features2))
    
    def compute_similarity_matrix(self, query_features: np.ndarray, 
                                   database_features: np.ndarray) -> np.ndarray:
        return np.dot(database_features, query_features)


class EmbeddingCache:
    def __init__(self, cache_dir: Path = None):
        self.cache_dir = cache_dir or config.CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.embeddings_file = config.EMBEDDINGS_FILE
        self.metadata_file = config.METADATA_FILE
        
        self.embeddings: Optional[np.ndarray] = None
        self.metadata: List[Dict] = []
    
    def save(self, embeddings: np.ndarray, metadata: List[Dict]):
        np.save(self.embeddings_file, embeddings)
        with open(self.metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        self.embeddings = embeddings
        self.metadata = metadata
        print(f"Saved {len(metadata)} embeddings to cache")
    
    def load(self) -> tuple:
        if self.embeddings_file.exists() and self.metadata_file.exists():
            self.embeddings = np.load(self.embeddings_file)
            with open(self.metadata_file, 'r', encoding='utf-8') as f:
                self.metadata = json.load(f)
            return self.embeddings, self.metadata
        return None, None
    
    def exists(self) -> bool:
        return self.embeddings_file.exists() and self.metadata_file.exists()


def build_food_embeddings(processor, clip_extractor, batch_size: int = 32) -> tuple:
    from data_processor import DataProcessor
    
    data_processor = DataProcessor()
    foods = data_processor.load_all_data()
    foods_with_images = data_processor.get_foods_with_images()
    
    print(f"Building embeddings for {len(foods_with_images)} foods with images...")
    
    all_embeddings = []
    all_metadata = []
    
    for i in range(0, len(foods_with_images), batch_size):
        batch = foods_with_images[i:i+batch_size]
        image_paths = [config.DATA_DIR / f.image_path for f in batch]
        
        valid_paths = []
        valid_foods = []
        for path, food in zip(image_paths, batch):
            if path.exists():
                valid_paths.append(path)
                valid_foods.append(food)
        
        if valid_paths:
            embeddings = clip_extractor.extract_batch_image_features(valid_paths)
            all_embeddings.append(embeddings)
            
            for food in valid_foods:
                all_metadata.append({
                    'food_id': food.food_id,
                    'food_name': food.food_name,
                    'cuisine_type': food.cuisine_type,
                    'main_ingredients': food.main_ingredients,
                    'image_path': food.image_path
                })
        
        if (i // batch_size) % 5 == 0:
            print(f"Processed {min(i + batch_size, len(foods_with_images))}/{len(foods_with_images)}")
    
    all_embeddings = np.vstack(all_embeddings)
    return all_embeddings, all_metadata


if __name__ == "__main__":
    clip = CLIPExtractor()
    
    text_features = clip.extract_text_features("红烧肉是一道经典的中式菜肴")
    print(f"Text features shape: {text_features.shape}")
    
    cache = EmbeddingCache()
    if not cache.exists():
        print("Building embeddings cache...")
        embeddings, metadata = build_food_embeddings(None, clip)
        cache.save(embeddings, metadata)
    else:
        print("Loading embeddings from cache...")
        embeddings, metadata = cache.load()
        print(f"Loaded {len(metadata)} embeddings")

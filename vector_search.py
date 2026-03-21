import numpy as np
import json
from typing import List, Dict, Optional, Tuple
from pathlib import Path
import config


class VectorSearch:
    def __init__(self, dimension: int = None):
        self.dimension = dimension or config.EMBEDDING_DIM
        self.embeddings: Optional[np.ndarray] = None
        self.metadata: List[Dict] = []
        self.index = None
        self._use_faiss = False
        
        self._try_load_faiss()
    
    def _try_load_faiss(self):
        try:
            import faiss
            self._use_faiss = True
            self.faiss = faiss
            print("FAISS loaded successfully")
        except ImportError:
            print("FAISS not available, using numpy for similarity search")
            self._use_faiss = False
    
    def build_index(self, embeddings: np.ndarray, metadata: List[Dict]):
        self.embeddings = embeddings.astype('float32')
        self.metadata = metadata
        
        if self._use_faiss:
            self.faiss.normalize_L2(self.embeddings)
            self.index = self.faiss.IndexFlatIP(self.dimension)
            self.index.add(self.embeddings)
        else:
            norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
            self.embeddings = self.embeddings / norms
        
        print(f"Built index with {len(metadata)} vectors")
    
    def search(self, query_embedding: np.ndarray, top_k: int = 10) -> List[Dict]:
        if self.embeddings is None or len(self.metadata) == 0:
            return []
        
        query = query_embedding.reshape(1, -1).astype('float32')
        
        if self._use_faiss and self.index is not None:
            self.faiss.normalize_L2(query)
            similarities, indices = self.index.search(query, min(top_k, len(self.metadata)))
            similarities = similarities[0]
            indices = indices[0]
        else:
            query = query / np.linalg.norm(query)
            similarities = np.dot(self.embeddings, query.T).flatten()
            indices = np.argsort(similarities)[::-1][:top_k]
            similarities = similarities[indices]
        
        results = []
        for idx, sim in zip(indices, similarities):
            if idx < len(self.metadata):
                result = self.metadata[idx].copy()
                result['similarity'] = float(sim)
                results.append(result)
        
        return results
    
    def search_by_text(self, text_embedding: np.ndarray, top_k: int = 10) -> List[Dict]:
        return self.search(text_embedding, top_k)
    
    def search_by_image(self, image_embedding: np.ndarray, top_k: int = 10) -> List[Dict]:
        return self.search(image_embedding, top_k)
    
    def hybrid_search(self, text_embedding: np.ndarray, 
                      image_embedding: np.ndarray,
                      text_weight: float = 0.5,
                      top_k: int = 10) -> List[Dict]:
        text_results = self.search(text_embedding, top_k * 2)
        image_results = self.search(image_embedding, top_k * 2)
        
        combined_scores = {}
        
        for result in text_results:
            food_id = result['food_id']
            combined_scores[food_id] = {
                'metadata': result,
                'score': result['similarity'] * text_weight
            }
        
        for result in image_results:
            food_id = result['food_id']
            if food_id in combined_scores:
                combined_scores[food_id]['score'] += result['similarity'] * (1 - text_weight)
            else:
                combined_scores[food_id] = {
                    'metadata': result,
                    'score': result['similarity'] * (1 - text_weight)
                }
        
        sorted_results = sorted(combined_scores.values(), 
                               key=lambda x: x['score'], reverse=True)[:top_k]
        
        results = []
        for item in sorted_results:
            result = item['metadata'].copy()
            result['similarity'] = item['score']
            results.append(result)
        
        return results
    
    def get_similar_foods(self, food_id: str, top_k: int = 5) -> List[Dict]:
        for i, meta in enumerate(self.metadata):
            if meta.get('food_id') == food_id:
                return self.search(self.embeddings[i], top_k + 1)[1:]
        return []
    
    def save_index(self, path: Path = None):
        path = path or config.CACHE_DIR
        path.mkdir(parents=True, exist_ok=True)
        
        np.save(path / "embeddings.npy", self.embeddings)
        with open(path / "metadata.json", 'w', encoding='utf-8') as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)
        
        if self._use_faiss and self.index is not None:
            self.faiss.write_index(self.index, str(path / "faiss_index.bin"))
        
        print(f"Index saved to {path}")
    
    def load_index(self, path: Path = None) -> bool:
        path = path or config.CACHE_DIR
        
        embeddings_file = path / "embeddings.npy"
        metadata_file = path / "metadata.json"
        
        if not embeddings_file.exists() or not metadata_file.exists():
            return False
        
        self.embeddings = np.load(embeddings_file)
        with open(metadata_file, 'r', encoding='utf-8') as f:
            self.metadata = json.load(f)
        
        if self._use_faiss:
            faiss_file = path / "faiss_index.bin"
            if faiss_file.exists():
                self.index = self.faiss.read_index(str(faiss_file))
            else:
                self.faiss.normalize_L2(self.embeddings)
                self.index = self.faiss.IndexFlatIP(self.dimension)
                self.index.add(self.embeddings)
        
        print(f"Loaded index with {len(self.metadata)} vectors")
        return True


if __name__ == "__main__":
    vector_search = VectorSearch()
    
    if vector_search.load_index():
        print("Index loaded successfully")
        
        query = np.random.randn(512).astype('float32')
        results = vector_search.search(query, top_k=5)
        
        print("\nSearch results:")
        for r in results:
            print(f"  {r['food_name']}: {r['similarity']:.4f}")
    else:
        print("No index found. Please build the index first.")

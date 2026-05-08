import os, json, glob
import chromadb
from chromadb.utils import embedding_functions
from dataclasses import dataclass
from typing import Optional

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
CHROMA_PATH = os.path.join(BASE_DIR, "chroma_db")
KNOWLEDGE_PATH = os.path.join(BASE_DIR, "knowledge")

@dataclass
class SearchResult:
    content: str
    source: str
    confidence: float
    metadata: dict

_client = None
_collection = None

def _get_collection():
    global _client, _collection
    if _collection is not None:
        return _collection
    
    ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
    _client = chromadb.PersistentClient(path=CHROMA_PATH)
    _collection = _client.get_or_create_collection("operational_knowledge", embedding_function=ef, metadata={"hnsw:space": "cosine"})
    
    if _collection.count() == 0:
        _load_knowledge()
    
    return _collection

def _load_knowledge():
    docs, metas, ids = [], [], []
    
    # Load incidents
    for path in glob.glob(os.path.join(KNOWLEDGE_PATH, "incidents", "*.json")):
        with open(path) as f:
            data = json.load(f)
        text = f"{data.get('title','')} {data.get('description','')} {data.get('root_cause','')} {' '.join(data.get('error_signals', []))}"
        docs.append(text)
        metas.append({"source": os.path.basename(path), "type": "incident", "incident_id": data.get("incident_id",""), "has_resolution": "resolution" in data})
        ids.append(f"inc_{data.get('incident_id', os.path.basename(path))}")
    
    # Load runbooks
    for path in glob.glob(os.path.join(KNOWLEDGE_PATH, "runbooks", "*.md")):
        with open(path) as f:
            content = f.read()
        docs.append(content[:2000])
        metas.append({"source": os.path.basename(path), "type": "runbook"})
        ids.append(f"rb_{os.path.basename(path)}")
    
    if docs:
        _collection.add(documents=docs, metadatas=metas, ids=ids)

def search_knowledge(query: str, top_k: int = 3) -> list[SearchResult]:
    col = _get_collection()
    results = col.query(query_texts=[query], n_results=min(top_k, col.count()))
    
    out = []
    for i, doc in enumerate(results["documents"][0]):
        distance = results["distances"][0][i]
        confidence = round(1 - distance, 3)
        out.append(SearchResult(
            content=doc,
            source=results["metadatas"][0][i].get("source", "unknown"),
            confidence=confidence,
            metadata=results["metadatas"][0][i]
        ))
    return out

def get_incident_by_id(incident_id: str) -> Optional[dict]:
    path = os.path.join(KNOWLEDGE_PATH, "incidents", f"{incident_id}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return None

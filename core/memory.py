import os
import sys
import chromadb
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import MEMORY_DIR

os.makedirs(MEMORY_DIR, exist_ok=True)

_client = chromadb.PersistentClient(path=MEMORY_DIR)
_collection = _client.get_or_create_collection("toji_memory")


def save_memory(user_input: str, toji_response: str):
    """Save a conversation exchange to long-term memory."""
    try:
        doc_id = datetime.now().strftime("%Y%m%d%H%M%S%f")
        _collection.add(
            documents=[f"User: {user_input}\nToji: {toji_response}"],
            ids=[doc_id],
            metadatas=[{"timestamp": datetime.now().isoformat()}]
        )
    except Exception as e:
        print(f"[Memory] Save error: {e}")


def recall(query: str, n_results=3) -> str:
    """Recall relevant past conversations."""
    try:
        results = _collection.query(query_texts=[query], n_results=n_results)
        if results and results["documents"] and results["documents"][0]:
            return "\n---\n".join(results["documents"][0])
        return ""
    except Exception:
        return ""


def get_memory_count() -> int:
    try:
        return _collection.count()
    except Exception:
        return 0

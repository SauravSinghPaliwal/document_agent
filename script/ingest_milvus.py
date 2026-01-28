
import os
import sys
import argparse
from typing import List, Dict
import time
from dotenv import load_dotenv
from pymilvus import MilvusClient, DataType

# Add parent dir to path so we can import from server/script
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

load_dotenv()

# Configuration
MILVUS_URI = os.getenv("MILVUS_URI", "http://192.168.1.245:19530")
COLLECTION_PREFIX = os.getenv("MILVUS_COLLECTION_PREFIX", "kb_")

NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
EMBED_MODEL = os.getenv("NIM_EMBED_MODEL", "nvidia/nv-embedqa-e5-v5-passage")

if not NVIDIA_API_KEY.startswith("nvapi-"):
    print("Error: NVIDIA_API_KEY invalid/missing")
    sys.exit(1)

# Clients
client = MilvusClient(uri=MILVUS_URI)
embedder = NVIDIAEmbeddings(model=EMBED_MODEL, api_key=NVIDIA_API_KEY)

def get_embedding(text: str) -> List[float]:
    return embedder.embed_query(text)

def create_collection_if_not_exists(collection_name: str, dim: int):
    if client.has_collection(collection_name):
        return
    
    # Schema creation
    # Auto-id is safer unless we have specific string IDs we want to enforce. 
    # Qdrant implementation used MD5 hashes as IDs. We can try to preserve that if we use VarChar for ID.
    schema = MilvusClient.create_schema(
        auto_id=False,
        enable_dynamic_field=True,
    )
    schema.add_field(field_name="id", datatype=DataType.VARCHAR, max_length=64, is_primary=True)
    schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=dim)
    
    # Index params
    index_params = client.prepare_index_params()
    index_params.add_index(
        field_name="vector",
        index_type="AUTOINDEX",
        metric_type="COSINE"
    )
    
    client.create_collection(
        collection_name=collection_name,
        schema=schema,
        index_params=index_params
    )
    print(f"Created collection: {collection_name}")

def ingest_text(collection: str, text: str, meta: Dict):
    # Dummy chunking specifically for testing; fastpi_app.py has the real one
    # This script is mostly for manual ingest or testing
    short_text = text[:1000] 
    vector = get_embedding(short_text)
    dim = len(vector)
    
    create_collection_if_not_exists(collection, dim)
    
    # ID generation
    import hashlib
    doc_id = hashlib.md5(text.encode("utf-8")).hexdigest()
    
    data = [{
        "id": doc_id,
        "vector": vector,
        "text": text,
        **meta
    }]
    
    res = client.insert(collection_name=collection, data=data)
    print(f"Inserted: {res}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collection", default="kb_test")
    parser.add_argument("--text", help="Text to ingest")
    args = parser.parse_args()
    
    if args.text:
        ingest_text(args.collection, args.text, {"source": "manual_script"})
    else:
        print("Provide --text to ingest sample.")

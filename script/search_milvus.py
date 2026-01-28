
import os
import sys
import argparse
from dotenv import load_dotenv
from pymilvus import MilvusClient

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

load_dotenv()

MILVUS_URI = os.getenv("MILVUS_URI", "http://192.168.1.245:19530")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
EMBED_MODEL = os.getenv("NIM_EMBED_MODEL", "nvidia/nv-embedqa-e5-v5-query") # Query model

client = MilvusClient(uri=MILVUS_URI)
embedder = NVIDIAEmbeddings(model=EMBED_MODEL, api_key=NVIDIA_API_KEY, truncate="END")

def search(collection: str, query: str, k: int=5):
    if not client.has_collection(collection):
        print(f"Collection {collection} does not exist.")
        return

    vector = embedder.embed_query(query)
    
    res = client.search(
        collection_name=collection,
        data=[vector],
        limit=k,
        output_fields=["*"] # Fetch all dynamic fields
    )
    
    print(f"Found {len(res[0])} results:")
    for hit in res[0]:
        print(f"ID: {hit['id']}, Score: {hit['distance']}")
        entity = hit['entity']
        print(f"Metadata: {entity}")
        print("-" * 40)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("query", help="Search query")
    parser.add_argument("--collection", default="kb_test")
    parser.add_argument("-k", type=int, default=5)
    args = parser.parse_args()
    
    search(args.collection, args.query, args.k)

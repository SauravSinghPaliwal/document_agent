import os
from dotenv import load_dotenv
from pymilvus import MilvusClient

load_dotenv()

MILVUS_URI = os.getenv("MILVUS_URI", "http://192.168.1.245:19530")

print(f"Connecting to Milvus at {MILVUS_URI}...")
try:
    client = MilvusClient(uri=MILVUS_URI)
    print("✅ Client created successfully")
    print(f"Client server vars: {client.get_server_version()}")
except Exception as e:
    print(f"❌ Connection failed: {e}")

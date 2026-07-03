#!/bin/bash
set -e

echo "Pre-downloading ChromaDB embedding model..."
python3 -c "
import chromadb
import sys
try:
    client = chromadb.Client()
    col = client.get_or_create_collection('init_check', metadata={'hnsw:space': 'cosine'})
    col.add(documents=['test'], ids=['test_init'])
    col.query(query_texts=['test'], n_results=1)
    print('ChromaDB embedding model ready')
except Exception as e:
    print(f'ChromaDB init warning: {e}')
" 2>&1 || true

echo "Starting AI Gateway..."
exec uvicorn src.main:app --host 0.0.0.0 --port 8002

import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import re
import hashlib
import json
import os
from datetime import datetime

# Cache for embeddings to avoid recomputing
_embedding_cache = {}
_model = None

def get_model():
    """Lazy load the sentence transformer model"""
    global _model
    if _model is None:
        print("📥 Loading sentence transformer model (first time may take a moment)...")
        _model = SentenceTransformer('all-MiniLM-L6-v2')
        print("✅ Model loaded successfully")
    return _model

def chunk_text(text, chunk_size=500, overlap=100):
    """
    Split text into overlapping chunks for better semantic search
    
    Args:
        text: The full textbook text
        chunk_size: Maximum characters per chunk
        overlap: Overlap between chunks to preserve context
    
    Returns:
        List of (chunk_text, chunk_index)
    """
    # Split by paragraphs first
    paragraphs = re.split(r'\n\s*\n', text)
    chunks = []
    current_chunk = ""
    chunk_index = 0
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
            
        # If adding this paragraph exceeds chunk size, save current and start new
        if len(current_chunk) + len(para) > chunk_size and current_chunk:
            chunks.append((current_chunk.strip(), chunk_index))
            chunk_index += 1
            # Keep overlap by starting new chunk with last few characters
            overlap_text = current_chunk[-overlap:] if overlap > 0 else ""
            current_chunk = overlap_text + " " + para
        else:
            if current_chunk:
                current_chunk += "\n\n" + para
            else:
                current_chunk = para
    
    # Don't forget the last chunk
    if current_chunk:
        chunks.append((current_chunk.strip(), chunk_index))
    
    return chunks

def get_textbook_embeddings(textbook_id, text):
    """
    Get or compute embeddings for a textbook
    
    Args:
        textbook_id: Unique ID for the textbook
        text: The full textbook text
    
    Returns:
        Dictionary with embeddings and chunk info
    """
    # Check cache first
    cache_key = f"textbook_{textbook_id}"
    if cache_key in _embedding_cache:
        print(f"📦 Using cached embeddings for textbook {textbook_id}")
        return _embedding_cache[cache_key]
    
    print(f"🔨 Computing embeddings for textbook {textbook_id}...")
    
    # Chunk the text
    chunks = chunk_text(text)
    chunk_texts = [chunk[0] for chunk in chunks]
    
    # Get embeddings
    model = get_model()
    embeddings = model.encode(chunk_texts, convert_to_numpy=True)
    
    # Store in cache
    result = {
        'chunks': chunks,
        'embeddings': embeddings,
        'chunk_texts': chunk_texts
    }
    _embedding_cache[cache_key] = result
    
    print(f"✅ Created {len(chunks)} chunks with embeddings")
    return result

def semantic_search(query, textbook_id, text, top_k=3):
    """
    Perform semantic search on a textbook
    
    Args:
        query: The search query
        textbook_id: ID of the textbook
        text: Full textbook text
        top_k: Number of top results to return
    
    Returns:
        List of matches with scores and chunks
    """
    try:
        # Get embeddings for the textbook
        textbook_data = get_textbook_embeddings(textbook_id, text)
        chunks = textbook_data['chunks']
        embeddings = textbook_data['embeddings']
        
        # Encode the query
        model = get_model()
        query_embedding = model.encode([query], convert_to_numpy=True)
        
        # Compute similarities
        similarities = cosine_similarity(query_embedding, embeddings)[0]
        
        # Get top k results
        top_indices = np.argsort(similarities)[-top_k:][::-1]
        
        results = []
        for idx in top_indices:
           if similarities[idx] > 0.15:  # Threshold for relevance # Threshold for relevance
                chunk_text, chunk_idx = chunks[idx]
                results.append({
                    'chunk': chunk_text,
                    'chunk_index': chunk_idx,
                    'score': float(similarities[idx]),
                    'relevance': 'high' if similarities[idx] > 0.7 else 'medium' if similarities[idx] > 0.5 else 'low'
                })
        
        return results
        
    except Exception as e:
        print(f"❌ Error in semantic search: {str(e)}")
        return []

def find_best_chunk_for_topic(topic, textbook_id, text):
    """
    Find the best chunk for a specific topic (used in /api/simplify)
    
    Args:
        topic: The topic to find
        textbook_id: ID of the textbook
        text: Full textbook text
    
    Returns:
        Best matching chunk or None
    """
    results = semantic_search(topic, textbook_id, text, top_k=1)
    if results:
        return results[0]['chunk']
    return None

def invalidate_index(textbook_id):
    """
    Clear cached embeddings for a textbook (useful when updating content)
    
    Args:
        textbook_id: ID of the textbook
    """
    cache_key = f"textbook_{textbook_id}"
    if cache_key in _embedding_cache:
        del _embedding_cache[cache_key]
        print(f"🗑️ Invalidated cache for textbook {textbook_id}")
        return True
    return False

# Optional: Pre-compute and save embeddings to disk for faster startup
def save_embeddings_to_disk(textbook_id, text, save_dir='embeddings_cache'):
    """
    Save computed embeddings to disk for persistence between restarts
    """
    try:
        os.makedirs(save_dir, exist_ok=True)
        textbook_data = get_textbook_embeddings(textbook_id, text)
        
        # Save as numpy arrays and metadata
        filepath = os.path.join(save_dir, f"emb_{textbook_id}.npz")
        np.savez_compressed(
            filepath,
            embeddings=textbook_data['embeddings'],
            chunks=np.array(textbook_data['chunks'], dtype=object)
        )
        print(f"💾 Saved embeddings to {filepath}")
        return True
    except Exception as e:
        print(f"⚠️ Could not save embeddings: {str(e)}")
        return False

def load_embeddings_from_disk(textbook_id, load_dir='embeddings_cache'):
    """
    Load pre-computed embeddings from disk
    """
    try:
        filepath = os.path.join(load_dir, f"emb_{textbook_id}.npz")
        if os.path.exists(filepath):
            data = np.load(filepath, allow_pickle=True)
            embeddings = data['embeddings']
            chunks = list(data['chunks'])
            
            result = {
                'chunks': [(chunk[0], int(chunk[1])) for chunk in chunks],
                'embeddings': embeddings,
                'chunk_texts': [chunk[0] for chunk in chunks]
            }
            
            cache_key = f"textbook_{textbook_id}"
            _embedding_cache[cache_key] = result
            print(f"📂 Loaded embeddings from {filepath}")
            return True
    except Exception as e:
        print(f"⚠️ Could not load embeddings: {str(e)}")
        return False
    return False

# retriever.py
import os
import glob
import pickle
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

KB_DIR = "./kb"
MODEL_PATH = "./models/tfidf_model.pkl"
DOCS_PATH = "./models/tfidf_docs.pkl"

def load_kb():
    docs = []
    doc_files = glob.glob(os.path.join(KB_DIR, "*.md"))
    for f in doc_files:
        with open(f, "r", encoding="utf-8") as fh:
            text = fh.read()
        docs.append({"doc": os.path.basename(f), "text": text})
    return docs

def build_index():
    docs = load_kb()
    if not docs:
        print("No KB files found in ./kb. Add .md files and re-run.")
        return
    texts = [d["text"] for d in docs]
    vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1,2))
    tfidf = vectorizer.fit_transform(texts)
    os.makedirs("models", exist_ok=True)
    with open(MODEL_PATH, "wb") as fh:
        pickle.dump({"vectorizer": vectorizer, "tfidf": tfidf}, fh)
    with open(DOCS_PATH, "wb") as fh:
        pickle.dump(docs, fh)
    print(f"Indexed {len(docs)} docs")

def load_index():
    with open(MODEL_PATH, "rb") as fh:
        model = pickle.load(fh)
    with open(DOCS_PATH, "rb") as fh:
        docs = pickle.load(fh)
    return model["vectorizer"], model["tfidf"], docs

def search_kb(query: str, top_k: int = 3):
    if not os.path.exists(MODEL_PATH) or not os.path.exists(DOCS_PATH):
        raise RuntimeError("Index not found. Run retriever.build_index() or `python retriever.py` first.")
    vectorizer, tfidf, docs = load_index()
    qv = vectorizer.transform([query])
    cosine_similarities = linear_kernel(qv, tfidf).flatten()
    top_indices = cosine_similarities.argsort()[-top_k:][::-1]
    results = []
    for idx in top_indices:
        results.append({
            "doc": docs[idx]["doc"],
            "chunk": docs[idx]["text"],
            "score": float(cosine_similarities[idx])
        })
    return results

if __name__ == "__main__":
    build_index()

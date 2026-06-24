
import sys
import os
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import logging

# Config Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add parent directory to path to import shared modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data_crawler import DataCrawler
from text_preprocessor import TextPreprocessor
from stopwords_loader import stopwords_loader
from dbscan.clustering_analyzer import DBSCANClusteringAnalyzer

# Initialize FastAPI app
app = FastAPI(title="DBSCAN Clustering Visualization")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables to hold data
GLOBAL_DATA = {
    "tfidf_matrix": None,
    "feature_names": None,
    "articles": None,
    "processed_texts": None
}

class AnalysisRequest(BaseModel):
    eps: float
    min_samples: int

def load_data():
    """Load and preprocess data on startup"""
    logger.info("Loading stopwords...")
    stopwords_loader.load_stopwords()

    logger.info("Loading articles...")
    crawler = DataCrawler()
    
    # Try to find the file in current dir or dbscan dir
    from config import OUTPUT_FILE
    
    data_file_path = OUTPUT_FILE
    if not os.path.exists(data_file_path):
        # Fallback check inside dbscan folder
        dbscan_file_path = os.path.join("dbscan", os.path.basename(OUTPUT_FILE))
        if os.path.exists(dbscan_file_path):
            data_file_path = dbscan_file_path
    
    if os.path.exists(data_file_path):
        logger.info(f"Loading data from {data_file_path}...")
        articles = crawler.load_articles(filename=data_file_path)
    else:
        logger.info("Data file not found, crawling...")
        articles = crawler.crawl_articles()
    
    logger.info(f"Loaded {len(articles)} articles.")

    logger.info("Preprocessing texts...")
    preprocessor = TextPreprocessor()
    processed_texts, valid_articles = preprocessor.preprocess_articles(articles)
    
    logger.info("Vectorizing...")
    analyzer = DBSCANClusteringAnalyzer()
    tfidf_matrix, feature_names = analyzer.vectorize_texts(processed_texts)
    
    GLOBAL_DATA["tfidf_matrix"] = tfidf_matrix
    GLOBAL_DATA["feature_names"] = feature_names
    GLOBAL_DATA["articles"] = valid_articles
    GLOBAL_DATA["processed_texts"] = processed_texts
    logger.info("Data initialization complete.")

@app.on_event("startup")
async def startup_event():
    load_data()

@app.get("/", response_class=HTMLResponse)
async def read_root():
    # Read the HTML file directly
    with open(os.path.join(os.path.dirname(__file__), "templates", "index.html"), "r", encoding="utf-8") as f:
        return f.read()

@app.post("/api/analyze")
async def analyze_clustering(request: AnalysisRequest):
    if GLOBAL_DATA["tfidf_matrix"] is None:
        return {"error": "Data not initialized"}
    
    analyzer = DBSCANClusteringAnalyzer(eps=request.eps, min_samples=request.min_samples)
    
    # Perform clustering (re-using pre-computed matrix)
    labels = analyzer.perform_clustering(
        GLOBAL_DATA["tfidf_matrix"], 
        eps=request.eps, 
        min_samples=request.min_samples
    )
    
    # Analyze results
    results = analyzer.analyze_clusters(
        labels, 
        GLOBAL_DATA["tfidf_matrix"], 
        GLOBAL_DATA["feature_names"], 
        GLOBAL_DATA["articles"]
    )
    
    # Generate frontend data
    response_data = analyzer.get_frontend_data_with_articles(
        GLOBAL_DATA["tfidf_matrix"],
        labels,
        results,
        GLOBAL_DATA["articles"],
        method='pca' # 使用 PCA 代替 t-SNE，更好地保留全局距离关系
    )
    
    return response_data

if __name__ == "__main__":
    uvicorn.run("dbscan.server:app", host="0.0.0.0", port=8000, reload=True)

import os
from elasticsearch import Elasticsearch
from dotenv import load_dotenv

load_dotenv()

ES_URL     = os.getenv("ES_URL")
ES_API_KEY = os.getenv("ES_API_KEY")
INDEX_NAME = "menu_items"

def get_es():
    return Elasticsearch(
        ES_URL,
        api_key=ES_API_KEY
    )

def create_index():
    es = get_es()
    if es.indices.exists(index=INDEX_NAME):
        print(f"✅ Index {INDEX_NAME} already exists")
        return

    # Define mapping (schema for Elasticsearch)
    mapping = {
        "mappings": {
            "properties": {
                "item_id":     {"type": "keyword"},
                "name":        {
                    "type": "text",
                    "analyzer": "standard",
                    "fields": {
                        "keyword": {"type": "keyword"}
                    }
                },
                "description": {"type": "text", "analyzer": "standard"},
                "category":    {"type": "keyword"},
                "category_name": {"type": "text"},
                "price":       {"type": "float"},
                "is_veg":      {"type": "boolean"},
                "is_available":{"type": "boolean"},
                "tags":        {"type": "text"}
            }
        },
        "settings": {
            "number_of_shards":   1,
            "number_of_replicas": 0
        }
    }

    es.indices.create(index=INDEX_NAME, body=mapping)
    print(f"✅ Index {INDEX_NAME} created!")

def index_item(item: dict):
    """Add/update a menu item in Elasticsearch"""
    es = get_es()
    es.index(
        index    = INDEX_NAME,
        id       = item["item_id"],
        document = item
    )
    print(f"✅ Indexed: {item['name']}")

def search_items(
    query      : str,
    is_veg     : bool = None,
    max_price  : float = None,
    category   : str = None,
    size       : int = 10
) -> list:
    """
    Full-text search with filters
    Supports fuzzy matching for typos!
    """
    es = get_es()

    # Build search query
    must_clauses = []
    filter_clauses = []

    # Full text search with fuzzy matching
    if query:
        must_clauses.append({
            "multi_match": {
                "query":     query,
                "fields":    ["name^3", "description", "category_name", "tags"],
                "fuzziness": "AUTO",  # ← handles typos automatically!
                "type":      "best_fields"
            }
        })

    # Filters (exact match, no scoring)
    if is_veg is not None:
        filter_clauses.append({"term": {"is_veg": is_veg}})

    if max_price:
        filter_clauses.append({"range": {"price": {"lte": max_price}}})

    if category:
        filter_clauses.append({"term": {"category": category}})

    # Always filter available items
    filter_clauses.append({"term": {"is_available": True}})

    # Build final query
    search_body = {
        "query": {
            "bool": {
                "must":   must_clauses if must_clauses else [{"match_all": {}}],
                "filter": filter_clauses
            }
        },
        "size": size,
        "_source": True
    }

    response = es.search(index=INDEX_NAME, body=search_body)
    hits = response["hits"]["hits"]

    return [
        {
            **hit["_source"],
            "_score": hit["_score"]
        }
        for hit in hits
    ]

def delete_item(item_id: str):
    """Remove item from search index"""
    es = get_es()
    try:
        es.delete(index=INDEX_NAME, id=item_id)
        print(f"✅ Deleted: {item_id}")
    except Exception as e:
        print(f"⚠️ Delete failed: {e}")

def get_suggestions(prefix: str) -> list:
    """Autocomplete suggestions as user types"""
    es = get_es()

    response = es.search(
        index = INDEX_NAME,
        body  = {
            "query": {
                "match_phrase_prefix": {
                    "name": {
                        "query":          prefix,
                        "max_expansions": 10
                    }
                }
            },
            "size": 5,
            "_source": ["item_id", "name", "price", "is_veg"]
        }
    )

    return [hit["_source"] for hit in response["hits"]["hits"]]

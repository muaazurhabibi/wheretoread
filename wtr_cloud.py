import firebase_admin
from firebase_admin import credentials, firestore, storage

import wtr_data
import wtr_config

import logging
logging.basicConfig(
    level=wtr_config.CONFIG["app_settings"]["debug_level"],
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

creds = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(creds, {
    "storageBucket": "wheretoread-19cb7.appspot.com"
})

db = firestore.client()

def sync_local_to_cloud(coll_name:str):
    cl = wtr_data.cl
    coll = cl.get_collection(coll_name)
    data = coll.get(include=["embeddings", "documents", "metadatas"])

    batch = db.batch()
    for i, chunk_id in enumerate(data["ids"]):
        doc_reference = db.collection("DOCUMENT_EMBEDDINGS").document(chunk_id)
        batch.set(
            doc_reference, {
                'embedding': data["embeddings"][i],
                "text": data["documents"][i],
                "source": data["metadatas"][i].get("source"),
                "page": data["metadatas"][i].get("page"),
                "chunk_index": data["metadatas"][i].get("chunk_index"),
            }
        )

        if (i+1) % 500 == 0:
            batch.commit()
            batch = db.batch()
    batch.commit()

def sync_cloud_to_local():
    pass
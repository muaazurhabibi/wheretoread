import firebase_admin
from firebase_admin import credentials, firestore, storage

import wtr_data
import wtr_config

SYNC_BATCH_SIZE = 100

import logging
logging.basicConfig(
    level=wtr_config.CONFIG["app_settings"]["debug_level"],
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

DOC_EMBEDDINGS_COLLECTION = "DOCUMENT_EMBEDDINGS"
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
        doc_reference = db.collection(f"{DOC_EMBEDDINGS_COLLECTION}_{coll_name}").document(chunk_id)
        batch_data = {
                'embedding': data["embeddings"][i],
                "text": data["documents"][i],
                "source": data["metadatas"][i].get("source"),
                "page": data["metadatas"][i].get("page"),
                "chunk_index": data["metadatas"][i].get("chunk_index"),
            }
        if hasattr(batch_data['embedding'], "tolist"): batch_data['embedding'] = batch_data["embedding"].tolist()

        batch.set(
            doc_reference, batch_data
        )

        if (i+1) % SYNC_BATCH_SIZE == 0:
            batch.commit()
            batch = db.batch()
    batch.commit()

def sync_cloud_to_local(coll_name:str):
    cl = wtr_data.cl
    coll = cl.get_or_create_collection(coll_name)

    docs = db.collection(f"{DOC_EMBEDDINGS_COLLECTION}_{coll_name}").stream()

    ids, embeddings, documents, metadatas = [], [], [], []

    for d in docs:
        data = d.to_dict()
        print(data)
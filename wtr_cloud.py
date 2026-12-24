'''
google firebase is used as the cloud provider
we store the embeddings of the documents user uploads in the cloud
this module implements and manages all cloud related functions and procedures
'''

import firebase_admin
from firebase_admin import credentials, firestore

import wtr_data
import wtr_config

# batch size used in syncing (too low takes too long, too high batch size is very large)
SYNC_BATCH_SIZE = 100

# its logger
import logging
logging.basicConfig(
    level=wtr_config.CONFIG["app_settings"]["debug_level"],
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

DOC_EMBEDDINGS_COLLECTION = "DOCUMENT_EMBEDDINGS" # prefix of the collection name in the cloud
if not firebase_admin._apps:
    creds = credentials.Certificate("serviceAccountKey.json") # credentials of google firebsae
    firebase_admin.initialize_app(creds)

# the db client
db = firestore.client()

# this syncs the local vector database to the cloud
def sync_local_to_cloud(coll_name:str):
    # the chromadb client
    cl = wtr_data.cl
    # get the collection and all needed data
    coll = cl.get_collection(coll_name)
    data = coll.get(include=["embeddings", "documents", "metadatas"])

    # create a batch
    batch = db.batch()
    # for each chunk, get the needed data (id, embedding, source, etc) and add them to the batch.
    # if batch size is reached, commit the batch and open a new batch
    for i, chunk_id in enumerate(data["ids"]):
        doc_reference = db.collection(f"{DOC_EMBEDDINGS_COLLECTION}_{coll_name}").document(chunk_id)
        batch_data = {
            'embedding': data["embeddings"][i],
            "text": data["documents"][i],
            "source": data["metadatas"][i].get("source"),
            "page": data["metadatas"][i].get("page"),
            "chunk_idx": data["metadatas"][i].get("chunk_idx"),
        }
        if hasattr(batch_data['embedding'], "tolist"): batch_data['embedding'] = batch_data["embedding"].tolist()

        batch.set(
            doc_reference, batch_data
        )

        if (i+1) % SYNC_BATCH_SIZE == 0:
            batch.commit()
            batch = db.batch()
    batch.commit()

# just the inverse of local to cloud
def sync_cloud_to_local(coll_name:str):
    cl = wtr_data.cl
    coll = cl.get_or_create_collection(coll_name)

    # open a stream to the cloud docs
    docs = db.collection(f"{DOC_EMBEDDINGS_COLLECTION}_{coll_name}").stream()

    ids, embeddings, documents, metadatas = [], [], [], []

    # for each data, get its values, reconstruct it into lists and use coll.add
    for d in docs:
        data = d.to_dict()

        ids.append(d.id)
        embeddings.append(data['embedding'])
        documents.append(data['text'])
        metadatas.append(
            {
                "source": data['source'],
                "page": data['page'],
                "chunk_index": data['chunk_idx'] if data['chunk_idx'] is not None else 0
            }
        )

    if ids:
        coll.add(
            ids, embeddings, metadatas, documents
        )

    print("Synched cloud to local")
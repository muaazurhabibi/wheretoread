'''
the main backend of the program
this module handles the file loading (mainly pdfs) and vector database construction
for pdf loading we use pymupdf, for vector databse its chromadb
ollama is used here to load the embedding model and generate embeddings that will be stored in the vector database
'''

import chromadb
import ollama
import pymupdf
import sys
import uuid
import os

import wtr_config

# define some variables (models and chunk values)
EMBEDDING_MODEL = wtr_config.CONFIG['models_settings']['embedding_model']
LANGUAGE_MODEL = wtr_config.CONFIG['models_settings']['language_model']
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100 # overlap is how much the chunk's data will overlap with its neighbours

# its logger
import logging
logging.basicConfig(
    level=wtr_config.CONFIG["app_settings"]["debug_level"],
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# create the chromadb client on disk
cl = chromadb.PersistentClient("./chromadb")

# simple function to clean the pdf's text
def clean_text(t:str): return t.replace("-\n", "").replace("\n", "")

# extract text from the pdf, store as dict in list and return
def extract_pdf_text(pdf_path:str):
    doc = pymupdf.open(pdf_path)
    pages = []

    for i, p in enumerate(doc):
        p:pymupdf.Page = p
        t = p.get_text(flags=0)
        if t.strip():
            t = clean_text(t)
            pages.append(
                {"page": i+1, "text": t}
                )

    doc.close()
    return pages

# chunk the extracted text
def chunk_text(t:str):
    chunks:list[str] = []
    start:int = 0

    while start < len(t):
        end = start + CHUNK_SIZE
        chunk = t[start:end]
        chunks.append(chunk)

        start += CHUNK_SIZE - CHUNK_OVERLAP

    return chunks

# generate embedding for each chunk
def gen_embeddings(chunks:list[str]):
    embeddings = []

    for c in chunks:
        embedding = ollama.embeddings(model=EMBEDDING_MODEL, prompt=c)
        embeddings.append(embedding["embedding"])

    return embeddings

# this just combines all the above into one single streamlined process
def build(pdf_path:str):
    # get the global client object
    global cl

    logger.info(f"Building {pdf_path}")
    pages = extract_pdf_text(pdf_path)

    for p in pages:
        p["chunks"] = chunk_text(p["text"])
        p["embeddings"] = gen_embeddings(p["chunks"])

        logger.info(f"Chunked and embedded page {p['page']}")

    # collection naming convection, is just filename-docs
    fname, _ = os.path.splitext(os.path.basename(pdf_path))
    coll = cl.get_or_create_collection(f"{fname}-docs")

    logger.info("Built vector database")

    chunk_idx = 0

    for p in pages:
        for i in range(len(p["chunks"])):
            uuid_generated = str(uuid.uuid4())
            coll.add(
                ids=[uuid_generated],
                embeddings=[p["embeddings"][i]],
                documents=[p["chunks"][i]],
                metadatas=[{"source": pdf_path, "page": p["page"], "chunk_idx": chunk_idx}]
            )

            chunk_idx+=1

            logger.info(f"Added {uuid_generated} to collection")

    # write the collection to the config
    wtr_config.write_collection(coll.name)

    logger.info(f"Added {coll.count()} items to {coll.name}")

# this part was used in testing, delete later
if __name__ == "__main__":
    build(sys.argv[1])
    #get(sys.argv[1])
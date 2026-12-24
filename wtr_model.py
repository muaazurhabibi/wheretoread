'''
the main frontend of the program
this uses python's ollama api to load the llm
it then uses RAG to get the needed from the vector database based on user's query
then it passes the entire prompt to the llm and generates a response
'''

import ollama
import subprocess
import urllib
import time

import wtr_config
import wtr_data

# its logger
import logging
logging.basicConfig(
    level=wtr_config.CONFIG["app_settings"]["debug_level"],
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# this basically just starts an ollama process
# it also checks whether it successfully started or not
def begin_ollama():
    process = subprocess.Popen(
        ["ollama", "serve"],
        stderr=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL
    )

    url = "http://localhost:11434"
    for _ in range(10):
        try:
            urllib.request.urlopen(url)
            logger.info("Ollama server is running.")
            return process
        except Exception:
            time.sleep(1)

    logger.warn("Ollama failed to create")
    return None

# this retrieves n nearest results from the vector database to be used in the llm prompt
def retrieve(query:str, n:int, coll_name:str):
    cl = wtr_data.cl
    # get the collection
    coll = cl.get_collection(coll_name)

    # query in embedded format
    q_embedded = ollama.embeddings(wtr_data.EMBEDDING_MODEL, query)["embedding"]
    # result of the RAG retrieval
    res = coll.query(query_embeddings=[q_embedded], n_results=n)

    # get the chunks and metadatas
    chunks = res['documents'][0]
    metas = res['metadatas'][0]

    logger.info("Got context from vector database")

    # return it as a list of tuples
    return list(zip(chunks, metas))

# this just uses the above to generate an answer for the user
# pretty self explanatory code
def answer(query:str, n:int, coll_name:str):
    retrievals = retrieve(query, n, coll_name)
    r = []
    for text, meta in retrievals:
        r.append(f"[Source: {meta['source']}, Page: {meta['page']}]\n\n{text}")
    context = "\n\n".join(r)

    prompt = str(wtr_config.CONFIG["models_settings"]["llm_prompt"]).replace("{context}", context).replace("{query}", query)

    logger.info("Thinking...")
    res = ollama.chat(wtr_data.LANGUAGE_MODEL, messages=[{"role": "user", "content": prompt}], keep_alive=-1) # keep_alive=-1 keeps model loaded

    return res.message.content
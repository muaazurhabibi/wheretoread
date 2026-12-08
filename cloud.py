import firebase_admin
from firebase_admin import credentials, firestore, storage

creds = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(creds, {
    "storageBucket": "wheretoread-19cb7.appspot.com"
})

db = firestore.client()
bucket = storage.bucket()


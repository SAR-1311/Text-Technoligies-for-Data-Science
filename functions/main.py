from firebase_functions import https_fn
from firebase_admin import initialize_app

initialize_app()

@https_fn.on_call()
def on_call_example(req: https_fn.CallableRequest) -> https_fn.Response:
    return {"message": "Hello from Firebase!"}

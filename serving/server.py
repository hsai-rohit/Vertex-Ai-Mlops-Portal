"""Prediction server that runs inside a custom model image (Module 4 Method 2).

The portal copies this file into the image next to the user's predictor.py; the portal itself
never imports it. It follows Vertex AI's custom container rules: listen on AIP_HTTP_PORT,
answer AIP_HEALTH_ROUTE and AIP_PREDICT_ROUTE, and download the model files from
AIP_STORAGE_URI. Uses only the standard library and google-cloud-storage.
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import predictor

LOCAL_DOWNLOAD_DIR = "/tmp/artifacts"
BAD_BODY = 'Request body must be JSON like {"instances": [...]}'


def download_artifacts(storage_uri, target_dir):
    """Copies every file under the gs:// folder into target_dir, keeping sub-folders."""
    # Imported here so local testing with LOCAL_ARTIFACTS_DIR works without the library.
    from google.cloud import storage

    bucket_name, _, prefix = storage_uri.removeprefix("gs://").partition("/")
    prefix = prefix.rstrip("/") + "/"
    client = storage.Client()
    for blob in client.list_blobs(bucket_name, prefix=prefix):
        if blob.name.endswith("/"):
            continue  # folder placeholder, no data
        local_path = os.path.join(target_dir, blob.name[len(prefix):])
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        blob.download_to_filename(local_path)
    return target_dir


def find_artifacts_dir():
    """Local folder that holds the model files."""
    if os.environ.get("LOCAL_ARTIFACTS_DIR"):
        return os.environ["LOCAL_ARTIFACTS_DIR"]  # local testing, no GCS
    if os.environ.get("AIP_STORAGE_URI"):
        # Vertex AI only gives the gs:// path; the container must fetch the files itself.
        return download_artifacts(os.environ["AIP_STORAGE_URI"], LOCAL_DOWNLOAD_DIR)
    raise SystemExit("Set AIP_STORAGE_URI (Vertex AI sets it) or LOCAL_ARTIFACTS_DIR (local testing)")


def read_instances(body_bytes):
    """The "instances" list from a Vertex AI prediction request body."""
    try:
        body = json.loads(body_bytes)
    except ValueError:
        raise ValueError(BAD_BODY) from None
    if not isinstance(body, dict) or not isinstance(body.get("instances"), list):
        raise ValueError(BAD_BODY)
    return body["instances"]


class PredictionHandler(BaseHTTPRequestHandler):
    """Answers one HTTP request; http.server needs a class for this."""

    def send_json(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        # Vertex AI calls the health route until it gets 200 before sending predictions.
        if self.path == self.server.health_route:
            self.send_json(200, {"status": "ok"})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != self.server.predict_route:
            self.send_json(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            instances = read_instances(self.rfile.read(length))
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
            return
        try:
            result = predictor.predict(self.server.model, instances)
        except Exception as error:
            # The user's code can fail in any way; report it instead of dropping the connection.
            self.send_json(500, {"error": f"predict failed: {error}"})
            return
        if not isinstance(result, list):
            self.send_json(500, {"error": "predict must return a list"})
            return
        self.send_json(200, {"predictions": result})


def main():
    port = int(os.environ.get("AIP_HTTP_PORT", "8080"))
    health_route = os.environ.get("AIP_HEALTH_ROUTE", "/health")
    predict_route = os.environ.get("AIP_PREDICT_ROUTE", "/predict")
    # Load once at start-up, so a running server always has a loaded model.
    model = predictor.load(find_artifacts_dir())
    server = ThreadingHTTPServer(("0.0.0.0", port), PredictionHandler)
    # Stored on the server object so handlers can reach them without globals.
    server.model = model
    server.health_route = health_route
    server.predict_route = predict_route
    print(f"Serving on port {port}: GET {health_route}, POST {predict_route}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

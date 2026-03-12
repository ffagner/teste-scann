"""
Flask API Server for OMR Scanner
Run with: python app.py
"""

import json
from flask import Flask, request, jsonify, send_from_directory
from omr_processor import process_answer_sheet
import os

app = Flask(__name__, static_folder="../frontend/public")


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "POST, GET, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.after_request
def after_request(response):
    return add_cors_headers(response)


@app.route("/")
def index():
    return send_from_directory("../frontend/public", "index.html")


@app.route("/api/scan", methods=["POST", "OPTIONS"])
def scan():
    """
    POST /api/scan
    Form data:
        - image: file (JPEG/PNG)
        - num_questions: int (default 26)
        - answer_key: JSON string {"1": "A", "2": "B", ...} (optional)
    """
    if request.method == "OPTIONS":
        return jsonify({}), 200

    if "image" not in request.files:
        return jsonify({"success": False, "error": "Nenhuma imagem enviada."}), 400

    image_file = request.files["image"]
    image_bytes = image_file.read()

    num_questions = int(request.form.get("num_questions", 26))

    answer_key = None
    answer_key_raw = request.form.get("answer_key", "")
    if answer_key_raw:
        try:
            raw = json.loads(answer_key_raw)
            answer_key = {int(k): v.upper() for k, v in raw.items()}
        except Exception:
            pass

    result = process_answer_sheet(
        image_bytes=image_bytes,
        num_questions=num_questions,
        answer_key=answer_key,
        generate_debug=True
    )

    return jsonify(result.to_dict())


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "message": "OMR Scanner API running"})


if __name__ == "__main__":
    print("🔍 OMR Scanner API starting on http://localhost:5000")
    app.run(debug=True, host="0.0.0.0", port=5000)

import os
import tempfile
import logging
from flask import Flask, request, jsonify
from flask_cors import CORS  # type: ignore
from werkzeug.exceptions import RequestEntityTooLarge

import db

try:
    from dotenv import load_dotenv
    load_dotenv()  # reads GEMINI_API_KEY from the git-ignored .env file
except ImportError:
    pass

ALLOWED_EXTENSIONS = {"mp3", "wav"}
ALLOWED_LANGUAGES = {"English", "Hindi", "Tamil", "Telugu", "Spanish"}
MAX_UPLOAD_MB = 25

app = Flask(__name__)
# flask rejects anything bigger than this with a 413 before our code runs
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
app.config["DB_PATH"] = os.environ.get("SUMMARIES_DB", "summaries.db")
# allow cors for live server port
CORS(app, resources={r"/*": {"origins": "http://127.0.0.1:5500"}})
logging.basicConfig(level=logging.INFO)


def file_extension(filename):
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def looks_like_audio(header, ext):
    """check the first bytes of the file, not just its name"""
    if ext == "wav":
        return header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    if ext == "mp3":
        # mp3 files start with an ID3 tag or an mpeg frame sync (11 bits set)
        has_id3 = header[:3] == b"ID3"
        has_sync = len(header) > 1 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0
        return has_id3 or has_sync
    return False


def generate_notes(audio_path, language):
    """send the audio to gemini and return markdown notes"""
    from google import genai  # imported here so the tests can run without the sdk

    client = genai.Client()
    audio_upload = client.files.upload(file=audio_path)
    prompt = f"""
    You are an elite university engineering professor and technical translator.
    Analyze this class lecture recording carefully.

    Provide your entire analysis completely written in the {language} language.
    Do not write an English version first—the user wants the final notes natively in {language}.

    Structure your response with these exact points:
    1. Summary of Core Technical Concepts (summarized cleanly in {language}).
    2. Key Terms and Formulas (Keep formulas in mathematical text format, but explain the definitions in {language}).
    """
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[audio_upload, prompt],
        )
        return response.text
    finally:
        # delete the cloud copy even if generation fails
        client.files.delete(name=audio_upload.name)


@app.errorhandler(RequestEntityTooLarge)
def too_large(_error):
    return jsonify({"error": f"File is too large (limit is {MAX_UPLOAD_MB} MB)"}), 413


@app.route("/process_audio", methods=["POST"])
def handle_audio():
    if "audio" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["audio"]
    if file.filename == "":
        return jsonify({"error": "Filename is empty"}), 400

    ext = file_extension(file.filename)
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Only .mp3 and .wav files are allowed"}), 400

    language = request.form.get("language", "Hindi")
    if language not in ALLOWED_LANGUAGES:
        return jsonify({"error": "Unsupported language"}), 400

    header = file.stream.read(12)
    file.stream.seek(0)
    if not looks_like_audio(header, ext):
        return jsonify({"error": "This file is not a valid .mp3 or .wav"}), 400

    # random temp name, so the user's file name never becomes a path on disk
    fd, temp_path = tempfile.mkstemp(suffix="." + ext)
    os.close(fd)
    try:
        file.save(temp_path)
        size_kb = max(1, os.path.getsize(temp_path) // 1024)
        notes = generate_notes(temp_path, language)
        summary_id = db.save_summary(app.config["DB_PATH"], language, ext, size_kb, notes)
        return jsonify({"id": summary_id, "analysis": notes})
    except Exception:
        # full details stay in the server log, the browser only gets a short message
        app.logger.exception("Processing failed")
        return jsonify({"error": "Could not process the lecture. Please try again."}), 500
    finally:
        # the uploaded audio is never kept
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.route("/summaries", methods=["GET"])
def list_summaries():
    return jsonify(db.list_summaries(app.config["DB_PATH"]))


@app.route("/summaries/<int:summary_id>", methods=["GET"])
def get_summary(summary_id):
    summary = db.get_summary(app.config["DB_PATH"], summary_id)
    if summary is None:
        return jsonify({"error": "Summary not found"}), 404
    return jsonify(summary)


@app.route("/summaries/<int:summary_id>", methods=["DELETE"])
def delete_summary(summary_id):
    if not db.delete_summary(app.config["DB_PATH"], summary_id):
        return jsonify({"error": "Summary not found"}), 404
    return "", 204


if __name__ == "__main__":
    # running on port 5001
    app.run(port=5001, debug=True)

import io
import os

import pytest

import audio_server
import db

WAV_START = b"RIFF\x24\x00\x00\x00WAVEfmt "
MP3_START = b"ID3\x03\x00\x00\x00\x00\x00\x00"


@pytest.fixture
def client(tmp_path, monkeypatch):
    audio_server.app.config["DB_PATH"] = str(tmp_path / "test.db")
    audio_server.app.config["TESTING"] = True
    seen = {}

    # stand-in for the gemini call, so tests need no api key or network
    def fake_generate_notes(path, language):
        seen["path"] = path
        seen["existed"] = os.path.exists(path)
        return f"# Notes in {language}"

    monkeypatch.setattr(audio_server, "generate_notes", fake_generate_notes)
    with audio_server.app.test_client() as test_client:
        test_client.seen = seen
        yield test_client


def upload(client, name="lecture.wav", data=WAV_START + b"\x00" * 100, language="Hindi"):
    return client.post(
        "/process_audio",
        data={"audio": (io.BytesIO(data), name), "language": language},
        content_type="multipart/form-data",
    )


def test_rejects_missing_file(client):
    response = client.post("/process_audio", data={"language": "Hindi"},
                           content_type="multipart/form-data")
    assert response.status_code == 400


def test_rejects_wrong_extension(client):
    assert upload(client, name="notes.txt").status_code == 400


def test_rejects_renamed_non_audio_file(client):
    response = upload(client, name="lecture.mp3", data=b"%PDF-1.7 this is not audio")
    assert response.status_code == 400


def test_rejects_unknown_language(client):
    assert upload(client, language="Klingon").status_code == 400


def test_rejects_file_over_size_limit(client):
    audio_server.app.config["MAX_CONTENT_LENGTH"] = 1024
    try:
        response = upload(client, data=WAV_START + b"\x00" * 5000)
        assert response.status_code == 413
    finally:
        audio_server.app.config["MAX_CONTENT_LENGTH"] = audio_server.MAX_UPLOAD_MB * 1024 * 1024


def test_success_saves_notes_and_deletes_upload(client):
    response = upload(client, name="../../etc/lecture.wav")
    assert response.status_code == 200
    body = response.get_json()
    assert body["analysis"] == "# Notes in Hindi"

    # the audio existed while it was processed, under a random name, and is gone now
    assert client.seen["existed"]
    assert "lecture" not in os.path.basename(client.seen["path"])
    assert not os.path.exists(client.seen["path"])

    saved = db.get_summary(audio_server.app.config["DB_PATH"], body["id"])
    assert saved["notes"] == "# Notes in Hindi"
    assert "lecture" not in str(saved)  # the original file name is not stored


def test_list_and_get_summary(client):
    first = upload(client).get_json()["id"]
    second = upload(client, name="talk.mp3", data=MP3_START + b"\x00" * 50,
                    language="Tamil").get_json()["id"]

    items = client.get("/summaries").get_json()
    assert [item["id"] for item in items] == [second, first]  # newest first
    assert "notes" not in items[0]  # the list stays light

    one = client.get(f"/summaries/{second}").get_json()
    assert one["language"] == "Tamil"
    assert one["file_type"] == "mp3"


def test_delete_summary(client):
    summary_id = upload(client).get_json()["id"]
    assert client.delete(f"/summaries/{summary_id}").status_code == 204
    assert client.get(f"/summaries/{summary_id}").status_code == 404
    assert client.delete(f"/summaries/{summary_id}").status_code == 404


def test_processing_error_hides_details(client, monkeypatch):
    def broken(path, language):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(audio_server, "generate_notes", broken)
    response = upload(client)
    assert response.status_code == 500
    assert "secret" not in response.get_data(as_text=True)

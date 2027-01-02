from datetime import datetime, timedelta, timezone

import pytest

import cache_lyrics
from conftest import sign_in
from models import UserLyricsTopic, db

GROQ = "https://api.groq.com/openai/v1/chat/completions"


@pytest.fixture(autouse=True)
def empty_cache():
    cache_lyrics.lyrics_cache.clear()
    cache_lyrics.lyrics_by_track_id.clear()


def groq_says(net, text):
    net.on(GROQ, {"choices": [{"message": {"content": text}}]})


def test_lyrics_come_from_the_service_once(client, net):
    net.on("https://api.lyrics.ovh/v1/Ann/Rain", {"lyrics": " la la \n"})
    query = {"song": "Rain", "artist": "Ann", "track_id": "t1"}
    first, second = (client.get("/get_lyrics", query_string=query).get_json() for _ in range(2))
    assert (first["lyrics"], first["source"]) == ("la la", "Lyrics.ovh")
    assert (second["lyrics"], second["source"]) == ("la la", "cache")
    assert len(net.calls) == 1


def test_missing_lyrics(client, net):
    net.on("https://api.lyrics.ovh/v1/Ann/Rain", {"error": "No lyrics found"}, 404)
    assert client.get("/get_lyrics?song=Rain&artist=Ann").status_code == 404
    assert client.get("/get_lyrics?song=Rain").status_code == 400


def test_topics_are_asked_once_and_remembered(ann, net):
    groq_says(net, "rain, city, memory, extra")
    first, second = (ann.post("/analyze_lyrics", json={"lyrics": "la la"}).get_json() for _ in range(2))
    assert first == {"topics": ["rain", "city", "memory"], "cached": False}
    assert second == {"topics": ["rain", "city", "memory"], "cached": True}
    assert sum(url == GROQ for url, *_ in net.calls) == 1
    assert "la la" in net.calls[-1][2]["json"]["messages"][0]["content"]


def test_topics_of_a_track_whose_lyrics_were_opened(ann, net):
    net.on("https://api.lyrics.ovh/v1/Ann/Rain", {"lyrics": "la la"})
    assert ann.get("/lyrics_topics/t1").status_code == 404
    ann.get("/get_lyrics?song=Rain&artist=Ann&track_id=t1")
    assert ann.get("/lyrics_topics/t1").get_json() == {"topics": [], "cached": False}
    groq_says(net, "rain, city, memory")
    ann.post("/analyze_lyrics", json={"lyrics": "la la"})
    assert ann.get("/lyrics_topics/t1").get_json() == {"topics": ["rain", "city", "memory"], "cached": True}


def test_topics_are_kept_for_each_language(ann, net):
    net.on("https://api.lyrics.ovh/v1/Ann/Rain", {"lyrics": "la la"})
    ann.get("/get_lyrics?song=Rain&artist=Ann&track_id=t1")
    for language, topics, name in (("en", "rain, city, memory", "English"), ("uk", "дощ, місто, пам'ять", "Ukrainian")):
        groq_says(net, topics)
        assert ann.post("/analyze_lyrics", json={"lyrics": "la la", "language": language}).get_json()["topics"] == topics.split(", ")
        assert f"words in {name}," in net.calls[-1][2]["json"]["messages"][0]["content"]
    assert ann.get("/lyrics_topics/t1").get_json()["topics"][0] == "rain"
    assert ann.get("/lyrics_topics/t1?language=uk").get_json()["topics"][0] == "дощ"


def test_ten_new_texts_a_day(ann, user, net):
    groq_says(net, "a, b, c")
    for i in range(10):
        assert ann.post("/analyze_lyrics", json={"lyrics": f"text {i}"}).status_code == 200
    assert ann.post("/analyze_lyrics", json={"lyrics": "one more"}).status_code == 429
    assert ann.post("/analyze_lyrics", json={"lyrics": "text 3"}).get_json()["cached"] is True
    quota = ann.get("/get_lyrics_quota").get_json()
    assert quota["requests_left"] == 0
    assert 86000 < quota["reset_seconds"] <= 86400

    sign_in(ann, net, account_id="acc-bob")  # the limit is for each user
    assert ann.get("/get_lyrics_quota").get_json()["requests_left"] == 10
    assert ann.post("/analyze_lyrics", json={"lyrics": "text of Bob"}).status_code == 200
    sign_in(ann, net)
    assert ann.get("/get_lyrics_quota").get_json()["requests_left"] == 0

    UserLyricsTopic.query.update({"created_at": datetime.now(timezone.utc) - timedelta(days=2)})
    db.session.commit()
    assert ann.get("/get_lyrics_quota").get_json() == {"requests_left": 10, "reset_seconds": 0}


@pytest.mark.parametrize("body, status", [
    ({"error": {"message": "model decommissioned"}}, 404),
    ({"choices": [{"message": {"content": ""}}]}, 200),
])
def test_failed_model_is_an_error_and_not_a_topic(ann, net, body, status):
    net.on(GROQ, body, status)
    answer = ann.post("/analyze_lyrics", json={"lyrics": "la la"})
    assert answer.status_code == 502
    assert "decommissioned" not in answer.text
    assert UserLyricsTopic.query.count() == 0


def test_topics_need_a_session_and_a_text(client, net):
    assert client.post("/analyze_lyrics", json={"lyrics": "la"}).status_code == 400
    sign_in(client, net)
    assert client.post("/analyze_lyrics", json={}).status_code == 400

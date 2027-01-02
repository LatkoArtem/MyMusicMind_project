"""The published demo has no server: every address that the interface asks for must be in the exported file."""
import json

import demo
from export_demo import collect, pack


def test_exported_answers_are_the_answers_of_the_server(client, net, monkeypatch):
    monkeypatch.setattr(demo, "ENABLED", True)
    answers = collect(client)
    assert net.calls == []

    saved = answers["get"]
    album = demo.ref("Paper Weather")
    assert saved[f"/analyze_album/{album}"]["consistency_score"] == client.get(f"/analyze_album/{album}").get_json()["consistency_score"]
    assert saved["/profile"]["demo"] is True
    assert set(answers["topics"]) == {demo.ref(song) for song in demo.VERSES}
    assert len(answers["recommendations"]) == 3 and all(one["tracks"] for one in answers["recommendations"].values())

    # whatever recommendations and similar artists lead to has a page of its own
    for one in answers["recommendations"].values():
        assert all(f"/artists/{artist['id']}" in saved for artist in one["artists"])
        assert all(f"/api/track/{track['id']}" in saved for track in one["tracks"])
        assert all(f"/track_sound/{track['id']}" in saved for track in one["tracks"])
    latest = [release for path, release in saved.items() if path.startswith("/artist_latest_release/")]
    assert latest and all(f"/albums/{release['id']}" in saved for release in latest)
    similar = [artist for path, found in saved.items() if path.startswith("/similar_artists/") for artist in found]
    assert similar and all(f"/artists/{artist['id']}" in saved for artist in similar)

    packed = json.loads(pack(answers))
    assert len(packed["covers"]) == len(set(packed["covers"])) > 10
    assert "data:image" not in json.dumps(packed["get"])

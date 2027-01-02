import assert from "node:assert/strict";
import test from "node:test";
import { answer, unpack } from "./demoServer.js";

const song = { id: "a", name: "Neon Umbrella", artist: "Harbour Static", coverUrl: "cover:0" };
const file = JSON.stringify({
  covers: ["data:image/one"],
  get: { "/profile": { language: "en", viewMode: "grid" }, "/api/ratings": [{ id: 4, spotify_id: "b", scores: [5, 5, 5, 5, 5], total_score: 36 }], "/albums": { items: [] } },
  search: { tracks: [song], albums: [] },
  topics: { a: { en: ["city", "night"], uk: ["місто", "ніч"] } },
  recommendations: { a: { tracks: [song], artists: [] } },
});

const stored = {};
globalThis.localStorage = { getItem: (key) => stored[key] ?? null, setItem: (key, value) => { stored[key] = value; } };
globalThis.fetch = async () => ({ ok: true, text: async () => file });

test("covers are put back", () => assert.equal(unpack(file).search.tracks[0].coverUrl, "data:image/one"));

test("saved answers, search and settings", async () => {
  assert.deepEqual(await answer("/albums"), { items: [] });
  await assert.rejects(answer("/albums/none"), { status: 404 });
  assert.equal((await answer("/api/search?type=track&query=harbour")).tracks[0].name, "Neon Umbrella");
  assert.equal((await answer("/api/search?type=track&query=static%20neon%20umbrela")).tracks.length, 1);
  assert.deepEqual((await answer("/api/search?type=track&query=zzz")).tracks, []);
  await answer("/profile/settings", "POST", { language: "uk" });
  assert.deepEqual(await answer("/profile"), { language: "uk", viewMode: "grid" });
});

test("a rating is added once and can be changed", async () => {
  const { id } = await answer("/api/ratings", "POST", { type: "track", spotify_id: "a", scores: [9, 9, 9, 9, 9], finalScore: 78 });
  await answer(`/api/ratings/${id}`, "PATCH", { scores: [1, 1, 1, 1, 1], totalScore: 6 });
  const list = await answer("/api/ratings");
  assert.deepEqual(list.map((one) => [one.spotify_id, one.total_score]), [["a", 6], ["b", 36]]);
  assert.equal(list[0].coverUrl, "data:image/one");
});

test("topics are remembered, recommendations follow the top track", async () => {
  assert.deepEqual((await answer("/lyrics_topics/a?language=uk")).topics, []);
  assert.deepEqual((await answer("/analyze_lyrics", "POST", { track_id: "a", language: "uk" })).topics, ["місто", "ніч"]);
  assert.deepEqual((await answer("/lyrics_topics/a?language=uk")).topics, ["місто", "ніч"]);
  assert.deepEqual((await answer("/lyrics_topics/a?language=en")).topics, ["city", "night"]);
  assert.equal((await answer("/get_lyrics_quota")).requests_left, 9);
  assert.equal((await answer("/spotify/recommendations", "POST", { topTracks: [{ id: "a" }] })).tracks.length, 1);
});

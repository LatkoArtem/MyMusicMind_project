import assert from "node:assert/strict";
import test from "node:test";
import { answer, unpack } from "./demoServer.js";
import { firstLanguage } from "./storage.js";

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

test("a browser that forbids storage still has the demo, and keeps a rating until the page is closed", async () => {
  const allowed = globalThis.localStorage;
  const no = () => { throw new DOMException("Access is denied", "SecurityError"); };
  Object.defineProperty(globalThis, "localStorage", { get: no, configurable: true });
  try {
    assert.deepEqual(await answer("/profile"), { language: "en", viewMode: "grid" });
    await answer("/api/ratings", "POST", { type: "track", spotify_id: "a", scores: [9, 9, 9, 9, 9], finalScore: 78 });
    assert.equal((await answer("/api/ratings")).length, 2);
  } finally {
    Object.defineProperty(globalThis, "localStorage", { value: allowed, configurable: true, writable: true });
  }
  await answer("/api/ratings", "POST", { type: "track", spotify_id: "a", scores: [8, 8, 8, 8, 8], finalScore: 66 }); // storage works again and takes over
  assert.equal(JSON.parse(stored["mmm.demo.ratings"])[0].total_score, 66);
  delete stored["mmm.demo.ratings"];
});

test("the language of another page at the same address is not taken, and an unknown one is not either", () => {
  Object.defineProperty(globalThis, "navigator", { value: { languages: ["de-DE", "uk-UA", "en-US"] }, configurable: true });
  const first = (values) => { Object.assign(stored, values); const language = firstLanguage(); for (const key in values) delete stored[key]; return language; };
  assert.equal(first({}), "uk");
  assert.equal(first({ language: "en" }), "uk");
  assert.equal(first({ "mmm.language": "en" }), "en");
  for (const odd of ['"en"', "ua", "", "xx"]) assert.equal(first({ "mmm.language": odd }), "uk");
});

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

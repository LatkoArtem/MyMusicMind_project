import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { alike, clock, contrast, cover, day, differences, groups, levels, places, portrait, search, spread, tint, totalScore, valueText } from "./logic.js";

const calm = [0.9, 0.3, 0.2, 0, 0.1, -15, 0.04, 78, 0.2];
const club = [0.1, 0.8, 0.9, 0, 0.1, -5, 0.04, 126, 0.7];

test("every measure lands between 0 and 1", () => {
  assert.deepEqual(levels([0, 0.5, 1, 0, 0, -60, 0, 40, 1]), [0, 0.5, 1, 0, 0, 0, 0, 0, 1]);
  assert.deepEqual(levels([0, 0.5, 1, 0, 0, -15, 0, 90, 1]), [0, 0.5, 1, 0, 0, 0.25, 0, 0.25, 1]); // a quiet and slow sound is low on the chart
  assert.deepEqual(levels([-1, 2, 1, 0, 0, 5, 0, 300, 1]), [0, 1, 1, 0, 0, 1, 0, 1, 1]);
});

test("values are written with their units", () => {
  assert.deepEqual([valueText("energy", 0.456), valueText("loudness", -5.2), valueText("tempo", 125.6)], ["46%", "−5.2 dB", "126 BPM"]);
  assert.deepEqual([valueText("loudness", -5.2, "uk", "дБ"), valueText("tempo", 125.6, "uk", "уд/хв")], ["−5,2 дБ", "126 уд/хв"]);
  assert.equal(clock(125000), "2:05");
  assert.deepEqual(["2024-03-15", "2024-03", "2024", undefined].map((text) => day(text, "en")), ["15 March 2024", "March 2024", "2024", ""]);
  assert.match(day("2024-03-15", "uk"), /^15 березня 2024/);
});

test("words for the consistency score", () => {
  assert.deepEqual([1, 0.94, 0.92, 0.88, 0.86].map(alike), ["same", "same", "close", "mixed", "different"]);
});

test("the largest differences come first, small ones are not named", () => {
  assert.deepEqual(differences(calm, club).slice(0, 3), [{ key: "acousticness", more: true }, { key: "energy", more: false }, { key: "danceability", more: false }]);
  assert.deepEqual(differences(club, calm)[0], { key: "acousticness", more: false });
  assert.deepEqual(differences(calm, calm), []);
  assert.deepEqual(spread([{ features: calm }, { features: club }]), ["acousticness", "energy", "danceability"]);
  assert.deepEqual(spread([{ features: calm }, { features: calm }]), []);
});

test("groups go from the largest and keep the tags of most tracks", () => {
  const track = (cluster, ...tags) => ({ cluster, tags });
  const found = groups([track(0, "Slow"), track(1, "Fast", "Loud"), track(1, "Fast"), track(1, "Fast", "Live")]);
  assert.deepEqual(found.map(({ tracks, tags }) => [tracks.length, tags]), [[3, ["Fast"]], [1, ["Slow"]]]);
});

test("a group is named by a tag that no other group has", () => {
  const track = (cluster, ...tags) => ({ cluster, tags });
  const found = groups([track(0, "Loud", "Fast"), track(0, "Loud", "Fast"), track(1, "Loud", "Slow"), track(2, "Loud")]);
  assert.deepEqual(found.map(({ name }) => name), ["Fast", "Slow", undefined]);
});

test("the map fits its tracks, and no dot covers another", () => {
  const track = (danceability, energy) => ({ features: [0, danceability, energy, 0, 0, 0, 0, 0, 0] });
  const tracks = [track(0.31, 0.22), track(0.31, 0.22), track(0.32, 0.22), track(0.62, 0.71)];
  const { ends, spots } = places(tracks, 0.08);
  assert.deepEqual(ends, [[0.3, 0.7], [0.2, 0.8]]);
  spots.forEach((a, i) => spots.slice(i + 1).forEach((b) => assert.ok(Math.hypot(a[0] - b[0], a[1] - b[1]) > 0.079)));
  for (const part of spots.flat()) assert.ok(part >= 0 && part <= 1);
  assert.ok(spots[3][0] > spots[0][0] + 0.5 && spots[3][1] > spots[0][1] + 0.5); // the places still mean what they did
});

test("search forgives case, commas, the order of words and a typo, and keeps only the best", () => {
  const items = ["Dust, Cataloguing Low Orbit Choir", "Tunnel Harbour Static", "Aunt Vera's Radio Osmo Quarter", "Пісня про ліс"];
  const find = (query) => search(items, query, (item) => item).map((item) => items.indexOf(item));
  assert.deepEqual(["dust cataloguing", "STATIC tunnel", "tunel", "aunt veras", "ліс", "zzz"].map(find), [[0], [1], [1], [2], [3], []]);
  assert.equal(find(" ").length, 4);
});

test("search needs every word and does not take one word for another", () => {
  const items = ["Rooftop Weather Report Osmo Quarter", "Carnival of Small Engines", "Soft Reception", "Neon Umbrella", "Night Bus Frequencies", "Perigee"];
  const find = (query) => search(items, query, (item) => item);
  for (const query of ["Shape of You", "Numb", "The Beatles", "Kitchen Light", "light", "numbrella"]) assert.deepEqual(find(query), [], query);
  assert.deepEqual(find("of"), ["Carnival of Small Engines"]); // a short word is looked for where words begin: not in "Soft" or "Rooftop"
  assert.deepEqual(find("osmo wether"), ["Rooftop Weather Report Osmo Quarter"]);
  assert.deepEqual(find("nigth bus"), ["Night Bus Frequencies"]);
  assert.deepEqual(find("umbrel"), ["Neon Umbrella"]);
});

test("a sound in words, the most telling first", () => {
  assert.deepEqual(portrait(calm), ["calm", "acoustic", "quiet", "sad", "slow"]);
  assert.deepEqual(portrait(club), ["energetic", "loud", "cheerful", "danceable", "fast"]);
  assert.deepEqual(portrait([0.4, 0.5, 0.5, 0.2, 0.1, -10, 0.05, 100, 0.5]), []);
});

test("the top of a page takes the main color of the cover and stays dark enough for white text", () => {
  const paint = (...parts) => new Uint8ClampedArray(parts.flatMap(([count, ...color]) => Array(count).fill([...color, 255]).flat()));
  const covers = {
    red: paint([80, 210, 50, 45], [20, 250, 240, 220]), // a light detail does not change the answer
    dark: paint([90, 12, 8, 40], [10, 255, 255, 255]),
    yellow: paint([100, 255, 225, 40]),
    grey: paint([50, 0, 0, 0], [50, 255, 255, 255]),
  };
  const [red, dark, yellow, grey] = Object.values(covers).map(tint);
  assert.ok(red[0] > 2 * red[1] && red[0] > 2 * red[2]);
  assert.ok(dark[2] > dark[0] && dark[2] > dark[1]);
  assert.ok(yellow[0] > 3 * yellow[2]);
  assert.ok(Math.max(...grey) - Math.min(...grey) < 12);
  for (const color of [red, dark, yellow, grey]) assert.ok(contrast(color, [255, 255, 255]) > 5.5 && contrast(color, [255, 255, 255]) < 8);
});

test("a small cover is enough everywhere but at the top of a page", () => {
  const images = [{ url: "640" }, { url: "300" }, { url: "64" }];
  assert.deepEqual([cover({ images }), cover({ images }, true), cover({ images: [{ url: "one" }] }), cover({ album: { images } }), cover({ images: [] }), cover()], ["300", "640", "one", "300", undefined, undefined]);
});

test("the score of a rating goes from 6 to 90", () => {
  assert.equal(totalScore([1, 1, 1, 1, 1]), 6);
  assert.equal(totalScore([5, 5, 5, 5, 5]), 36);
  assert.equal(totalScore([10, 10, 10, 10, 10]), 90);
});

test("every tag of the server has a name in both languages", () => {
  const server = readFileSync(new URL("../../backend/cluster_tracks.py", import.meta.url), "utf8");
  const tags = [...server.matchAll(/tags\.append\("([^"]+)"\)/g)].map(([, tag]) => tag);
  assert.ok(tags.length > 30);
  for (const language of ["en", "uk"]) {
    const { tags: names } = JSON.parse(readFileSync(new URL(`./locales/${language}/translation.json`, import.meta.url)));
    assert.deepEqual(tags.filter((tag) => !names[tag]), []);
  }
});

test("both languages have the same texts, and a word for every side of a sound", () => {
  const keys = (part, path = "") => Object.entries(part).flatMap(([key, value]) => (typeof value === "object" && !Array.isArray(value) ? keys(value, `${path}${key}.`) : [`${path}${key}`]));
  const [en, uk] = ["en", "uk"].map((language) => JSON.parse(readFileSync(new URL(`./locales/${language}/translation.json`, import.meta.url))));
  const plain = (texts) => [...new Set(keys(texts).map((key) => key.replace(/_(one|few|many|other)$/, "")))].sort();
  assert.deepEqual(plain(en), plain(uk));
  const [quiet, loud] = [[1, 0, 0, 1, 1, -60, 1, 40, 0], [0, 1, 1, 0, 0, 0, 0, 250, 1]];
  for (const word of [...portrait(quiet), ...portrait(loud)]) assert.ok(en.words[word] && uk.words[word], word);
  for (const { key } of differences(quiet, loud)) assert.ok(en.than[key].more && uk.than[key].less, key);
});

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { alike, clock, differences, groups, levels, spread, totalScore, valueText } from "./logic.js";

const calm = [0.9, 0.3, 0.2, 0, 0.1, -15, 0.04, 78, 0.2];
const club = [0.1, 0.8, 0.9, 0, 0.1, -5, 0.04, 126, 0.7];

test("every measure lands between 0 and 1", () => {
  assert.deepEqual(levels([0, 0.5, 1, 0, 0, -60, 0, 40, 1]), [0, 0.5, 1, 0, 0, 0, 0, 0, 1]);
  assert.deepEqual(levels([-1, 2, 1, 0, 0, 5, 0, 300, 1]), [0, 1, 1, 0, 0, 1, 0, 1, 1]);
});

test("values are written with their units", () => {
  assert.deepEqual([valueText("energy", 0.456), valueText("loudness", -5.2), valueText("tempo", 125.6)], ["46%", "−5.2 dB", "126 BPM"]);
  assert.equal(clock(125000), "2:05");
});

test("words for the consistency score", () => {
  assert.deepEqual([1, 0.94, 0.92, 0.88, 0.86].map(alike), ["same", "same", "close", "mixed", "different"]);
});

test("the largest differences come first, small ones are not named", () => {
  assert.deepEqual(differences(calm, club), ["acousticness", "energy", "danceability"]);
  assert.deepEqual(differences(calm, calm), []);
  assert.deepEqual(spread([{ features: calm }, { features: club }]), ["acousticness", "energy", "danceability"]);
  assert.deepEqual(spread([{ features: calm }, { features: calm }]), []);
});

test("groups go from the largest and keep the tags of most tracks", () => {
  const track = (cluster, ...tags) => ({ cluster, tags });
  const found = groups([track(0, "Slow"), track(1, "Fast", "Loud"), track(1, "Fast"), track(1, "Fast", "Live")]);
  assert.deepEqual(found.map(({ tracks, tags }) => [tracks.length, tags]), [[3, ["Fast"]], [1, ["Slow"]]]);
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

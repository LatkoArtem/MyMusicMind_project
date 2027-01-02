// The published demo runs without a server. backend/export_demo.py saves the answers of the real server to demo.json,
// and this file finds them by address. Ratings and settings stay in this browser.
import { search as find } from "./logic.js";
import { remember, remembered } from "./storage.js";

let file;
const answers = () => {
  file ??= fetch("demo.json").then((reply) => {
    if (!reply.ok) throw new Error(`demo.json: ${reply.status}`);
    return reply.text();
  }).then(unpack);
  file.catch(() => { file = null; }); // the next request tries again
  return file;
};

/** Covers repeat hundreds of times, so the file keeps each one once and writes "cover:7" in other places. */
export function unpack(text) {
  const { covers, ...rest } = JSON.parse(text);
  const fill = (part) => {
    for (const key in part) {
      if (typeof part[key] === "object") fill(part[key]);
      else if (typeof part[key] === "string" && part[key].startsWith("cover:")) part[key] = covers[part[key].slice(6)];
    }
    return part;
  };
  return fill(rest);
}

const read = (key, otherwise) => JSON.parse(remembered(`demo.${key}`)) ?? otherwise;
const save = (key, value) => remember(`demo.${key}`, JSON.stringify(value));
const fail = (status, message) => { throw Object.assign(new Error(message), { status }); };
let asked = 0;

export async function answer(path, method = "GET", body = undefined) {
  const { get, search, topics, recommendations } = await answers();
  const [address, query] = path.split("?");

  if (address === "/profile") return { ...get["/profile"], ...read("settings", {}) };
  if (address === "/profile/settings") return save("settings", { ...read("settings", {}), ...body });
  if (address === "/api/search") {
    const asks = new URLSearchParams(query);
    const kind = `${asks.get("type")}s`;
    return { [kind]: find(search[kind], asks.get("query"), (item) => `${item.name} ${item.artist}`).slice(0, 10) };
  }
  if (address.startsWith("/api/ratings")) return ratings(address, method, body, get, search);
  if (address === "/spotify/recommendations") return recommendations[body.topTracks[0]?.id] ?? { tracks: [], artists: [] };
  if (address === "/get_lyrics_quota") return { requests_left: 10 - asked, reset_seconds: 86400 };
  if (address === "/analyze_lyrics") {
    asked += 1;
    save("topics", [...read("topics", []), body.track_id]);
    return { topics: topics[body.track_id][body.language], cached: false };
  }
  if (address.startsWith("/lyrics_topics/")) {
    const id = address.split("/").pop();
    const known = read("topics", []).includes(id);
    return { topics: known ? topics[id][new URLSearchParams(query).get("language")] : [], cached: known };
  }
  return get[path] ?? fail(404, "Not in the demo library");
}

function ratings(address, method, body, get, search) {
  const list = read("ratings", get["/api/ratings"]);
  if (method === "GET") return list;
  if (method === "PATCH") {
    const id = Number(address.split("/").pop());
    save("ratings", list.map((one) => (one.id === id ? { ...one, scores: body.scores, total_score: body.totalScore } : one)));
    return { status: "ok" };
  }
  const { id, ...item } = search[`${body.type}s`].find((one) => one.id === body.spotify_id);
  const next = Math.max(0, ...list.map((one) => one.id)) + 1;
  const fresh = { ...item, id: next, spotify_id: id, type: body.type, scores: body.scores, total_score: body.finalScore };
  save("ratings", [fresh, ...list.filter((one) => one.spotify_id !== id)]);
  return { status: "ok", id: next };
}

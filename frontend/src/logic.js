// Calculations without React. logic.test.js checks them: npm test

// The nine measures in the order the server sends them. low and high are the ends of the scale, the same as on the server.
export const MEASURES = [
  { key: "acousticness", low: 0, high: 1 },
  { key: "danceability", low: 0, high: 1 },
  { key: "energy", low: 0, high: 1 },
  { key: "instrumentalness", low: 0, high: 1 },
  { key: "liveness", low: 0, high: 1 },
  { key: "loudness", low: -60, high: 0 },
  { key: "speechiness", low: 0, high: 1 },
  { key: "tempo", low: 40, high: 250 },
  { key: "valence", low: 0, high: 1 },
];

/** Nine values as numbers from 0 to 1 for the charts. */
export const levels = (values) =>
  MEASURES.map(({ low, high }, i) => Math.min(Math.max((values[i] - low) / (high - low), 0), 1));

export function valueText(key, value) {
  if (key === "tempo") return `${Math.round(value)} BPM`;
  if (key === "loudness") return `${value.toFixed(1).replace("-", "−")} dB`;
  return `${Math.round(value * 100)}%`;
}

/** Words for the consistency score. The scale is narrow, so the limits come from the demo library:
 *  songs of one mood get about 0.95, a random mix of all moods 0.86. */
export const alike = (score) => (score >= 0.94 ? "same" : score >= 0.9 ? "close" : score >= 0.87 ? "mixed" : "different");

const byValue = (numbers) => MEASURES.map(({ key }, i) => [key, numbers[i]]).sort((a, b) => b[1] - a[1]);

/** Measures in which the tracks differ the most, by standard deviation on the 0 to 1 scale. */
export function spread(tracks, least = 0.1) {
  const all = tracks.map((track) => levels(track.features));
  const deviation = MEASURES.map((_, i) => {
    const mean = all.reduce((sum, one) => sum + one[i], 0) / all.length;
    return Math.sqrt(all.reduce((sum, one) => sum + (one[i] - mean) ** 2, 0) / all.length);
  });
  return byValue(deviation).filter(([, value]) => value >= least).slice(0, 3).map(([key]) => key);
}

/** Measures in which two sounds differ the most. */
export function differences(a, b, least = 0.05) {
  const [first, second] = [levels(a), levels(b)];
  return byValue(first.map((value, i) => Math.abs(value - second[i])))
    .filter(([, value]) => value >= least).slice(0, 3).map(([key]) => key);
}

/** Groups from the largest to the smallest, each with up to five tags that more than half of its tracks have. */
export function groups(tracks) {
  const found = new Map();
  tracks.forEach((track) => found.set(track.cluster, [...(found.get(track.cluster) || []), track]));
  return [...found.values()].sort((a, b) => b.length - a.length).map((members) => {
    const tags = new Map();
    members.forEach((track) => track.tags.forEach((tag) => tags.set(tag, (tags.get(tag) || 0) + 1)));
    return { tracks: members, tags: [...tags].filter(([, count]) => count > members.length / 2).slice(0, 5).map(([tag]) => tag) };
  });
}

/** The first four marks are added up, the fifth (atmosphere) multiplies the sum. From 6 to 90. */
export const totalScore = ([rhymes, structure, style, individuality, vibe]) =>
  Math.round((rhymes + structure + style + individuality) * 1.4 * (1 + 0.06747 * (vibe - 1)));

export const clock = (ms) => `${Math.floor(ms / 60000)}:${String(Math.floor((ms % 60000) / 1000)).padStart(2, "0")}`;
export const names = (artists) => (artists || []).map((artist) => artist.name).join(", ");
export const cover = (item) => item?.images?.[0]?.url || item?.album?.images?.[0]?.url;

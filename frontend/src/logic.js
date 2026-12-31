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

/** Measures in which two sounds differ the most, the largest difference first. more: the first sound has a higher value. */
export function differences(a, b, least = 0.05) {
  const [first, second] = [levels(a), levels(b)];
  return byValue(first.map((value, i) => Math.abs(value - second[i])))
    .filter(([, value]) => value >= least)
    .map(([key]) => ({ key, more: first[at(key)] > second[at(key)] }));
}
const at = (name) => MEASURES.findIndex(({ key }) => key === name);

// Words for a sound, the most telling first. The limits are close to those of the tags on the server.
const WORDS = [
  ["calm", "energy", (v) => v <= 0.35], ["energetic", "energy", (v) => v >= 0.6],
  ["acoustic", "acousticness", (v) => v >= 0.6],
  ["loud", "loudness", (v) => v >= -7], ["quiet", "loudness", (v) => v <= -13],
  ["cheerful", "valence", (v) => v >= 0.6], ["sad", "valence", (v) => v <= 0.3],
  ["danceable", "danceability", (v) => v >= 0.6],
  ["fast", "tempo", (v) => v >= 125], ["slow", "tempo", (v) => v <= 85],
  ["instrumental", "instrumentalness", (v) => v >= 0.5],
  ["wordy", "speechiness", (v) => v >= 0.2],
  ["live", "liveness", (v) => v >= 0.6],
];

/** What a sound is like, as keys of the words. Empty when every measure is near the middle. */
export const portrait = (values) => WORDS.filter(([, key, fits]) => fits(values[at(key)])).map(([word]) => word);

/** Groups from the largest to the smallest, each with up to five tags that more than half of its tracks have.
 *  name is the first tag that no other group has. */
export function groups(tracks) {
  const found = new Map();
  tracks.forEach((track) => found.set(track.cluster, [...(found.get(track.cluster) || []), track]));
  const all = [...found.values()].sort((a, b) => b.length - a.length).map((members) => {
    const tags = new Map();
    members.forEach((track) => track.tags.forEach((tag) => tags.set(tag, (tags.get(tag) || 0) + 1)));
    return { tracks: members, tags: [...tags].filter(([, count]) => count > members.length / 2).slice(0, 5).map(([tag]) => tag) };
  });
  return all.map((group) => ({ ...group, name: group.tags.find((tag) => all.every((other) => other === group || !other.tags.includes(tag))) }));
}

const light = (color) => color
  .map((c) => c / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
  .reduce((sum, c, i) => sum + c * [0.2126, 0.7152, 0.0722][i], 0);
export const contrast = (a, b) => (Math.max(light(a), light(b)) + 0.05) / (Math.min(light(a), light(b)) + 0.05);

/** The main color of a cover for the top of its page. pixels: RGBA one after another. Bright and dark covers
 *  come out equally dark, so white text can be read on any of them. A cover without color gives a grey. */
export function tint(pixels) {
  const hues = Array.from({ length: 12 }, () => [0, 0, 0, 0]); // the sums of red, green and blue, and their weight
  for (let i = 0; i < pixels.length; i += 4) {
    const [r, g, b] = pixels.slice(i, i + 3);
    const high = Math.max(r, g, b), width = high - Math.min(r, g, b);
    if (width < 24) continue;
    const hue = (high === r ? (g - b) / width + 6 : high === g ? (b - r) / width + 2 : (r - g) / width + 4) % 6;
    [r, g, b, 1].forEach((part, n) => { hues[Math.floor(hue * 2)][n] += part * width; });
  }
  const [r, g, b, weight] = hues.reduce((best, one) => (one[3] > best[3] ? one : best));
  let color = weight ? [r, g, b].map((part) => part / weight) : [80, 80, 86];
  for (let step = 0; step < 60 && light(color) < 0.1; step += 1) color = color.map((part) => Math.min(part * 1.05 + 1, 255));
  while (light(color) > 0.12) color = color.map((part) => part * 0.96);
  return color.map(Math.round);
}

/** The first four marks are added up, the fifth (atmosphere) multiplies the sum. From 6 to 90. */
export const totalScore = ([rhymes, structure, style, individuality, vibe]) =>
  Math.round((rhymes + structure + style + individuality) * 1.4 * (1 + 0.06747 * (vibe - 1)));

export const clock = (ms) => `${Math.floor(ms / 60000)}:${String(Math.floor((ms % 60000) / 1000)).padStart(2, "0")}`;
export const names = (artists) => (artists || []).map((artist) => artist.name).join(", ");
/** Spotify sends a cover in several sizes, from 640 pixels down. The second one is enough everywhere but at the top of a page. */
export const cover = (item, large) => {
  const images = item?.images?.length ? item.images : item?.album?.images;
  return (large ? images?.[0] : images?.[1] || images?.[0])?.url;
};

export const fetchRecommendations = async (topTracks, topArtists) => {
  const res = await fetch("/spotify/recommendations", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ topTracks, topArtists }),
  });
  if (!res.ok) throw new Error(`The server answered ${res.status}`);
  return res.json();
};

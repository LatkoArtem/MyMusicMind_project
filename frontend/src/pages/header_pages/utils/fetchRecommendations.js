export const fetchRecommendations = async (topTracks, topArtists) => {
  try {
    const limitedTopTracks = (topTracks || []).slice(0, 25).filter((t) => t && t.id);
    const limitedTopArtists = (topArtists || []).slice(0, 10).filter((a) => a && a.id);

    const res = await fetch("/spotify/recommendations", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        topTracks: limitedTopTracks,
        topArtists: limitedTopArtists,
      }),
    });

    if (!res.ok) throw new Error("Failed to fetch recommendations");

    const data = await res.json();

    return {
      tracks: data.tracks || [],
      artists: data.artists || [],
    };
  } catch (err) {
    console.error("Error in fetchRecommendations:", err);
    return { tracks: [], artists: [] };
  }
};

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { fetchRecommendations } from "../utils/fetchRecommendations";
import SpotifyIcon from "../../../icons/SpotifyIcon";
import Picture from "../../../components/Picture";
import SidePanelWrapper from "./SidePanelWrapper";
import { fetchLyrics } from "../../sidebar_pages/utils/fetchLyrics";
import "../styles/RecommendationsButton.css";

const RecommendationsButton = ({ owner, topTracks, topArtists, topsLoading }) => {
  const { t } = useTranslation();
  const [recommendations, setRecommendations] = useState(() => {
    const saved = JSON.parse(localStorage.getItem("recommendations"));
    // one browser may be used by several people, and the demo is a separate user too
    return owner && saved?.owner === owner ? saved : { tracks: [], artists: [] };
  });
  const [loading, setLoading] = useState(false);
  const [problem, setProblem] = useState(null);
  const [selectedTrack, setSelectedTrack] = useState(null);
  const [lyrics, setLyrics] = useState(null);
  const [isLoadingLyrics, setIsLoadingLyrics] = useState(false);

  useEffect(() => {
    if (topsLoading) setProblem(null); // it was about the previous period
  }, [topsLoading]);

  const handleClick = async () => {
    setLoading(true);
    setProblem(null);
    try {
      const data = await fetchRecommendations(topTracks, topArtists);

      const uniqueTracks = Array.from(new Map((data.tracks || []).map((t) => [t.id, t])).values());
      const uniqueArtists = Array.from(new Map((data.artists || []).map((a) => [a.id, a])).values());
      if (!uniqueTracks.length && !uniqueArtists.length) return setProblem("recommendationsNotFound");

      const fresh = { owner, tracks: uniqueTracks, artists: uniqueArtists, updated: new Date().toISOString() };
      setRecommendations(fresh);
      localStorage.setItem("recommendations", JSON.stringify(fresh));
    } catch (err) {
      console.error("Failed to fetch recommendations:", err);
      setProblem("recommendationsFailed");
    } finally {
      setLoading(false);
    }
  };

  const noTops = !topTracks.length && !topArtists.length;
  const message = noTops && !topsLoading ? "recommendationsNoTops" : problem;

  const tracksSection = recommendations.tracks.length > 0 && (
    <section className="trends-section trends-tracks">
      <h4>{t("recommendedTracks")}</h4>
      <ul>
        {recommendations.tracks.map((track, index) => (
          <li
            key={track.id}
            className="track-item"
            onClick={() => {
              setSelectedTrack(track);
              fetchLyrics(track, setLyrics, setIsLoadingLyrics);
            }}
          >
            <span className="track-rank">{index + 1}</span>
            <Picture
              src={track.album?.images?.[0]?.url}
              alt={track.name}
              className="recommendations-track-thumb track-thumb"
            />
            <span className="recommendations-track-name trend-track-name">
              {track.name} – {track.artists.map((a) => a.name).join(", ")}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );

  const artistsSection = recommendations.artists.length > 0 && (
    <section className="trends-section trends-artists">
      <h4>{t("recommendedArtists")}</h4>
      <ul>
        {recommendations.artists.map((artist, index) => (
          <li key={artist.id} className="artist-item">
            <span className="artist-rank">{index + 1}</span>
            <Picture artist src={artist.images?.[0]?.url} alt={artist.name} className="artist-thumb" />
            <div className="artist-info">
              <span className="artist-name">{artist.name}</span>
              {artist.external_urls?.spotify && (
                <a
                  href={artist.external_urls.spotify}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="recommendations-spotify-button spotify-button"
                >
                  <SpotifyIcon />
                  {t("openInSpotify")}
                </a>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );

  return (
    <>
      <div className="recommendations-container">
        <div className="recommendations-header">
          <button className="trends-periods-button" onClick={handleClick} disabled={loading || topsLoading || noTops}>
            {loading ? t("loading-recs") : t("getRecommendations")}
          </button>
          {recommendations.updated && (
            <span className="recommendations-timestamp">
              {t("lastUpdate")}: {new Date(recommendations.updated).toLocaleString()}
            </span>
          )}
        </div>

        <div role="status" style={{ textAlign: "center" }}>{message && t(message)}</div>

        {tracksSection}
        {artistsSection}
      </div>

      {selectedTrack && (
        <SidePanelWrapper
          item={selectedTrack}
          type="track"
          onClose={() => {
            setSelectedTrack(null);
            setLyrics(null);
          }}
          lyrics={lyrics}
          isLoadingLyrics={isLoadingLyrics}
        />
      )}
    </>
  );
};

export default RecommendationsButton;

import { useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { Choice, Page, Picture, Wait } from "../ui/basics";
import SongPanel from "../ui/SongPanel";
import { SongRows } from "./Artist";
import { cover } from "../logic";

const PERIODS = ["short_term", "medium_term", "long_term"];

export default function Trends({ owner }) {
  const { t } = useTranslation();
  const [period, setPeriod] = useState(PERIODS[0]);
  const [open, setOpen] = useState();
  const artists = useGet(`/spotify/top-artists?time_range=${period}&limit=20`);
  const tracks = useGet(`/spotify/top-tracks?time_range=${period}&limit=50`);
  const ready = artists.data && tracks.data;
  const empty = ready && !artists.data.items.length && !tracks.data.items.length;
  return (
    <Page title={t("trends.title")} lead={t("trends.lead")}>
      <Choice label={t("trends.period")} value={period} onChange={setPeriod} options={PERIODS.map((name) => [name, t(`trends.${name}`)])} />
      {empty ? <p className="wait">{t("trends.empty")}</p> : (
        <div className="columns">
          <section><h2>{t("trends.artists")}</h2>{artists.data ? <ArtistRows artists={artists.data.items} numbered /> : <Wait of={artists} />}</section>
          <section><h2>{t("trends.tracks")}</h2>{tracks.data ? <SongRows songs={tracks.data.items} onOpen={setOpen} numbered /> : <Wait of={tracks} />}</section>
        </div>
      )}
      {ready && !empty && <Fresh key={period} owner={owner} topTracks={tracks.data.items.slice(0, 25)} topArtists={artists.data.items.slice(0, 10)} onOpen={setOpen} />}
      {open && <SongPanel track={open} onClose={() => setOpen()} />}
    </Page>
  );
}

const ArtistRows = ({ artists, numbered }) => (
  <ol className="rows">
    {artists.map((artist, i) => (
      <li key={artist.id}>
        <Link to={`/artists/${artist.id}`}>{numbered && <i className="rank">{i + 1}</i>}<Picture src={cover(artist)} artist /><span><b>{artist.name}</b><small>{artist.genres?.join(", ")}</small></span></Link>
      </li>
    ))}
  </ol>
);

function Fresh({ owner, topTracks, topArtists, onOpen }) {
  const { t, i18n } = useTranslation();
  // one browser may be used by several people, and the demo is a separate user too
  const [found, setFound] = useState(() => {
    const saved = JSON.parse(localStorage.getItem("recommendations"));
    return saved?.owner === owner ? saved : undefined;
  });
  const [state, setState] = useState({}); // busy, note, problem

  const look = async () => {
    setState({ busy: true });
    try {
      const { tracks, artists } = await call("/spotify/recommendations", "POST", { topTracks, topArtists });
      if (!tracks.length && !artists.length) return setState({ note: true });
      const fresh = { owner, tracks, artists, updated: new Date().toISOString() };
      localStorage.setItem("recommendations", JSON.stringify(fresh));
      setFound(fresh);
      return setState({});
    } catch (error) {
      return setState({ problem: error });
    }
  };

  return (
    <section className="fresh">
      <h2>{t("trends.recommendations")}</h2>
      <p>{t("trends.recommendationsText")}</p>
      <p className="actions">
        <button className="main" onClick={look} disabled={state.busy}>{t(state.busy ? "trends.getting" : "trends.get")}</button>
        {found && <small>{t("trends.updated", { date: new Date(found.updated).toLocaleString(i18n.language, { dateStyle: "medium", timeStyle: "short" }) })}</small>}
      </p>
      <div role="status">{state.note && <p>{t("trends.none")}</p>}</div>
      {state.problem && <Wait of={{ error: state.problem, retry: look }} />}
      {found && (
        <div className="columns">
          {found.artists.length > 0 && <div><h3>{t("trends.newArtists")}</h3><ArtistRows artists={found.artists} /></div>}
          {found.tracks.length > 0 && <div><h3>{t("trends.newTracks")}</h3><SongRows songs={found.tracks} onOpen={onOpen} /></div>}
        </div>
      )}
    </section>
  );
}

import { useState } from "react";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { Choice, Empty, Page, Shelf, Tile, Wait } from "../ui/basics";
import SongRows from "../ui/SongRows";
import { cover } from "../logic";

const PERIODS = ["short_term", "medium_term", "long_term"];

export default function Trends({ owner }) {
  const { t } = useTranslation();
  const [period, setPeriod] = useState(PERIODS[0]);
  const artists = useGet(`/spotify/top-artists?time_range=${period}&limit=20`);
  const tracks = useGet(`/spotify/top-tracks?time_range=${period}&limit=50`);
  const ready = artists.data && tracks.data;
  const empty = ready && !artists.data.items.length && !tracks.data.items.length;
  return (
    <Page title={t("trends.title")} lead={t("trends.lead")}>
      <Choice label={t("trends.period")} value={period} onChange={setPeriod} options={PERIODS.map((name) => [name, t(`trends.${name}`)])} />
      {empty ? <Empty icon="trends">{t("trends.empty")}</Empty> : (
        <>
          <Shelf title={t("trends.artists")}>
            {artists.error ? <li className="wide"><Wait of={artists} /></li> : !artists.data ? Array.from({ length: 5 }, (_, i) => <li key={i}><i className="cover round bone" /></li>)
              : artists.data.items.map((one, i) => <Tile key={one.id} src={cover(one)} artist name={`${i + 1}. ${one.name}`} under={one.genres?.slice(0, 2).join(", ")} to={`/artists/${one.id}`} />)}
          </Shelf>
          <section>
            <h2>{t("trends.tracks")}</h2>
            <div className="twice">{tracks.data ? <SongRows songs={tracks.data.items} numbered /> : <Wait of={tracks} lines={8} />}</div>
          </section>
        </>
      )}
      {ready && !empty && <Fresh key={period} owner={owner} topTracks={tracks.data.items.slice(0, 25)} topArtists={artists.data.items.slice(0, 10)} />}
    </Page>
  );
}

function Fresh({ owner, topTracks, topArtists }) {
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
      <div className="heading"><h2>{t("trends.recommendations")}</h2><p>{t("trends.recommendationsText")}</p></div>
      <p className="actions">
        <button className="main" onClick={look} disabled={state.busy}>{t(state.busy ? "trends.getting" : "trends.get")}</button>
        {found && <small>{t("trends.updated", { date: new Date(found.updated).toLocaleString(i18n.language, { dateStyle: "medium", timeStyle: "short" }) })}</small>}
      </p>
      <div role="status">{state.note && <p>{t("trends.none")}</p>}</div>
      {state.problem && <Wait of={{ error: state.problem, retry: look }} />}
      {found?.artists.length > 0 && <Shelf title={t("trends.newArtists")}>{found.artists.map((one) => <Tile key={one.id} src={cover(one)} artist name={one.name} under={one.genres?.slice(0, 2).join(", ")} to={`/artists/${one.id}`} />)}</Shelf>}
      {found?.tracks.length > 0 && <section><h2>{t("trends.newTracks")}</h2><div className="twice"><SongRows songs={found.tracks} /></div></section>}
    </section>
  );
}

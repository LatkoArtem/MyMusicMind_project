import { useContext, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { call } from "../api";
import { Empty, Page, Shelf, Tile, Wait } from "../ui/basics";
import { Shared } from "../ui/context";
import SongRows from "../ui/SongRows";
import { cover, names } from "../logic";
import { remember, remembered } from "../storage";
import { useTop } from "./Trends";

/** Music that the listener does not have yet, found from the top of a period. */
export default function New({ owner }) {
  const { t } = useTranslation();
  const { period, artists, tracks, ready, empty, choice } = useTop();
  const broken = [artists, tracks].find((answer) => answer.error);
  return (
    <Page title={t("new.title")} lead={t("new.lead")}>
      <section className="by">
        <h2>{t("new.period")}</h2>
        {choice}
      </section>
      {broken ? <Wait of={broken} /> : empty ? <Empty icon="trends">{t("trends.empty")}</Empty>
        : ready && owner ? <Found key={period} owner={owner} period={period} topTracks={tracks.data.items} topArtists={artists.data.items} /> : <Wait of={{}} lines={8} />}
    </Page>
  );
}

/** What was found stays in this browser, apart for every period. One browser may be used by several people, and the demo is a separate user too. */
function Found({ owner, period, topTracks, topArtists }) {
  const { t, i18n } = useTranslation();
  const { demo } = useContext(Shared);
  const key = `new.${owner}.${period}`;
  const [found, setFound] = useState(() => (demo ? undefined : JSON.parse(remembered(key)) || undefined));
  const [state, setState] = useState({}); // busy, problem

  const look = async () => {
    setState({ busy: true });
    try {
      const { tracks, artists } = await call("/spotify/recommendations", "POST", { topTracks, topArtists });
      const fresh = { tracks, artists, updated: new Date().toISOString() };
      if (tracks.length || artists.length) remember(key, JSON.stringify(fresh));
      setFound(fresh);
      setState({});
    } catch (error) {
      setState({ problem: error });
    }
  };
  // The search takes a minute or two and asks Last.fm and Spotify many times, so it waits for a press. The demo has the answers ready
  useEffect(() => { if (demo) look(); }, []);

  const date = found && new Date(found.updated).toLocaleString(i18n.language, { dateStyle: "medium", timeStyle: "short" });
  return (
    <>
      {!demo && (
        <p className="actions">
          <button className="main" onClick={look} disabled={state.busy}>{t(state.busy ? "new.getting" : found ? "new.again" : "new.get")}</button>
          {found && <small>{t("new.updated", { date })}</small>}
        </p>
      )}
      {state.problem && <Wait of={{ error: state.problem, retry: look }} />}
      {state.busy && !found && <Wait of={{}} lines={8} />}
      {found && !found.tracks.length && !found.artists.length && <Empty icon="search">{t("new.none")}</Empty>}
      {found?.tracks.length > 0 && <section><h2>{t("new.tracks")}</h2><div className="twice"><SongRows songs={found.tracks} under={(song) => `${names(song.artists)} · ${t("new.like", { name: song.because })}`} /></div></section>}
      {found?.artists.length > 0 && <Shelf title={t("new.artists")}>{found.artists.map((one) => <Tile key={one.id} src={cover(one)} artist name={one.name} under={t("new.like", { name: one.because })} to={`/artists/${one.id}`} />)}</Shelf>}
    </>
  );
}

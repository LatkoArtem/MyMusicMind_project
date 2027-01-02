import { useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { Choice, Empty, Page, Shelf, Tile, Wait } from "../ui/basics";
import SongRows from "../ui/SongRows";
import { cover } from "../logic";

const PERIODS = ["short_term", "medium_term", "long_term"];

/** The top artists and tracks of a period. New music is found from the same lists. */
export function useTop() {
  const { t } = useTranslation();
  const [period, setPeriod] = useState(PERIODS[0]);
  const artists = useGet(`/spotify/top-artists?time_range=${period}&limit=20`);
  const tracks = useGet(`/spotify/top-tracks?time_range=${period}&limit=50`);
  const ready = Boolean(artists.data && tracks.data);
  return {
    period, artists, tracks, ready,
    empty: ready && !artists.data.items.length && !tracks.data.items.length,
    choice: <Choice label={t("trends.period")} value={period} onChange={setPeriod} options={PERIODS.map((name) => [name, t(`trends.${name}`)])} />,
  };
}

export default function Trends() {
  const { t } = useTranslation();
  const { artists, tracks, empty, choice } = useTop();
  return (
    <Page title={t("trends.title")} lead={t("trends.lead")}>
      {choice}
      {empty ? <Empty icon="trends">{t("trends.empty")}</Empty> : (
        <>
          <Shelf title={t("trends.artists")}>
            {artists.error ? <li className="wide"><Wait of={artists} /></li> : !artists.data ? Array.from({ length: 5 }, (_, i) => <li key={i}><i className="cover round bone" /></li>)
              : artists.data.items.map((one, i) => <Tile key={one.id} src={cover(one)} artist name={`${i + 1}. ${one.name}`} under={one.genres?.slice(0, 2).join(", ")} to={`/artists/${one.id}`} />)}
          </Shelf>
          <section>
            <div className="heading"><h2>{t("trends.tracks")}</h2><Link to="/new">{t("trends.new")}</Link></div>
            <div className="twice">{tracks.data ? <SongRows songs={tracks.data.items} numbered /> : <Wait of={tracks} lines={8} />}</div>
          </section>
        </>
      )}
    </Page>
  );
}

import { useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { Choice, Empty, Page, Picture, Search, Wait } from "../ui/basics";
import { search } from "../logic";

export default function Ratings() {
  const { t } = useTranslation();
  const ratings = useGet("/api/ratings");
  const [kind, setKind] = useState("all");
  const [best, setBest] = useState(false); // the highest scores first
  const [words, setWords] = useState("");
  const short = t("marks.short", { returnObjects: true });
  const shown = search((ratings.data || []).filter((one) => kind === "all" || one.type === kind), words, (one) => `${one.name} ${one.artist}`)
    .sort((a, b) => (best ? b.total_score - a.total_score : 0)); // the server sends the newest first
  return (
    <Page title={t("ratings.title")} lead={t("ratings.lead")}>
      <div className="tools">
        <Link className="button main" to={`/rate/${kind === "album" ? "album" : "track"}`}>{t("ratings.new")}</Link>
        <Choice label={t("ratings.filter")} value={kind} onChange={setKind} options={["all", "track", "album"].map((name) => [name, t(`ratings.${name}`)])} />
        <button className="chip" aria-pressed={best} onClick={() => setBest(!best)}>{t("ratings.best")}</button>
        <Search value={words} onChange={setWords} label={t("search")} />
      </div>
      {!ratings.data ? <Wait of={ratings} /> : !shown.length ? <Empty icon={words ? "search" : "ratings"}>{t(words ? "nothing" : "ratings.empty")}</Empty> : (
        <ul className="ratings">
          {shown.map((one) => (
            <li key={one.id}>
              <Link to={`/rate/${one.type}/${one.spotify_id}`} title={t("ratings.edit", { name: one.name })}>
                <Picture src={one.coverUrl} />
                <span className="what"><b>{one.name}</b><small>{one.artist} · {t(`rate.${one.type}`)}</small></span>
                <span className="marks">{one.scores.map((mark, i) => <span key={i}><i style={{ "--part": `${mark * 10}%` }} /><b>{mark}</b><small>{short[i]}</small></span>)}</span>
                <span className="total"><b>{one.total_score}</b><small>{t("rate.of")}</small></span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}

import { useContext, useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { Choice, Empty, Page, Picture, Search, Wait } from "../ui/basics";
import { Shared } from "../ui/context";
import Hero from "../ui/Hero";
import { cover, names, totalScore } from "../logic";

export default function Rate() {
  const { kind, id } = useParams();
  if (kind !== "track" && kind !== "album") return <Navigate to="/rate/track" replace />;
  return id ? <Marks kind={kind} id={id} key={id} /> : <Find kind={kind} />;
}

function Find({ kind }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [words, setWords] = useState("");
  const [query, setQuery] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setQuery(words.trim()), 300);
    return () => clearTimeout(timer);
  }, [words]);
  const found = useGet(query && `/api/search?${new URLSearchParams({ type: kind, query })}`);
  const items = found.data?.[`${kind}s`];
  const rows = (list) => (
    <ul className="rows">
      {list.map((item) => <li key={item.id}><Link to={`/rate/${kind}/${item.id}`}><Picture src={item.coverUrl} /><span><b>{item.name}</b><small>{item.artist}</small></span></Link></li>)}
    </ul>
  );
  return (
    <Page className="narrow" title={t("rate.title")} lead={t("rate.start")}>
      <Choice label={t("rate.kind")} value={kind} onChange={(name) => navigate(`/rate/${name}`, { replace: true })} options={["track", "album"].map((name) => [name, t(`rate.${name}`)])} />
      <Search value={words} onChange={setWords} label={t("rate.find")} autoFocus />
      {query && (!items ? <Wait of={found} /> : !items.length ? <Empty icon="search">{t("nothing")}</Empty> : (
        rows(items)
      ))}
      {!query && <Unrated kind={kind} rows={rows} />}
    </Page>
  );
}

/** Before anything is typed: what the listener knows well and has not rated yet. */
function Unrated({ kind, rows }) {
  const { t } = useTranslation();
  const { lists } = useContext(Shared);
  const ratings = useGet("/api/ratings");
  const top = useGet(kind === "track" && "/spotify/top-tracks?time_range=short_term&limit=50");
  const own = kind === "track" ? top : lists.albums;
  if (ratings.error || own.error) return null; // the search works without these rows
  if (!ratings.data || !own.data) return <Wait of={{}} lines={6} />;
  const rated = new Set(ratings.data.map((one) => one.spotify_id));
  const left = own.data.items.filter((item) => !rated.has(item.id)).slice(0, 8);
  return left.length > 0 && <section><h2>{t("rate.unrated")}</h2>{rows(left.map((item) => ({ ...item, artist: names(item.artists), coverUrl: cover(item) })))}</section>;
}

function Marks({ kind, id }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const item = useGet(`/api/${kind}/${id}`);
  const ratings = useGet("/api/ratings");
  const before = ratings.data?.find((one) => one.spotify_id === id);
  const [changed, setChanged] = useState();
  const [state, setState] = useState({}); // busy, problem
  if (!item.data || !ratings.data) return <Page title={t("rate.title")}><Wait of={item.error ? item : ratings} /></Page>;

  const marks = changed || before?.scores || [0, 0, 0, 0, 0]; // 0: no mark yet
  const left = marks.filter((mark) => !mark).length;
  const total = totalScore(marks);
  const save = async (e) => {
    e.preventDefault();
    setState({ busy: true });
    try {
      if (before) await call(`/api/ratings/${before.id}`, "PATCH", { scores: marks, totalScore: total });
      else await call("/api/ratings", "POST", { type: kind, spotify_id: id, scores: marks, finalScore: total });
      navigate("/ratings");
    } catch (error) {
      setState({ problem: error });
    }
  };

  return (
    <div className="page">
      <Hero src={item.data.coverUrl} kind={t(`rate.your.${kind}`)} name={item.data.name}>
        <p className="facts">{item.data.artist}</p>
        {before && <p>{t("rate.again")}</p>}
      </Hero>
      <form className="rate" onSubmit={save}>
        <div className="scales">
          {t("marks.names", { returnObjects: true }).map((name, i) => (
            <label key={name} className={i === 4 ? "mark last" : "mark"}>
              <span>{name}{i === 4 && <small>{t("marks.multiplies")}</small>}</span>
              <b>{marks[i] || "–"}</b>
              <span className="cells">
                {Array.from({ length: 10 }, (_, n) => <i key={n} className={n < marks[i] ? "on" : ""}>{n + 1}</i>)}
                <input type="range" min="0" max="10" value={marks[i]} aria-valuetext={marks[i] ? undefined : t("rate.unset")} onChange={(e) => setChanged(marks.map((mark, n) => (n === i ? Math.max(1, e.target.value) : mark)))} />
              </span>
            </label>
          ))}
        </div>
        <div className="sum">
          <output aria-live="polite"><small>{t("rate.score")}</small><b>{left ? "–" : total}</b><small>{left ? t("rate.left", { count: left }) : t("rate.of")}</small></output>
          <button className="main" disabled={state.busy || left > 0}>{t(before ? "rate.update" : "rate.save")}</button>
          <Link className="button" to="/ratings">{t("rate.back")}</Link>
          {state.problem && <p className="problem" role="alert">{t("rate.failed")}</p>}
        </div>
      </form>
    </div>
  );
}

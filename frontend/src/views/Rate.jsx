import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { Choice, Empty, Page, Picture, Search, Wait } from "../ui/basics";
import Hero from "../ui/Hero";
import { totalScore } from "../logic";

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
  return (
    <Page className="narrow" title={t("rate.title")} lead={t("rate.start")}>
      <Choice label={t("rate.kind")} value={kind} onChange={(name) => navigate(`/rate/${name}`, { replace: true })} options={["track", "album"].map((name) => [name, t(`rate.${name}`)])} />
      <Search value={words} onChange={setWords} label={t("rate.find")} autoFocus />
      {query && (!items ? <Wait of={found} /> : !items.length ? <Empty icon="search">{t("nothing")}</Empty> : (
        <ul className="rows">
          {items.map((item) => <li key={item.id}><Link to={`/rate/${kind}/${item.id}`}><Picture src={item.coverUrl} /><span><b>{item.name}</b><small>{item.artist}</small></span></Link></li>)}
        </ul>
      ))}
    </Page>
  );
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

  const marks = changed || before?.scores || [5, 5, 5, 5, 5];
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
              <b>{marks[i]}</b>
              <span className="cells">
                {Array.from({ length: 10 }, (_, n) => <i key={n} className={n < marks[i] ? "on" : ""}>{n + 1}</i>)}
                <input type="range" min="1" max="10" value={marks[i]} onChange={(e) => setChanged(marks.map((mark, n) => (n === i ? Number(e.target.value) : mark)))} />
              </span>
            </label>
          ))}
        </div>
        <div className="sum">
          <output aria-live="polite"><small>{t("rate.score")}</small><b>{total}</b><small>{t("rate.of")}</small></output>
          <button className="main" disabled={state.busy}>{t(before ? "rate.update" : "rate.save")}</button>
          <Link className="button" to="/ratings">{t("rate.back")}</Link>
          {state.problem && <p className="problem" role="alert">{t("rate.failed")}</p>}
        </div>
      </form>
    </div>
  );
}

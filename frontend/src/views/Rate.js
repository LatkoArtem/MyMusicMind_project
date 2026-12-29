import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { Choice, Icon, Page, Picture, Search, Wait } from "../ui/basics";
import { totalScore } from "../logic";

export default function Rate() {
  const { t } = useTranslation();
  const { kind, id } = useParams();
  if (kind !== "track" && kind !== "album") return <Navigate to="/rate/track" replace />;
  return (
    <Page className="narrow" title={t("rate.title")} back={<Link className="back" to="/ratings"><Icon name="back" />{t("rate.back")}</Link>}>
      {id ? <Marks kind={kind} id={id} key={id} /> : <Find kind={kind} />}
    </Page>
  );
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
    <>
      <Choice label={t("rate.kind")} value={kind} onChange={(name) => navigate(`/rate/${name}`, { replace: true })} options={["track", "album"].map((name) => [name, t(`rate.${name}`)])} />
      <Search value={words} onChange={setWords} label={t("rate.find")} autoFocus />
      {!query ? <p className="wait">{t("rate.start")}</p> : !items ? <Wait of={found} /> : !items.length ? <p className="wait">{t("nothing")}</p> : (
        <ul className="rows">
          {items.map((item) => <li key={item.id}><Link to={`/rate/${kind}/${item.id}`}><Picture src={item.coverUrl} /><span><b>{item.name}</b><small>{item.artist}</small></span></Link></li>)}
        </ul>
      )}
    </>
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
  if (!item.data || !ratings.data) return <Wait of={item.error ? item : ratings} />;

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
    <form className="panel rate" onSubmit={save}>
      <div className="release"><Picture src={item.data.coverUrl} /><span><b>{item.data.name}</b><small>{item.data.artist} · {t(`rate.${kind}`)}</small></span></div>
      {before && <p>{t("rate.again")}</p>}
      {t("marks.names", { returnObjects: true }).map((name, i) => (
        <label key={name} className={i === 4 ? "mark last" : "mark"}>
          <span>{name}{i === 4 && <small>{t("marks.multiplies")}</small>}</span>
          <input type="range" min="1" max="10" value={marks[i]} style={{ "--part": `${((marks[i] - 1) / 9) * 100}%` }}
            onChange={(e) => setChanged(marks.map((mark, n) => (n === i ? Number(e.target.value) : mark)))} />
          <b>{marks[i]}</b>
        </label>
      ))}
      <div className="sum">
        <output aria-live="polite"><small>{t("rate.score")}</small><b>{total}</b><small>{t("rate.of")}</small></output>
        <button className="main" disabled={state.busy}>{t(before ? "rate.update" : "rate.save")}</button>
      </div>
      {state.problem && <p className="problem" role="alert">{t("rate.failed")}</p>}
    </form>
  );
}

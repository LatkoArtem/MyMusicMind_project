import { useContext, useState } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Empty, Page, Picture, Wait, useTitle } from "../ui/basics";
import { Shared } from "../ui/context";
import { useTint } from "../ui/Hero";
import PickDialog from "../ui/PickDialog";
import Radar from "../ui/Radar";
import { AboutScore, Alike, Explain, Listening, isAddress, useSound } from "../ui/report";
import TrackMap from "../ui/TrackMap";
import { useWords } from "../ui/words";
import { MEASURES, cover, differences, levels, names } from "../logic";
import { Names } from "./Sound";

/** Two albums or playlists on one chart. The address keeps both: ?a=albums/<id>&b=playlists/<id>. */
export default function Compare() {
  const { t } = useTranslation();
  const [query, setQuery] = useSearchParams();
  const { lists } = useContext(Shared);
  const [picking, setPicking] = useState(); // "a" or "b"
  useTitle(t("compare.title"));

  const ready = lists.albums.data && lists.playlists.data;
  const all = ["albums", "playlists"].flatMap((type) => (lists[type].data?.items || []).map((item) => `${type}/${item.id}`));
  const known = ["a", "b"].map((side) => query.get(side)).map((one) => (isAddress(one) ? one : undefined));
  const a = known[0] || (ready && all.find((one) => one !== known[1]));
  const b = known[1] !== a && known[1] || (ready && all.find((one) => one !== a));
  const first = useSound(a), second = useSound(b);
  const broken = [lists.albums, lists.playlists, first.details, second.details].find((answer) => answer.error);
  if (broken) return <Page title={t("compare.title")}><Wait of={broken} /></Page>;
  if (ready && !(a && b)) return <Page title={t("compare.title")}><Empty icon="compare">{t("compare.needTwo")}</Empty></Page>;

  if (a && b && (a !== query.get("a") || b !== query.get("b"))) return <Navigate replace to={`/compare?a=${a}&b=${b}`} />; // the address always names both

  const pick = (address) => {
    setPicking();
    // the same album on both sides says nothing, so the sides change places
    const next = picking === "a" ? { a: address, b: address === b ? a : b } : { a: address === a ? b : a, b: address };
    setQuery(next, { replace: true }); // in place of the entry of the window: Back leads to the former pair
  };
  return (
    <div className="page">
      <Top first={first} second={second} onPick={setPicking} />
      <Result first={first} second={second} />
      {picking && <PickDialog title={t("compare.pick")} without={picking === "a" ? a : b} onPick={pick} onClose={() => setPicking()} />}
    </div>
  );
}

function Top({ first, second, onPick }) {
  const { t } = useTranslation();
  const [a, b] = [useTint(cover(first.item, true)), useTint(cover(second.item, true))];
  return (
    <div className="hero two" style={{ ...(a && { "--tint": `rgb(${a})` }), ...(b && { "--tint-b": `rgb(${b})` }) }}>
      <h1>{t("compare.title")}</h1>
      <div>
        {[[first, "a", "sound-0"], [second, "b", "sound-1"]].map(([sound, side, look]) => (
          <div key={side} className={`side-${side} ${look}`}>
            {sound.item ? <Picture src={cover(sound.item, true)} size="big" /> : <i className="cover big bone" />}
            <div>
              <h2><i className="key" />{sound.item?.name || <i className="bone" />}</h2>
              <p>{sound.item && (sound.type === "albums" ? `${names(sound.item.artists)} · ${sound.item.release_date?.slice(0, 4)}` : t("library.one.playlists"))}</p>
              <button onClick={() => onPick(side)}>{t("compare.change")}<span className="hidden">: {sound.item?.name}</span></button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function Result({ first, second }) {
  const { t } = useTranslation();
  const { versus } = useWords();
  const { song: opened, open } = useContext(Shared);
  const [active, setActive] = useState();
  const both = [first, second];
  const ready = both.every((sound) => sound.report.data && sound.item);
  const [one, two] = ready ? both.map((sound) => ({ name: sound.item.name, values: sound.report.data.feature_vector })) : [];
  const show = (sound) => (id) => {
    const song = sound.songs.get(id);
    const track = sound.report.data.track_features.find((each) => each.track_id === id);
    if (song) open({ track: song, album: sound.type === "albums" ? sound.item : song.album, features: track.features, tags: track.tags, around: { name: sound.item.name, values: sound.report.data.feature_vector } });
  };
  return (
    <>
      <section className="overview">
        <Radar sounds={ready ? [one.values, two.values] : []} active={active} setActive={setActive} label={ready ? t("sound.chartTwo", { name: one.name, other: two.name }) : t("compare.title")} />
        {!ready ? <Listening of={both} /> : (
          <div className="words">
            <h2 className="big">{versus(one, two)}</h2>
            <div className="both">
              {both.map((sound, n) => <Alike key={n} report={sound.report.data} look={`sound-${n}`} name={sound.item.name} />)}
              <AboutScore of={both.map((sound) => [sound.item.name, sound.report.data])} />
            </div>
          </div>
        )}
      </section>
      {ready && (
        <>
          <section>
            <div className="heading"><h2>{t("compare.measures")}</h2><p>{t("compare.order")}</p></div>
            <Pairs one={one} two={two} active={active} setActive={setActive} />
            <Explain measure={active} />
          </section>
          <section>
            <div className="heading"><h2>{t("groups.both")}</h2></div>
            <div className="groups">
              <TrackMap chosen={opened?.track?.id} onChoose={(track) => show(both.find((sound) => sound.report.data.track_features.includes(track)))(track.track_id)}
                points={both.flatMap((sound, n) => sound.report.data.track_features.map((track) => ({ track, look: `sound-${n}`, text: n + 1 })))} />
              <div>
                {both.map((sound, n) => (
                  <div key={n} className={`group sound-${n}`}>
                    <h3><i>{n + 1}</i>{sound.item.name}<small>{t("tracksCount", { count: sound.report.data.track_features.length })}</small></h3>
                    <Names tracks={sound.report.data.track_features} chosen={opened?.track?.id} show={show(sound)} />
                  </div>
                ))}
              </div>
            </div>
          </section>
        </>
      )}
    </>
  );
}

/** Each measure as two bars that go apart from the middle. */
function Pairs({ one, two, active, setActive }) {
  const { t } = useTranslation();
  const { value } = useWords();
  const [a, b] = [levels(one.values), levels(two.values)];
  const order = [...new Set([...differences(one.values, two.values).map(({ key }) => key), ...MEASURES.map(({ key }) => key)])];
  return (
    <ul className="pairs" onPointerLeave={() => setActive()}>
      {order.map((key) => {
        const i = MEASURES.findIndex((measure) => measure.key === key);
        return (
          <li key={key}>
            <button className={active === key ? "active" : ""} aria-expanded={active === key} onClick={() => setActive(key)} onPointerEnter={() => setActive(key)} onFocus={() => setActive(key)}>
              <b>{value(key, one.values[i])}</b>
              <span className="line sound-0"><i style={{ width: `${a[i] * 100}%` }} /></span>
              <span className="what">{t(`measure.${key}.name`)}</span>
              <span className="line sound-1"><i style={{ width: `${b[i] * 100}%` }} /></span>
              <b>{value(key, two.values[i])}</b>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

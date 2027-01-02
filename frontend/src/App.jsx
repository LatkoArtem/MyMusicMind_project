import { Suspense, lazy, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { DEMO, call, useGet } from "./api";
import { speak } from "./i18n";
import { Choice, Icon, Page, Picture, Wait } from "./ui/basics";
import { Shared, useMedia } from "./ui/context";
import Own from "./ui/Own";
import Radar from "./ui/Radar";
import { cover } from "./logic";
import { remember, remembered } from "./storage";
import Sound from "./views/Sound";
import logo from "./images/logo.webp";

const About = lazy(() => import("./views/About"));
const Artist = lazy(() => import("./views/Artist"));
const Compare = lazy(() => import("./views/Compare"));
const Library = lazy(() => import("./views/Library"));
const New = lazy(() => import("./views/New"));
const Podcast = lazy(() => import("./views/Podcast"));
const Rate = lazy(() => import("./views/Rate"));
const Ratings = lazy(() => import("./views/Ratings"));
const SongPanel = lazy(() => import("./ui/SongPanel"));
const Trends = lazy(() => import("./views/Trends"));

const MENU = [["sound", "/"], ["compare", "/compare"], ["new", "/new"], ["trends", "/trends"], ["ratings", "/ratings"]];
const BACK = { dark: "#08080a", light: "#e9e9ed" }; // --back from style.css for the bars of a phone

export default function App() {
  const { t, i18n } = useTranslation();
  const [profile, setProfile] = useState(); // undefined: not known yet, null: nobody is signed in
  const [problem, setProblem] = useState(); // the profile did not come, and not because nobody is signed in
  const [song, setSong] = useState(); // the track or the episode in the panel on the right, see SongPanel
  const [title, setTitle] = useState();
  const [scrolled, setScrolled] = useState(false);
  const pane = useRef(), edge = useRef(), pressed = useRef();
  const wide = useMedia("(min-width: 1200px)"), slim = useMedia("(max-width: 1100px)"), phone = useMedia("(max-width: 700px)");
  const { pathname, search } = useLocation();
  const signInError = new URLSearchParams(search).get("error");
  const albums = useGet(profile && "/albums"), playlists = useGet(profile && "/playlists"), podcasts = useGet(profile && "/podcasts");
  const demo = profile?.demo;
  const shared = useMemo(() => ({ lists: { albums, playlists, podcasts }, demo, song, open: setSong, setTitle }), [albums, playlists, podcasts, demo, song]);
  const ready = profile !== undefined;

  const start = useCallback(() => {
    setProblem();
    call("/profile").then(async (data) => {
      // a new person has not chosen a language yet, and the page follows the browser
      if (data.language) await choose(data.language);
      setProfile(data);
    }, (error) => (error.status === 401 ? setProfile(null) : setProblem(error)));
  }, []);
  useEffect(start, [start]);

  // The panel changes the width of the page, and the lines above wrap anew. What was pressed stays at its place on the screen
  const mark = (part) => { pressed.current = part && { part, top: part.getBoundingClientRect().top }; };
  const hold = useCallback(() => {
    const { part, top } = pressed.current || {};
    if (part?.isConnected) pane.current.scrollTop += part.getBoundingClientRect().top - top;
  }, []);
  useLayoutEffect(() => { if (!song) hold(); }, [song, hold]);
  const close = useCallback(() => { mark(pressed.current?.part); setSong(); }, []);

  useEffect(() => {
    mark();
    setSong();
    pane.current?.scrollTo(0, 0); // on a wide screen the page scrolls inside its panel, on a phone the window does
    window.scrollTo(0, 0);
  }, [pathname]);

  // the bar shows the name of the page after the large one has gone up
  useEffect(() => {
    if (!edge.current) return undefined;
    const watcher = new IntersectionObserver(([entry]) => setScrolled(!entry.isIntersecting && entry.boundingClientRect.top < 0));
    watcher.observe(edge.current);
    return () => watcher.disconnect();
  }, [ready]);

  const change = (language) => {
    choose(language);
    if (profile) call("/profile/settings", "POST", { language }).catch(() => {}); // the page is already in the new language
  };
  const logout = () => call("/logout", "POST").finally(() => { window.location.href = "/"; });

  return (
    <Shared.Provider value={shared}>
      <a className="skip" href="#content" onClick={(e) => { e.preventDefault(); document.getElementById("content").focus(); }}>{t("nav.skip")}</a>
      <div className="shell">
        {profile !== null && (
          <div className="left">
            <div className="block menu">
              <Link to="/" className="logo"><i style={{ maskImage: `url(${logo})` }} /><span>MyMusicMind</span></Link>
              <nav aria-label={t("nav.main")}>
                {MENU.map(([name, to]) => (
                  <NavLink key={name} to={to} end={to === "/"} className={({ isActive }) => (isActive || inside(name, pathname) ? "active" : "")}>
                    <Icon name={name} /><span>{t(slim ? [`nav.${name}Short`, `nav.${name}`] : `nav.${name}`)}</span>
                  </NavLink>
                ))}
              </nav>
            </div>
            {!phone && !problem && <Own />}
          </div>
        )}
        <div className="pane" ref={pane} onClickCapture={(e) => mark(e.target)}>
          <header>
            {(ready || problem) && (
              <>
                {profile !== null ? <Link to="/library" className="pill phone"><Icon name="library" />{t("library.title")}</Link>
                  : <Link to="/" className="logo"><i style={{ maskImage: `url(${logo})` }} /><span>MyMusicMind</span></Link>}
                <b className={`where${scrolled ? " shown" : ""}`} aria-hidden="true">{title}</b>
                {profile?.demo && <Link to="/about" className="pill demo">{t("demo.tag")}</Link>}
                <div className="switch" role="group" aria-label={t("nav.language")}>
                  {["en", "uk"].map((language) => (
                    <button key={language} aria-pressed={i18n.language === language} onClick={() => change(language)}>{language.toUpperCase()}</button>
                  ))}
                </div>
                <Account profile={profile} logout={logout} key={pathname} />
              </>
            )}
          </header>
          <i className="edge" ref={edge} />
          <main id="content" tabIndex="-1">
            {(profile?.demo || (DEMO && !ready && !problem)) && <Link to="/about" className="phone">{t("demo.tag")}</Link>}
            {signInError && <p className="problem" role="alert">{t([`signInError.${signInError}`, "signInError.other"])}</p>}
            <Suspense fallback={<div className="page"><Wait of={{}} /></div>}>
              {problem ? <Page title={t("failedTitle")}><Wait of={{ error: problem, retry: start }} /></Page> : profile !== null || pathname === "/about" ? (
                <Routes>
                  <Route path="/" element={<Sound />} />
                  <Route path="/albums/:id" element={<Sound type="albums" />} />
                  <Route path="/playlists/:id" element={<Sound type="playlists" />} />
                  <Route path="/compare" element={<Compare />} />
                  <Route path="/library" element={<Library profile={profile} setProfile={setProfile} />} />
                  <Route path="/library/:section" element={<Library profile={profile} setProfile={setProfile} />} />
                  <Route path="/artists/:id" element={<Artist />} />
                  <Route path="/podcasts/:id" element={<Podcast />} />
                  <Route path="/new" element={<New key={profile?.id} owner={profile?.id} />} />
                  <Route path="/trends" element={<Trends />} />
                  <Route path="/ratings" element={<Ratings />} />
                  <Route path="/rate/:kind" element={<Rate />} />
                  <Route path="/rate/:kind/:id" element={<Rate />} />
                  <Route path="/about" element={<About demo={profile?.demo} />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              ) : <Welcome />}
            </Suspense>
          </main>
          {ready && <footer>{profile?.demo && <p>{t("demo.note")}</p>}<p>{t("footer")} <Link to="/about">{t("nav.about")}</Link></p></footer>}
        </div>
        {song && <Suspense><SongPanel song={song} modal={!wide} onShown={hold} onClose={close} /></Suspense>}
      </div>
    </Shared.Provider>
  );
}

/** The language of the page, also for the next visit. Without its texts the page keeps the language it has. */
function choose(language) {
  remember("language", language);
  return speak(language).catch(() => {});
}

/** Pages without a place of their own in the menu light up the part they belong to. */
const inside = (name, path) => ({ sound: /^\/(albums|playlists)\//, ratings: /^\/rate\// })[name]?.test(path);

function Welcome() {
  const { t } = useTranslation();
  return (
    <section className="welcome">
      <div>
        <h1>{t("welcome.title")}</h1>
        <p className="lead">{t("welcome.text")}</p>
        <a className="button main" href="/login">{t("nav.login")}</a>
      </div>
      <div aria-hidden="true"><Radar sounds={[]} /></div>
    </section>
  );
}

function Account({ profile, logout }) {
  const { t } = useTranslation();
  const box = useRef();
  const [theme, setTheme] = useState(() => remembered("theme") || "");
  const paint = (name) => {
    setTheme(name);
    remember("theme", name);
    document.documentElement.dataset.theme = name; // on the next visit index.html does this before the first drawing
  };
  useEffect(() => {
    document.querySelectorAll("meta[name=theme-color]").forEach((meta) => { meta.content = BACK[theme || (meta.media.includes("light") ? "light" : "dark")]; });
  }, [theme]);
  return (
    <details className="account" ref={box}
      onKeyDown={(e) => { if (e.key === "Escape") { box.current.open = false; box.current.firstChild.focus(); } }}
      onBlur={(e) => { if (!box.current.contains(e.relatedTarget)) box.current.open = false; }}>
      <summary aria-label={t(profile ? "nav.account" : "nav.settings")}><Picture src={cover(profile)} artist /></summary>
      <div>
        {profile && <strong>{profile.demo ? t("demo.listener") : profile.display_name}</strong>}
        {profile && <Link to="/library">{t("library.title")}</Link>}
        <Link to="/about">{t("nav.about")}</Link>
        <p>{t("nav.theme")}</p>
        <Choice label={t("nav.theme")} value={theme} onChange={paint} options={["", "light", "dark"].map((name) => [name, t(`theme.${name || "system"}`)])} />
        {profile && !profile.demo && <button onClick={logout}>{t("nav.logout")}</button>}
      </div>
    </details>
  );
}

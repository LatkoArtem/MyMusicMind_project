import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "./api";
import { speak } from "./i18n";
import { Icon, Picture, Wait } from "./ui/basics";
import { Shared, useMedia } from "./ui/context";
import Own from "./ui/Own";
import Radar from "./ui/Radar";
import { cover } from "./logic";
import Sound from "./views/Sound";
import logo from "./images/logo.webp";

const About = lazy(() => import("./views/About"));
const Artist = lazy(() => import("./views/Artist"));
const Compare = lazy(() => import("./views/Compare"));
const Library = lazy(() => import("./views/Library"));
const Podcast = lazy(() => import("./views/Podcast"));
const Rate = lazy(() => import("./views/Rate"));
const Ratings = lazy(() => import("./views/Ratings"));
const SongPanel = lazy(() => import("./ui/SongPanel"));
const Trends = lazy(() => import("./views/Trends"));

const MENU = [["sound", "/"], ["compare", "/compare"], ["trends", "/trends"], ["ratings", "/ratings"]];

export default function App() {
  const { t, i18n } = useTranslation();
  const [profile, setProfile] = useState(); // undefined: not known yet, null: nobody is signed in
  const [song, setSong] = useState(); // the track in the panel on the right, see SongPanel
  const [title, setTitle] = useState();
  const [scrolled, setScrolled] = useState(false);
  const pane = useRef(), edge = useRef();
  const wide = useMedia("(min-width: 1200px)"), phone = useMedia("(max-width: 700px)");
  const { pathname, search } = useLocation();
  const signInError = new URLSearchParams(search).get("error");
  const albums = useGet(profile && "/albums"), playlists = useGet(profile && "/playlists"), podcasts = useGet(profile && "/podcasts");
  const shared = useMemo(() => ({ lists: { albums, playlists, podcasts }, song, open: setSong, setTitle }), [albums, playlists, podcasts, song]);
  const ready = profile !== undefined;

  useEffect(() => {
    call("/profile").then(async (data) => {
      await speak(data.language).catch(() => {}); // without the texts the page stays in English
      setProfile(data);
    }, () => setProfile(null));
  }, []);

  useEffect(() => {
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
    speak(language).catch(() => {});
    if (profile) call("/profile/settings", "POST", { language }).catch(() => {}); // the page is already in the new language
  };
  const logout = () => call("/logout", "POST").finally(() => { window.location.href = "/"; });
  const close = useCallback(() => setSong(), []);

  return (
    <Shared.Provider value={shared}>
      <a className="skip" href="#content" onClick={(e) => { e.preventDefault(); document.getElementById("content").focus(); }}>{t("nav.skip")}</a>
      <div className="shell">
        {(profile || !ready) && (
          <div className="left">
            <div className="block menu">
              <Link to="/" className="logo"><img src={logo} alt="" width="30" height="30" /><span>MyMusicMind</span></Link>
              <nav aria-label={t("nav.main")}>
                {MENU.map(([name, to]) => (
                  <NavLink key={name} to={to} end={to === "/"} className={({ isActive }) => (isActive || inside(name, pathname) ? "active" : "")}>
                    <Icon name={name} /><span>{t(`nav.${name}`)}</span>
                  </NavLink>
                ))}
              </nav>
            </div>
            {!phone && <Own />}
          </div>
        )}
        <div className="pane" ref={pane}>
          <header>
            {ready && (
              <>
                {profile ? <Link to="/library" className="pill phone"><Icon name="library" />{t("library.title")}</Link>
                  : <Link to="/" className="logo"><img src={logo} alt="" width="30" height="30" /><span>MyMusicMind</span></Link>}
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
            {profile?.demo && <Link to="/about" className="phone">{t("demo.tag")}</Link>}
            {signInError && <p className="problem" role="alert">{t([`signInError.${signInError}`, "signInError.other"])}</p>}
            <Suspense fallback={<div className="page"><Wait of={{}} /></div>}>
              {!ready ? <Sound /> : profile || pathname === "/about" ? (
                <Routes>
                  <Route path="/" element={<Sound />} />
                  <Route path="/albums/:id" element={<Sound type="albums" />} />
                  <Route path="/playlists/:id" element={<Sound type="playlists" />} />
                  <Route path="/compare" element={<Compare />} />
                  <Route path="/library" element={<Library profile={profile} setProfile={setProfile} />} />
                  <Route path="/library/:section" element={<Library profile={profile} setProfile={setProfile} />} />
                  <Route path="/artists/:id" element={<Artist />} />
                  <Route path="/podcasts/:id" element={<Podcast />} />
                  <Route path="/trends" element={<Trends owner={profile?.id} />} />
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
        {song && <Suspense><SongPanel song={song} modal={!wide} onClose={close} /></Suspense>}
      </div>
    </Shared.Provider>
  );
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
  if (!profile) return <Link className="account" to="/about" aria-label={t("nav.about")}><Icon name="question" /></Link>;
  return (
    <details className="account" ref={box}
      onKeyDown={(e) => { if (e.key === "Escape") { box.current.open = false; box.current.firstChild.focus(); } }}
      onBlur={(e) => { if (!box.current.contains(e.relatedTarget)) box.current.open = false; }}>
      <summary aria-label={t("nav.account")}><Picture src={cover(profile)} artist /></summary>
      <div>
        <strong>{profile.display_name}</strong>
        <Link to="/library">{t("library.title")}</Link>
        <Link to="/about">{t("nav.about")}</Link>
        {!profile.demo && <button onClick={logout}>{t("nav.logout")}</button>}
      </div>
    </details>
  );
}

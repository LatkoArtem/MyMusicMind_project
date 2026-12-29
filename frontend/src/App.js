import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call } from "./api";
import { Icon, Picture } from "./ui/basics";
import { cover } from "./logic";
import About from "./views/About";
import Artist from "./views/Artist";
import Library from "./views/Library";
import Podcast from "./views/Podcast";
import Rate from "./views/Rate";
import Ratings from "./views/Ratings";
import Sound from "./views/Sound";
import Trends from "./views/Trends";
import logo from "./images/logo.webp";
import brain from "./images/brain.webp";

const MENU = [["sound", "/"], ["library", "/library/albums"], ["trends", "/trends"], ["ratings", "/ratings"]];
const login = () => { window.location.href = "/login"; };

export default function App() {
  const { t, i18n } = useTranslation();
  const [profile, setProfile] = useState(); // undefined: not known yet, null: nobody is signed in
  const { pathname, search } = useLocation();
  const signInError = new URLSearchParams(search).get("error");

  useEffect(() => {
    call("/profile").then((data) => {
      i18n.changeLanguage(data.language);
      setProfile(data);
    }, () => setProfile(null));
  }, [i18n]);

  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);

  const speak = (language) => {
    i18n.changeLanguage(language);
    if (profile) call("/profile/settings", "POST", { language }).catch(() => {}); // the page is already in the new language
  };

  const logout = () => call("/logout", "POST").finally(() => { window.location.href = "/"; });

  if (profile === undefined) return <p className="center" role="status">{t("loading")}</p>;
  return (
    <>
      <a className="skip" href="#content" onClick={(e) => { e.preventDefault(); document.getElementById("content").focus(); }}>{t("nav.skip")}</a>
      <header>
        <Link to="/" className="logo"><img src={logo} alt="" width="34" height="34" />MyMusicMind</Link>
        {profile?.demo && <Link to="/about" className="demo">{t("demo.tag")}</Link>}
        {profile && (
          <nav aria-label={t("nav.main")}>
            {MENU.map(([name, to]) => (
              <NavLink key={name} to={to} end={to === "/"} className={({ isActive }) => (isActive || inside(name, pathname) ? "active" : "")}>
                <Icon name={name} />{t(`nav.${name}`)}
              </NavLink>
            ))}
          </nav>
        )}
        <div className="switch" role="group" aria-label={t("nav.language")}>
          {["en", "uk"].map((language) => (
            <button key={language} aria-pressed={i18n.language === language} onClick={() => speak(language)}>{language.toUpperCase()}</button>
          ))}
        </div>
        <Account profile={profile} logout={logout} key={pathname} />
      </header>
      <main id="content" tabIndex="-1">
        {signInError && <p className="problem" role="alert">{t([`signInError.${signInError}`, "signInError.other"])}</p>}
        {profile || pathname === "/about" ? (
          <Routes>
            <Route path="/" element={<Sound demo={profile?.demo} />} />
            <Route path="/albums/:id" element={<Sound type="albums" demo={profile?.demo} />} />
            <Route path="/playlists/:id" element={<Sound type="playlists" demo={profile?.demo} />} />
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
        ) : (
          <section className="welcome" style={{ backgroundImage: `linear-gradient(90deg, #000 20%, transparent), url(${brain})` }}>
            <h1>{t("welcome.title")}</h1>
            <p className="lead">{t("welcome.text")}</p>
            <button className="main" onClick={login}>{t("nav.login")}</button>
          </section>
        )}
      </main>
      <footer>{profile?.demo && `${t("demo.note")} `}{t("footer")} <Link to="/about">{t("nav.about")}</Link></footer>
    </>
  );
}

/** Pages without a place of their own in the menu light up the part they belong to. */
const inside = (name, path) =>
  ({ sound: /^\/(albums|playlists)\//, library: /^\/(library|artists|podcasts)\//, ratings: /^\/rate\// })[name]?.test(path);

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
        <Link to="/about">{t("nav.about")}</Link>
        {!profile.demo && <button onClick={logout}>{t("nav.logout")}</button>}
      </div>
    </details>
  );
}

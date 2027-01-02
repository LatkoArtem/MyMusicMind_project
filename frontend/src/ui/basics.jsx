import { useContext, useEffect, useId, useLayoutEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { Shared } from "./context";

const PATHS = {
  sound: "M4 10v4M8 6v12M12 3v18M16 7v10M20 10v4",
  compare: "M15.5 12a6 6 0 1 1-12 0 6 6 0 0 1 12 0zM20.5 12a6 6 0 1 1-12 0 6 6 0 0 1 12 0z",
  library: "M4 5v14M9 5v14M14 5.5l5 13",
  new: "M12 3.5l1.9 5.1a2.4 2.4 0 0 0 1.5 1.5l5.1 1.9-5.1 1.9a2.4 2.4 0 0 0-1.5 1.5L12 20.5l-1.9-5.1a2.4 2.4 0 0 0-1.5-1.5L3.5 12l5.1-1.9a2.4 2.4 0 0 0 1.5-1.5z",
  trends: "M4 17l5-6 4 3 7-8M15 6h5v5",
  ratings: "M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9-4.3-4.1 5.9-.8z",
  question: "M9 9a3 3 0 1 1 4.2 2.7c-.8.4-1.2 1-1.2 1.8M12 17h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z",
  search: "M20 20l-4.5-4.5M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0z",
  close: "M6 6l12 12M18 6L6 18",
  grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  list: "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01",
  note: "M9 18V6l10-2v11M9 18a2.5 2.5 0 1 1-2.5-2.5A2.5 2.5 0 0 1 9 18zM19 15a2.5 2.5 0 1 1-2.5-2.5A2.5 2.5 0 0 1 19 15z",
  person: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20a7.5 7.5 0 0 1 15 0",
};

export const Icon = ({ name }) => (
  <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>
);

/** A cover. Its name always stands next to it as text, so it has no alt. Spotify has no picture for some items. */
export const Picture = ({ src, artist = false, size = "" }) => {
  const look = `cover ${size}${artist ? " round" : ""}`;
  return src ? <img className={look} src={src} alt="" decoding="async" loading={size === "huge" ? "eager" : "lazy"} />
    : <span className={look}><Icon name={artist ? "person" : "note"} /></span>;
};

/** Writes the name of the page in the tab and, after scrolling, in the bar above it. */
export function useTitle(title) {
  const { setTitle } = useContext(Shared);
  useEffect(() => {
    document.title = title ? `${title} · MyMusicMind` : "MyMusicMind";
    setTitle(title);
  }, [title, setTitle]);
}

export function Page({ title, lead, children, className = "" }) {
  useTitle(title);
  return (
    <div className={`page ${className}`}>
      <div className="top"><h1>{title}</h1>{lead && <p className="lead">{lead}</p>}</div>
      {children}
    </div>
  );
}

/** What stands in place of data: a mistake with a button, or grey lines while the data is on its way. */
export function Wait({ of: { error, retry }, lines = 4 }) {
  const { t } = useTranslation();
  if (!error) {
    return (
      <div className="wait" role="status">
        <span className="hidden">{t("loading")}</span>
        {Array.from({ length: lines }, (_, i) => <i key={i} className="bone" />)}
      </div>
    );
  }
  if (error.status === 404) return <Empty icon="search" to="/library" link={t("library.title")}>{t("missing")}</Empty>;
  return (
    <div className="problem" role="alert">
      <p>{t("failed")}</p>
      {error.status === 401 ? <a className="button" href="/login">{t("nav.login")}</a> : <button onClick={retry}>{t("retry")}</button>}
    </div>
  );
}

/** A part without data: what it is for and what to do. */
export const Empty = ({ icon = "library", to, link, children }) => (
  <div className="empty"><Icon name={icon} /><p>{children}</p>{to && <Link className="button" to={to}>{link}</Link>}</div>
);

export const Search = ({ value, onChange, label, autoFocus }) => (
  <label className="search">
    <Icon name="search" />
    <input type="search" value={value} onChange={(e) => onChange(e.target.value)} placeholder={label} aria-label={label} autoFocus={autoFocus} />
  </label>
);

/** One choice out of several, as chips in a row. options: [[value, text], …] */
export const Choice = ({ label, options, value, onChange }) => (
  <div className="choice" role="group" aria-label={label}>
    {options.map(([key, text]) => (
      <button key={key} className="chip" aria-pressed={key === value} onClick={() => onChange(key)}>{text}</button>
    ))}
  </div>
);

/** Covers in a row that scrolls sideways. more: the address of the whole list. */
export function Shelf({ title, more, children }) {
  const { t } = useTranslation();
  const id = useId();
  return (
    <section aria-labelledby={id}>
      <div className="heading"><h2 id={id}>{title}</h2>{more && <Link to={more} aria-label={`${t("library.all")}: ${title}`}>{t("library.all")}</Link>}</div>
      <ul className="shelf">{children}</ul>
    </section>
  );
}

/** A cover with a name under it: a link, or a button that opens something. */
export function Tile({ src, artist, name, under, to, onOpen }) {
  const inside = <><Picture src={src} artist={artist} /><span><b>{name}</b>{under && <small>{under}</small>}</span></>;
  return <li>{to ? <Link to={to}>{inside}</Link> : <button onClick={onOpen}>{inside}</button>}</li>;
}

/** A window over the page. Without modal it is a panel beside the page, and the page stays in use.
 *  The Back button closes a window: it has its own entry in the history. A link inside takes the place of that entry (replace). */
export function Dialog({ title, onClose, className = "", modal = true, children }) {
  const { t } = useTranslation();
  const box = useRef(), shown = useRef(), leave = useRef();
  leave.current = onClose;
  useEffect(() => {
    if (!modal) return undefined;
    shown.current = true;
    if (!window.history.state?.dialog) window.history.pushState({ ...window.history.state, dialog: true }, "");
    const back = () => leave.current();
    window.addEventListener("popstate", back);
    return () => {
      shown.current = false;
      window.removeEventListener("popstate", back);
      // a moment later: in development React closes and opens every window once more
      setTimeout(() => { if (!shown.current && window.history.state?.dialog) window.history.back(); });
    };
  }, [modal]);
  useLayoutEffect(() => {
    const dialog = box.current;
    if (modal) dialog.showModal();
    else dialog.show();
    return () => dialog.close(); // gives the focus back to the button that opened it
  }, [modal]);
  return (
    <dialog ref={box} className={className} aria-label={title}
      onCancel={(e) => { e.preventDefault(); onClose(); }}
      onKeyDown={(e) => { if (e.key === "Escape" && !modal) onClose(); }}
      onClick={(e) => { if (modal && e.target === box.current) onClose(); }}>
      <div className="inside">
        <div className="dialog-top"><h2>{title}</h2><button className="plain" onClick={onClose} aria-label={t("close")}><Icon name="close" /></button></div>
        {children}
      </div>
    </dialog>
  );
}

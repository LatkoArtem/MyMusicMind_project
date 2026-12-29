import { useEffect, useLayoutEffect, useRef } from "react";
import { useTranslation } from "react-i18next";

const PATHS = {
  sound: "M4 10v4M8 6v12M12 3v18M16 7v10M20 10v4",
  library: "M4 5v14M9 5v14M14 5.5l5 13",
  trends: "M4 17l5-6 4 3 7-8M15 6h5v5",
  ratings: "M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9-4.3-4.1 5.9-.8z",
  question: "M9 9a3 3 0 1 1 4.2 2.7c-.8.4-1.2 1-1.2 1.8M12 17h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z",
  search: "M20 20l-4.5-4.5M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0z",
  close: "M6 6l12 12M18 6L6 18",
  down: "M6 9l6 6 6-6",
  plus: "M12 5v14M5 12h14",
  back: "M15 5l-7 7 7 7",
  note: "M9 18V6l10-2v11M9 18a2.5 2.5 0 1 1-2.5-2.5A2.5 2.5 0 0 1 9 18zM19 15a2.5 2.5 0 1 1-2.5-2.5A2.5 2.5 0 0 1 19 15z",
  person: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20a7.5 7.5 0 0 1 15 0",
};

export const Icon = ({ name }) => (
  <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>
);

/** A cover. Its name always stands next to it as text, so it has no alt. Spotify has no picture for some items. */
export const Picture = ({ src, artist = false, large = false }) =>
  src ? <img className={`cover${artist ? " round" : ""}${large ? " large" : ""}`} src={src} alt="" loading="lazy" />
    : <span className={`cover${artist ? " round" : ""}${large ? " large" : ""}`}><Icon name={artist ? "person" : "note"} /></span>;

export function Page({ title, lead, back, children, className = "" }) {
  useEffect(() => { document.title = `${title} · MyMusicMind`; }, [title]);
  return (
    <div className={`page ${className}`}>
      {back}
      <div className="top"><h1>{title}</h1>{lead && <p className="lead">{lead}</p>}</div>
      {children}
    </div>
  );
}

/** What stands in place of data: a mistake with a button, or a note that the data is on its way. */
export function Wait({ of: { error, retry }, children }) {
  const { t } = useTranslation();
  if (!error) return <p className="wait" role="status">{children || t("loading")}</p>;
  return (
    <div className="problem" role="alert">
      <p>{t("failed")} {error.message}</p>
      {error.status === 401 ? <a className="button" href="/login">{t("nav.login")}</a> : <button onClick={retry}>{t("retry")}</button>}
    </div>
  );
}

export const Search = ({ value, onChange, label, autoFocus }) => (
  <label className="search">
    <Icon name="search" />
    <input type="search" value={value} onChange={(e) => onChange(e.target.value)} placeholder={label} aria-label={label} autoFocus={autoFocus} />
  </label>
);

/** One choice out of several, as buttons in a row. options: [[value, text], …] */
export const Choice = ({ label, options, value, onChange }) => (
  <div className="choice" role="group" aria-label={label}>
    {options.map(([key, text]) => (
      <button key={key} aria-pressed={key === value} onClick={() => onChange(key)}>{text}</button>
    ))}
  </div>
);

export function Dialog({ title, onClose, className = "", children }) {
  const { t } = useTranslation();
  const box = useRef();
  useLayoutEffect(() => {
    const dialog = box.current;
    dialog.showModal();
    return () => dialog.close(); // gives the focus back to the button that opened it
  }, []);
  return (
    <dialog ref={box} className={className} aria-label={title}
      onCancel={(e) => { e.preventDefault(); onClose(); }}
      onClick={(e) => { if (e.target === box.current) onClose(); }}>
      <div className="inside">
        <div className="dialog-top"><h2>{title}</h2><button className="plain" onClick={onClose} aria-label={t("close")}><Icon name="close" /></button></div>
        {children}
      </div>
    </dialog>
  );
}

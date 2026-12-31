import { useTranslation } from "react-i18next";
import { Page } from "../ui/basics";

const TOOLS = [
  ["React", "https://react.dev"], ["Vite", "https://vite.dev"], ["Flask", "https://flask.palletsprojects.com"], ["scikit-learn", "https://scikit-learn.org"], ["librosa", "https://librosa.org"],
  ["ReccoBeats", "https://reccobeats.com"], ["Spotify", "https://developer.spotify.com/documentation/web-api"], ["Last.fm", "https://www.last.fm/api"], ["lyrics.ovh", "https://lyrics.ovh"], ["Groq", "https://groq.com"],
];
const REPOSITORY = "https://github.com/LatkoArtem/MyMusicMind_project";
const Out = ({ to, children }) => <a href={to} target="_blank" rel="noopener noreferrer">{children}</a>;

export default function About({ demo }) {
  const { t } = useTranslation();
  return (
    <Page className="narrow" title={t("about.title")} lead={t("about.text")}>
      {demo && <p className="note">{t("about.demo")}</p>}
      <section>
        <h2>{t("about.questions")}</h2>
        {t("about.faq", { returnObjects: true }).map(({ q, a }) => <details key={q} className="question"><summary>{q}</summary><p>{a}</p></details>)}
      </section>
      <section>
        <h2>{t("about.built")}</h2>
        <p>{TOOLS.map(([name, to], i) => <span key={name}>{i > 0 && ", "}<Out to={to}>{name}</Out></span>)}.</p>
        <p>{t("about.issue")} <Out to={`${REPOSITORY}/issues`}>{t("about.issueLink")}</Out>.</p>
        <p><Out to={REPOSITORY}>{t("about.code")}</Out> · <Out to="https://www.linkedin.com/in/artem-latko-97414a31b">LinkedIn</Out></p>
      </section>
    </Page>
  );
}

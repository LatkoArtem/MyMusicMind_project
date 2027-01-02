import { useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { Page, Wait } from "../ui/basics";
import Hero from "../ui/Hero";
import { SpotifyLink } from "../ui/SpotifyLink";
import { useWords } from "../ui/words";
import { cover } from "../logic";

export default function Podcast() {
  const { t } = useTranslation();
  const { day } = useWords();
  const { id } = useParams();
  const show = useGet(`/podcasts/${id}`);
  const episodes = useGet(`/podcasts/${id}/episodes`);
  if (show.error) return <Page title={t("library.one.podcasts")}><Wait of={show} /></Page>;
  return (
    <div className="page">
      <Hero src={cover(show.data, true)} kind={t("library.one.podcasts")} name={show.data?.name}>
        {show.data && <><p className="facts">{show.data.publisher}</p><p>{show.data.description}</p><p className="actions"><SpotifyLink item={show.data} /></p></>}
      </Hero>
      <section>
        <h2>{t("podcast.episodes")}</h2>
        {!episodes.data ? <Wait of={episodes} /> : episodes.data.items.filter(Boolean).map((one) => (
          <details key={one.id} className="question"><summary><span>{one.name}</span><small className="date">{day(one.release_date)}</small></summary><p>{one.description}</p><SpotifyLink item={one} /></details>
        ))}
      </section>
    </div>
  );
}

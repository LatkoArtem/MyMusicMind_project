import { Link, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { Icon, Page, Picture, Wait } from "../ui/basics";
import { SpotifyLink } from "../ui/SongPanel";
import { cover } from "../logic";

export default function Podcast() {
  const { t } = useTranslation();
  const { id } = useParams();
  const show = useGet(`/podcasts/${id}`);
  const episodes = useGet(`/podcasts/${id}/episodes`);
  if (!show.data) return <Wait of={show} />;
  return (
    <Page title={show.data.name} lead={show.data.publisher} back={<Link className="back" to="/library/podcasts"><Icon name="back" />{t("podcast.back")}</Link>}>
      <section className="about-artist">
        <Picture src={cover(show.data)} large />
        <div><p className="bio">{show.data.description}</p><p className="actions"><SpotifyLink item={show.data} /></p></div>
      </section>
      <section>
        <h2>{t("podcast.episodes")}</h2>
        {!episodes.data ? <Wait of={episodes} /> : episodes.data.items.filter(Boolean).map((one) => (
          <details key={one.id} className="question"><summary>{one.name}<small className="date">{one.release_date}</small></summary><p>{one.description}</p><SpotifyLink item={one} /></details>
        ))}
      </section>
    </Page>
  );
}

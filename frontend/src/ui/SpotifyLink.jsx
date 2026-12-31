import { useTranslation } from "react-i18next";

export function SpotifyLink({ item }) {
  const { t } = useTranslation();
  const url = item.external_urls?.spotify || item.spotify_url;
  return url ? <a className="button" href={url} target="_blank" rel="noopener noreferrer">{t("spotify")}</a> : null;
}

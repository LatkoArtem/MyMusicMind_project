import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import en from "./locales/en/translation.json";

/** What this browser remembers. A browser that forbids storage gets the usual look. */
export const remembered = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
export const remember = (key, value) => { try { localStorage.setItem(key, value); } catch { /* the choice works until the page is closed */ } };

i18n.on("languageChanged", (language) => { document.documentElement.lang = language; });
i18n.use(initReactI18next).init({
  resources: { en: { translation: en } },
  lng: "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false }, // React escapes by itself
});

/** The language chosen in this browser before, otherwise the first one of the reader's own languages that the app has. */
export const firstLanguage = () => remembered("language") || navigator.languages.map((one) => one.slice(0, 2)).find((one) => one === "en" || one === "uk") || "en";

let wanted = "en";
/** Ukrainian texts load only for those who read them. If another language is chosen meanwhile, the last choice wins. */
export async function speak(language) {
  wanted = language;
  if (language === "uk" && !i18n.hasResourceBundle("uk", "translation")) {
    i18n.addResourceBundle("uk", "translation", (await import("./locales/uk/translation.json")).default);
  }
  if (wanted === language && language !== i18n.language) await i18n.changeLanguage(language);
}

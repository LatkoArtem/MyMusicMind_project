import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import en from "./locales/en/translation.json";

i18n.on("languageChanged", (language) => { document.documentElement.lang = language; });
i18n.use(initReactI18next).init({
  resources: { en: { translation: en } },
  lng: "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false }, // React escapes by itself
});

let wanted = "en";
/** Ukrainian texts load only for those who read them. If another language is chosen meanwhile, the last choice wins. */
export async function speak(language) {
  wanted = language;
  if (language === "uk" && !i18n.hasResourceBundle("uk", "translation")) {
    i18n.addResourceBundle("uk", "translation", (await import("./locales/uk/translation.json")).default);
  }
  if (wanted === language && language !== i18n.language) await i18n.changeLanguage(language);
}

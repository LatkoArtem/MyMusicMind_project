import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import en from "./locales/en/translation.json";
import uk from "./locales/uk/translation.json";

i18n.on("languageChanged", (language) => { document.documentElement.lang = language; });
i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, uk: { translation: uk } },
  lng: "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false }, // React escapes by itself
});

export default i18n;

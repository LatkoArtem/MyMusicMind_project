import { useTranslation } from "react-i18next";
import { differences, portrait } from "../logic";

export const capital = (text) => text && text[0].toUpperCase() + text.slice(1);

/** Sentences about a sound in the language of the page. */
export function useWords() {
  const { t, i18n } = useTranslation();
  const and = new Intl.ListFormat(i18n.language === "en" ? "en-GB" : i18n.language, { type: "conjunction" }); // British English has no comma before "and"
  const list = (words) => and.format(words);
  return {
    list,
    /** "Calm, acoustic and quiet" */
    headline: (values) => capital(list(portrait(values).slice(0, 3).map((word) => t(`words.${word}`)))) || t("words.none"),
    /** "Also sad and slow." or nothing */
    rest: (values) => {
      const words = portrait(values);
      if (!words.length) return t("words.noneText");
      return words.length > 3 ? t("words.also", { list: list(words.slice(3).map((word) => t(`words.${word}`))) }) : "";
    },
    /** "Paper Weather is calmer and quieter than Night Bus Frequencies." */
    versus: (one, two) => {
      const differ = differences(one.values, two.values).slice(0, 3);
      if (!differ.length) return t("compare.same", { name: one.name, other: two.name });
      return t("compare.than", { name: one.name, other: two.name, list: list(differ.map(({ key, more }) => t(`than.${key}.${more ? "more" : "less"}`))) });
    },
  };
}

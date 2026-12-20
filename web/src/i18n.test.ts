import { describe, expect, it } from "vitest";
import { DICTIONARIES } from "./i18n";

describe("i18n dictionaries", () => {
  it("keeps exact key parity between English and Spanish", () => {
    const enKeys = Object.keys(DICTIONARIES.en).sort();
    const esKeys = Object.keys(DICTIONARIES.es).sort();
    expect(esKeys).toEqual(enKeys);
  });

  it("contains zero em dashes in any translation value", () => {
    for (const [locale, dict] of Object.entries(DICTIONARIES)) {
      for (const [key, value] of Object.entries(dict)) {
        expect(value.includes("\u2014"), `${locale}.${key}`).toBe(false);
      }
    }
  });
});

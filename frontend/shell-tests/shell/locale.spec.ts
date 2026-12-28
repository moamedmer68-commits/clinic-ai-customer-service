import { expect, test } from "../fixtures";
import { messages, visitCount } from "../../src/ui/locale/messages";
import { formatFee } from "../../src/ui/locale/format";
import { errors as legacyErrors, text as legacyText } from "../../src/i18n";

test("Arabic has dictionary parity, six plurals and localized currency", () => {
  expect(Object.keys(messages["ar-EG"]).sort()).toEqual(Object.keys(messages["en-EG"]).sort());
  expect(Object.values(messages["ar-EG"]).every((message) => message.length > 0)).toBe(true);
  expect(Object.keys(legacyText.ar).sort()).toEqual(Object.keys(legacyText.en).sort());
  expect(Object.keys(legacyErrors.ar).sort()).toEqual(Object.keys(legacyErrors.en).sort());
  expect(new Set([0, 1, 2, 3, 11, 100].map((count) => visitCount("ar-EG", count))).size).toBe(6);
  expect(formatFee("ar-EG", 45000)).toMatch(/٤٥٠/);
});

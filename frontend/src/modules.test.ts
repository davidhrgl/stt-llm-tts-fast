import { expect, it } from "vitest";
import { moduleFrom } from "./modules";

it("elige el módulo por la dirección y «Voz» por defecto", () => {
  expect(moduleFrom("#clonacion")).toBe("clonacion");
  expect(["", "#voz", "#otra"].map(moduleFrom)).toEqual(["voz", "voz", "voz"]);
});

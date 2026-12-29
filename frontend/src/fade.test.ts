import { expect, it } from "vitest";
import { blurAt, zoneHeight } from "./fade";

it("desenfoca más cuanto más cerca del borde, sin saltos", () => {
  const blurs = Array.from({ length: 41 }, (_, i) => blurAt(i * 5, 200, 1));
  expect(blurs[0]).toBe(5);
  expect(blurs[40]).toBe(0);
  for (let i = 1; i < blurs.length; i++) {
    expect(blurs[i]).toBeLessThanOrEqual(blurs[i - 1]);
    expect(blurs[i - 1] - blurs[i]).toBeLessThan(0.3);
  }
  expect(blurAt(-30, 200, 1)).toBe(5); // a medio salir
  expect(blurAt(0, 200, 0)).toBe(0); // no hay nada más allá: nítido
});

it("la zona no ocupa el panel entero", () => {
  expect(zoneHeight(300)).toBeCloseTo(165);
  expect(zoneHeight(2000)).toBe(340);
});

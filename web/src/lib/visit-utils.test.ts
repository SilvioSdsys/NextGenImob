import { describe, expect, it } from "vitest";
import { visitIsoToDatetimeLocalValue } from "./visit-utils";

describe("visitIsoToDatetimeLocalValue", () => {
  it("formata ISO UTC para datetime-local no fuso local", () => {
    const s = visitIsoToDatetimeLocalValue("2026-04-23T22:18:00.000Z");
    expect(s).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
    expect(s.length).toBe(16);
  });

  it("retorna string vazia para data inválida", () => {
    expect(visitIsoToDatetimeLocalValue("")).toBe("");
    expect(visitIsoToDatetimeLocalValue("não-é-data")).toBe("");
  });
});

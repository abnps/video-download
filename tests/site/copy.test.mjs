import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import vm from "node:vm";

// Vodič „Provjera fajla" (ABNP 6.12.2026): „Kopiraj SHA-256" i „Kopiraj" za početak naredbe.
const source = await readFile(new URL("../../site/assets/site.js", import.meta.url), "utf8");

function page(clipboardWorks, fallbackWorks) {
  const node = () => ({
    handlers: {}, dataset: {}, classList: { add() {}, remove() {}, toggle() {} },
    addEventListener(name, callback) { this.handlers[name] = callback; },
  });
  const code = { textContent: "25ef" };
  const button = {
    ...node(), textContent: "Kopiraj SHA-256", dataset: { copyText: "25ef", copied: "Kopirano ✓" },
    classList: { names: new Set(), add(name) { this.names.add(name); }, remove(name) { this.names.delete(name); } },
    parentElement: { querySelector: (selector) => (selector === "code" ? code : null) },
  };
  const written = [], selected = [];
  const document = {
    documentElement: node(), addEventListener() {}, body: { append() {} },
    execCommand: () => fallbackWorks,
    createElement: () => ({ value: "", style: {}, setAttribute() {}, select() {}, remove() {} }),
    querySelector: (selector) => (selector === "header" ? node() : null),
    querySelectorAll: (selector) => (selector === "button[data-copy-text]" ? [button] : []),
  };
  vm.runInNewContext(source, {
    document, window: {}, scrollY: 0, location: { hash: "" },
    navigator: {
      clipboard: { writeText: async (text) => { if (!clipboardWorks) throw new Error("Denied"); written.push(text); } },
      platform: "Windows", userAgent: "Test",
    },
    getSelection: () => ({ selectAllChildren: (element) => selected.push(element) }),
    matchMedia: () => ({ matches: true }), addEventListener() {}, setTimeout() {}, clearTimeout() {},
  });
  return { button, code, written, selected };
}

test("Kopiraj SHA-256 upiše tačan tekst i tek tada pokaže potvrdu", async () => {
  const { button, written } = page(true, false);
  await button.handlers.click();
  assert.deepEqual(written, ["25ef"]);
  assert.equal(button.textContent, "Kopirano ✓");
  assert.ok(button.classList.names.has("done"));
});

test("rezervni način kopiranja daje istu potvrdu", async () => {
  const { button } = page(false, true);
  await button.handlers.click();
  assert.equal(button.textContent, "Kopirano ✓");
});

test("kad oba načina zakažu, nema potvrde, a SHA-256 ostaje označen za ručno kopiranje", async () => {
  const { button, code, selected } = page(false, false);
  await button.handlers.click();
  assert.equal(button.textContent, "Kopiraj SHA-256");
  assert.deepEqual(selected, [code]);
});

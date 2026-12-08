import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, test } from "vitest";
import { NON_TEXT_PAIRS } from "./pairs.js";

const read = (name) => readFileSync(join(import.meta.dirname, name), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const tokensCss = read("tokens.css");
const dotPlotCss = read("dot-plot.css");

function parseRules(css) {
  return css
    .split("}")
    .filter((chunk) => chunk.includes("{"))
    .map((chunk) => {
      const open = chunk.lastIndexOf("{");
      return { selector: chunk.slice(0, open).trim().replace(/\s+/g, " "), body: chunk.slice(open + 1) };
    });
}

const dotRules = parseRules(dotPlotCss);
const bodyOf = (selector) =>
  dotRules.filter((rule) => rule.selector === selector).map((rule) => rule.body).join(";");
const hasDeclaration = (body, property) => new RegExp(`(^|[;\\s])${property}\\s*:`).test(body);

function tokenValue(name) {
  let value = tokensCss.match(new RegExp(`${name}\\s*:\\s*([^;]+);`))?.[1].trim();
  while (value?.startsWith("var(")) {
    value = tokensCss.match(new RegExp(`${value.slice(4, -1).trim()}\\s*:\\s*([^;]+);`))?.[1].trim();
  }
  return value;
}

describe("dot-plot.css", () => {
  test("dot shapes differ without color", () => {
    const expectations = {
      ".dot": [/border-radius:\s*50%/],
      ".dot-shared": [/background:\s*var\(--dot-shared\)/],
      ".dot-related": [/background:\s*linear-gradient\([^;]*\b50%/, /border-color:\s*var\(--dot-related-border\)/],
      ".dot-missing": [/border:\s*[^;]*\bdashed\s+var\(--dot-missing\)/, /background:\s*var\(--surface\)/],
    };
    for (const [selector, patterns] of Object.entries(expectations)) {
      const body = bodyOf(selector);
      expect(body, `rule ${selector}`).not.toBe("");
      for (const pattern of patterns) expect(body, `${selector} ${pattern}`).toMatch(pattern);
    }
    for (const rule of dotRules) {
      expect(hasDeclaration(rule.body, "transform"), rule.selector).toBe(false);
    }
  });

  test("dot tokens are paired for contrast", () => {
    expect(tokenValue("--dot-shared")).toBe("#8C1D40");
    expect(tokenValue("--dot-related-fill")).toBe("#FFC627");
    expect(tokenValue("--dot-related-border")).toBe("#8C1D40");
    expect(tokenValue("--dot-missing")).toBe("#747474");
    const nonText = NON_TEXT_PAIRS.map((pair) => pair.join("|"));
    for (const foreground of ["--dot-shared", "--dot-related-border", "--dot-missing"]) {
      expect(nonText).toContain(`${foreground}|--surface|3`);
    }
  });
});

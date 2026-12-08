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
// Only the skill header label and the slanted header divider may turn; dots and cells must differ by shape alone.
const SKILL_LABEL = ".dot-plot-skill span";
const SLANTED_DIVIDER = ".dot-plot-skill.group-start::before";
const TURNING_SELECTORS = [SKILL_LABEL, SLANTED_DIVIDER];
const SHAPE_SELECTOR = /\.dot(?![\w-])|\.dot-(shared|related|missing|cell)(?![\w-])|\btd\b/;
const TRANSFORM_PROPERTIES = ["transform", "rotate", "translate", "scale"];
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
    for (const rule of dotRules.filter((rule) => !TURNING_SELECTORS.includes(rule.selector))) {
      for (const property of TRANSFORM_PROPERTIES) {
        expect(hasDeclaration(rule.body, property), `${property} in ${rule.selector}`).toBe(false);
      }
    }
  });

  test("skill header labels are angled at 45 degrees", () => {
    const label = bodyOf(SKILL_LABEL);
    expect(bodyOf(".dot-plot-scroll")).toMatch(/--skill-label-angle:\s*-45deg/);
    expect(label).toMatch(/(^|[;\s])rotate:\s*var\(--skill-label-angle\)/);
    expect(label).toMatch(/text-overflow:\s*ellipsis/);
    expect(label).toMatch(/max-width:\s*var\(--skill-label-max\)/);
    // The reduced-motion reset forces transform: none on every element; rotate survives it.
    expect(hasDeclaration(label, "transform"), "label must not rely on transform").toBe(false);
    const shapeRules = dotRules.filter((rule) => SHAPE_SELECTOR.test(rule.selector));
    expect(shapeRules.map((rule) => rule.selector)).toEqual(
      expect.arrayContaining([".dot", ".dot-shared", ".dot-related", ".dot-missing"]),
    );
    for (const rule of shapeRules) {
      for (const property of TRANSFORM_PROPERTIES) {
        expect(hasDeclaration(rule.body, property), `${property} in ${rule.selector}`).toBe(false);
      }
    }
  });

  test("group dividers slant with the labels in the header and stand upright above them", () => {
    const slant = bodyOf(SLANTED_DIVIDER);
    expect(slant, `rule ${SLANTED_DIVIDER}`).not.toBe("");
    expect(slant).toMatch(/content:\s*""/);
    expect(slant).toMatch(/(^|[;\s])rotate:\s*var\(--skill-label-angle\)/);
    expect(slant).toMatch(/background:\s*var\(--border-strong\)/);
    // Same reduced-motion reason as the labels: transform would be reset to none.
    expect(hasDeclaration(slant, "transform"), "divider must not rely on transform").toBe(false);
    expect(bodyOf(".dot-plot-scroll")).toMatch(/--skill-row-height:\s*calc\(var\(--skill-label-max\)/);
    // At 45 degrees the slant's horizontal run equals the label row height, so the upright part
    // and the group names shift right by that same variable.
    expect(bodyOf(".dot-plot-skill")).toMatch(/(^|[;\s])height:\s*var\(--skill-row-height\)/);
    expect(bodyOf(".dot-plot-group span")).toMatch(/(^|[;\s])left:\s*var\(--skill-row-height\)/);
    expect(bodyOf(".dot-plot-group::before")).toMatch(/(^|[;\s])left:\s*calc\(var\(--skill-row-height\)/);
    // Body cells keep their straight border; header cells draw none of their own.
    expect(bodyOf(".dot-plot tbody .group-start")).toMatch(/border-left:[^;]*var\(--border-strong\)/);
    expect(dotRules.filter((rule) => rule.selector === ".dot-plot .group-start")).toEqual([]);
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

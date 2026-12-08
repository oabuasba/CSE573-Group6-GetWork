import { cleanup, render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import SkillDotPlot from "./SkillDotPlot.jsx";
import candidates from "../fixtures/candidates_plot.json";
import { LEGEND, NO_RATINGS_NOTE, PLOT_HEADING, PLOT_INTRO } from "../skillPlot.js";

const fixture = candidates.match;
const SKILLS = ["CSS", "Git", "Jest", "JavaScript", "React", "TypeScript", "Docker", "Kubernetes", "Storybook"];
const GROUP_STARTS = ["CSS", "JavaScript", "Kubernetes", "Storybook"];
const S = "shared";
const R = "related";
const M = "missing";
const EXPECTED_STATUSES = [
  [S, S, R, S, S, R, M, M, M],
  [R, M, S, S, R, S, S, R, M],
  [S, S, S, S, S, S, S, R, M],
  [R, M, M, R, R, R, M, M, M],
];
const EXPECTED_ROWS = [
  ["1. Priya Nair", "4/9 skills matched, 2 related"],
  ["2. Marcus Webb", "4/9 skills matched, 3 related"],
  ["3. Elena Rossi", "7/9 skills matched, 1 related"],
  ["4. Tomas Novak", "0/9 skills matched, 4 related"],
];

const bodyRows = (container) => [...container.querySelectorAll("tbody tr")];
const dotCells = (row) => [...row.querySelectorAll("td.dot-cell")];

test("rows keep the system ranking", () => {
  const { container } = render(<SkillDotPlot response={fixture} />);
  const rows = bodyRows(container);
  const actual = rows.map((row) => [
    within(row).getByRole("rowheader").textContent,
    row.querySelector(".dot-plot-count").textContent,
  ]);
  expect(actual).toEqual(EXPECTED_ROWS);
  expect(rows.map((row) => row.getAttribute("data-candidate-row"))).toEqual(["r-101", "r-102", "r-103", "r-104"]);
});

test("columns are grouped under difficulty headers", () => {
  const { container } = render(<SkillDotPlot response={fixture} />);
  const [groupRow, skillRow] = container.querySelectorAll("thead tr");
  const groupCells = [...groupRow.querySelectorAll("th[scope=colgroup]")];
  expect(groupCells.map((th) => [th.textContent, th.colSpan])).toEqual([
    ["Easy", 3], ["Medium", 4], ["Hard", 1], ["Unrated", 1],
  ]);
  for (const th of groupCells) expect(th).toHaveClass("group-start");
  const skillHeaders = [...skillRow.querySelectorAll("th.dot-plot-skill")];
  expect(skillHeaders.map((th) => th.textContent)).toEqual(SKILLS);
  const startHeaders = skillHeaders.filter((th) => th.classList.contains("group-start"));
  expect(startHeaders.map((th) => th.textContent)).toEqual(GROUP_STARTS);
});

test("each cell has a shape and a text label", () => {
  const { container } = render(<SkillDotPlot response={fixture} />);
  const rows = bodyRows(container);
  const statuses = rows.map((row) => dotCells(row).map((td) => td.getAttribute("data-status")));
  expect(statuses).toEqual(EXPECTED_STATUSES);
  const labels = { shared: "Shared", related: "Related", missing: "Missing" };
  for (const row of rows) {
    dotCells(row).forEach((td, index) => {
      const status = td.getAttribute("data-status");
      const dot = td.querySelector("span.dot");
      expect(dot).toHaveClass("dot", `dot-${status}`);
      expect(dot).toHaveAttribute("aria-hidden", "true");
      expect(td.querySelector(".sr-only")).toHaveTextContent(labels[status]);
      expect(td.classList.contains("group-start")).toBe(GROUP_STARTS.includes(SKILLS[index]));
    });
  }
});

test("renders nothing outside candidate results", () => {
  const cases = [
    { ...fixture, direction: "resume_to_posting" },
    { ...fixture, matches: [] },
    {
      ...fixture,
      query: { ...fixture.query, skills: [] },
      matches: fixture.matches.map((match) => ({
        ...match,
        evidence: { ...match.evidence, shared: [], related: [], gaps: [] },
      })),
    },
  ];
  for (const response of cases) {
    const { container } = render(<SkillDotPlot response={response} />);
    expect(container).toBeEmptyDOMElement();
    cleanup();
  }
});

test("legend and within-group caveat", () => {
  render(<SkillDotPlot response={fixture} />);
  const heading = screen.getByRole("heading", { level: 3, name: PLOT_HEADING });
  const section = heading.closest("section");
  expect(section).toHaveAttribute("aria-labelledby", heading.id);
  expect(screen.getByText(PLOT_INTRO)).toBeInTheDocument();
  const legend = screen.getByRole("list", { name: "Legend" });
  const items = within(legend).getAllByRole("listitem");
  expect(items.map((li) => li.textContent.trim())).toEqual([LEGEND.shared, LEGEND.related, LEGEND.missing]);
  ["shared", "related", "missing"].forEach((status, index) => {
    const dot = items[index].firstElementChild;
    expect(dot).toHaveClass("dot", `dot-${status}`);
    expect(dot).toHaveAttribute("aria-hidden", "true");
  });
  const region = screen.getByRole("region", { name: "Skill match plot" });
  expect(region).toHaveAttribute("tabindex", "0");
  expect(region.querySelector("table")).not.toBeNull();
  const note = section.querySelector(".dot-plot-note");
  expect(region.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(note).toHaveTextContent("fixture-model");
  expect(note).toHaveTextContent("difficulty_v1");
  expect(note).toHaveTextContent("so levels compare best within a group");
});

test("notes when ratings are missing", () => {
  const { container } = render(<SkillDotPlot response={{ ...fixture, skill_difficulty: null }} />);
  expect(container.querySelector(".dot-plot-note")).toHaveTextContent(NO_RATINGS_NOTE);
  const groups = [...container.querySelectorAll("th[scope=colgroup]")].map((th) => th.textContent);
  expect(groups).toEqual(["Unrated"]);
  const skills = [...container.querySelectorAll("th.dot-plot-skill")].map((th) => th.textContent);
  expect(skills).toEqual(fixture.query.skills.map((item) => item.skill));
});

test("angled skill headers stay text column headers in order", () => {
  const { container } = render(<SkillDotPlot response={fixture} />);
  const skillHeaders = [...container.querySelectorAll("thead tr:nth-child(2) th")];
  expect(skillHeaders.map((th) => th.textContent)).toEqual(SKILLS);
  skillHeaders.forEach((th, index) => {
    expect(th).toHaveAttribute("scope", "col");
    expect(th).toHaveClass("dot-plot-skill");
    expect(th).toHaveAttribute("data-level");
    const label = th.querySelector("span");
    expect(label).toHaveTextContent(SKILLS[index]);
    expect(label).toHaveAttribute("title", SKILLS[index]);
  });
  const columnHeaders = screen.getAllByRole("columnheader").map((th) => th.textContent);
  expect(columnHeaders.slice(-SKILLS.length)).toEqual(SKILLS);
});

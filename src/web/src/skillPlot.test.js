// @vitest-environment node
import { describe, expect, test } from "vitest";
import candidates from "./fixtures/candidates_plot.json";
import {
  NO_RATINGS_NOTE,
  candidateLabel,
  cellStatus,
  columnGroups,
  difficultyNote,
  plotColumns,
  rowSummary,
} from "./skillPlot.js";

const response = candidates.match;
const QUERY_ORDER = ["JavaScript", "React", "CSS", "TypeScript", "Git", "Jest", "Docker", "Kubernetes", "Storybook"];
const WEB = "Web Development";
const BUILD = "Build and Test Automation";
const DEVOPS = "DevOps and CI/CD";

const shared = { status: "shared", via: [], cluster: null };
const missing = { status: "missing", via: [], cluster: null };
const related = (via, cluster) => ({ status: "related", via, cluster });

// The expected plot of the spec, in column order CSS, Git, Jest, JavaScript, React, TypeScript, Docker, Kubernetes, Storybook.
const EXPECTED_ROWS = [
  {
    label: "1. Priya Nair",
    text: "4/9 skills matched, 2 related",
    cells: [shared, shared, related(["Mocha"], BUILD), shared, shared, related(["Vue"], WEB), missing, missing, missing],
  },
  {
    label: "2. Marcus Webb",
    text: "4/9 skills matched, 3 related",
    cells: [
      related(["Angular"], WEB), missing, shared,
      shared, related(["Angular"], WEB), shared, shared,
      related(["Jenkins"], DEVOPS),
      missing,
    ],
  },
  {
    label: "3. Elena Rossi",
    text: "7/9 skills matched, 1 related",
    cells: [shared, shared, shared, shared, shared, shared, shared, related(["Helm"], DEVOPS), missing],
  },
  {
    label: "4. Tomas Novak",
    text: "0/9 skills matched, 4 related",
    cells: [
      related(["HTML", "jQuery"], WEB), missing, missing,
      related(["HTML", "jQuery"], WEB), related(["HTML", "jQuery"], WEB), related(["HTML", "jQuery"], WEB), missing,
      missing,
      missing,
    ],
  },
];

describe("columns", () => {
  test("columns are grouped by difficulty in posting order", () => {
    expect(plotColumns(response)).toEqual([
      { skill: "CSS", level: "easy" },
      { skill: "Git", level: "easy" },
      { skill: "Jest", level: "easy" },
      { skill: "JavaScript", level: "medium" },
      { skill: "React", level: "medium" },
      { skill: "TypeScript", level: "medium" },
      { skill: "Docker", level: "medium" },
      { skill: "Kubernetes", level: "hard" },
      { skill: "Storybook", level: "unrated" },
    ]);
    expect(columnGroups(plotColumns(response))).toEqual([
      { level: "easy", label: "Easy", count: 3 },
      { level: "medium", label: "Medium", count: 4 },
      { level: "hard", label: "Hard", count: 1 },
      { level: "unrated", label: "Unrated", count: 1 },
    ]);
  });

  test("without ratings every column is unrated", () => {
    const columns = plotColumns({ ...response, skill_difficulty: null });
    expect(columns).toEqual(QUERY_ORDER.map((skill) => ({ skill, level: "unrated" })));
    expect(columnGroups(columns)).toEqual([{ level: "unrated", label: "Unrated", count: 9 }]);

    const { skill_difficulty: _omitted, ...snapshot } = response;
    expect(plotColumns(snapshot).map((column) => column.level)).toEqual(QUERY_ORDER.map(() => "unrated"));

    expect(plotColumns({ ...response, matches: [] })).toEqual([]);
    expect(columnGroups([])).toEqual([]);
  });

  test("difficulty note names the model or says ratings are missing", () => {
    const note = difficultyNote(response.skill_difficulty);
    expect(note).toContain("fixture-model");
    expect(note).toContain("difficulty_v1");
    expect(note).toContain("so levels compare best within a group");
    expect(difficultyNote(null)).toBe(NO_RATINGS_NOTE);
    expect(difficultyNote(undefined)).toBe(NO_RATINGS_NOTE);
  });
});

describe("rows", () => {
  const columns = plotColumns(response);

  test("cell status comes from the evidence", () => {
    response.matches.forEach((match, row) => {
      const cells = columns.map((column) => cellStatus(match.evidence, column.skill));
      expect(cells, EXPECTED_ROWS[row].label).toEqual(EXPECTED_ROWS[row].cells);
    });
  });

  test("row summary counts shared and related", () => {
    expect(response.matches.map((match) => rowSummary(match.evidence, columns).text)).toEqual(
      EXPECTED_ROWS.map((row) => row.text),
    );
    expect(rowSummary(response.matches[2].evidence, columns)).toEqual({
      shared: 7,
      related: 1,
      total: 9,
      text: "7/9 skills matched, 1 related",
    });
    expect(rowSummary(response.matches[0].evidence, columns.slice(0, 2)).text).toBe("2/2 skills matched");

    expect(response.matches.map(candidateLabel)).toEqual(EXPECTED_ROWS.map((row) => row.label));
    const unnamed = { ...response.matches[0], rank: 5 };
    delete unnamed.display_name;
    expect(candidateLabel(unnamed)).toBe("5. Unnamed candidate");
    expect(candidateLabel({ ...unnamed, display_name: "  " })).toBe("5. Unnamed candidate");
  });
});

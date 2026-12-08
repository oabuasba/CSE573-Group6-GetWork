// Pure helpers for the skill dot plot on candidate results (skill-dot-plot spec, ADR-43).
import { UNNAMED_CANDIDATE } from "./candidateCopy.js";

export const LEVELS = ["easy", "medium", "hard", "unrated"];
export const LEVEL_LABELS = { easy: "Easy", medium: "Medium", hard: "Hard", unrated: "Unrated" };
export const STATUS_LABELS = { shared: "Shared", related: "Related", missing: "Missing" };
export const LEGEND = {
  shared: "Shared: the resume lists this skill (full match)",
  related: "Related: the resume lists a skill from the same skill group (partial match)",
  missing: "Missing: no shared or related skill",
};
export const PLOT_HEADING = "Why candidates rank where they do";
export const PLOT_INTRO =
  "Each row is a candidate, in the order the system ranked them; rows are not sorted by the number of matched skills. Each column is a skill the posting asks for, grouped by difficulty.";
export const PLOT_CAPTION = "Skills the posting asks for, by candidate";
export const NO_RATINGS_NOTE =
  "Difficulty ratings are not loaded on this server, so every skill is shown as Unrated.";

const UNRATED = "unrated";

// build_evidence keeps the first spelling of each posting skill, so exact strings are safe here.
function evidenceSkills(evidence) {
  const skills = [
    ...evidence.shared.map((item) => item.skill),
    ...evidence.related.flatMap((group) => group.posting_skills),
    ...evidence.gaps.map((item) => item.skill),
  ];
  return [...new Set(skills)];
}

function sortByQueryOrder(skills, querySkills) {
  const position = (skill) => {
    const index = querySkills.indexOf(skill);
    return index === -1 ? querySkills.length : index;
  };
  return [...skills].sort((a, b) => position(a) - position(b));
}

function levelOf(skill, skillDifficulty) {
  const level = skillDifficulty?.ratings?.[skill];
  return LEVELS.includes(level) ? level : UNRATED;
}

export function plotColumns(response) {
  const matches = response?.matches ?? [];
  if (matches.length === 0) return [];
  const querySkills = (response.query?.skills ?? []).map((item) => item.skill);
  const ordered = sortByQueryOrder(evidenceSkills(matches[0].evidence), querySkills);
  const columns = ordered.map((skill) => ({ skill, level: levelOf(skill, response.skill_difficulty) }));
  return LEVELS.flatMap((level) => columns.filter((column) => column.level === level));
}

export function columnGroups(columns) {
  return LEVELS.map((level) => ({
    level,
    label: LEVEL_LABELS[level],
    count: columns.filter((column) => column.level === level).length,
  })).filter((group) => group.count > 0);
}

export function cellStatus(evidence, skill) {
  if (evidence.shared.some((item) => item.skill === skill)) {
    return { status: "shared", via: [], cluster: null };
  }
  const group = evidence.related.find((item) => item.posting_skills.includes(skill));
  if (group) return { status: "related", via: group.resume_skills, cluster: group.cluster };
  return { status: "missing", via: [], cluster: null };
}

export function rowSummary(evidence, columns) {
  const statuses = columns.map((column) => cellStatus(evidence, column.skill).status);
  const shared = statuses.filter((status) => status === "shared").length;
  const related = statuses.filter((status) => status === "related").length;
  const total = columns.length;
  const text = `${shared}/${total} skills matched` + (related > 0 ? `, ${related} related` : "");
  return { shared, related, total, text };
}

export function candidateLabel(match) {
  const hasName = typeof match.display_name === "string" && match.display_name.trim() !== "";
  return `${match.rank}. ${hasName ? match.display_name : UNNAMED_CANDIDATE}`;
}

// skillDifficulty is null on servers without ratings and missing in older session snapshots.
export function difficultyNote(skillDifficulty) {
  if (skillDifficulty == null) return NO_RATINGS_NOTE;
  return `Difficulty levels are estimates by a language model (${skillDifficulty.model}, prompt ${skillDifficulty.prompt_version}). Each skill was rated next to the other skills in its skill group, so levels compare best within a group. Unrated skills are outside the rated skill list.`;
}

import { useId } from "react";
import {
  candidateLabel,
  cellStatus,
  columnGroups,
  difficultyNote,
  LEGEND,
  PLOT_CAPTION,
  PLOT_HEADING,
  PLOT_INTRO,
  plotColumns,
  rowSummary,
  STATUS_LABELS,
} from "../skillPlot.js";
import "../theme/dot-plot.css";

const STATUSES = ["shared", "related", "missing"];

// group-start marks the first column of each difficulty group, so it draws the separator.
function markGroupStarts(columns) {
  return columns.map((column, index) => ({
    ...column,
    groupStart: index === 0 || columns[index - 1].level !== column.level,
  }));
}

const groupStartClass = (isStart) => (isStart ? " group-start" : "");

function Legend() {
  return (
    <ul className="dot-legend" aria-label="Legend">
      {STATUSES.map((status) => (
        <li key={status}>
          <span className={`dot dot-${status}`} aria-hidden="true"></span> {LEGEND[status]}
        </li>
      ))}
    </ul>
  );
}

function PlotHead({ columns, groups }) {
  return (
    <thead>
      <tr>
        <th scope="col" rowSpan={2}>Candidate</th>
        <th scope="col" rowSpan={2}>Skills matched</th>
        {groups.map((group) => (
          <th
            key={group.level}
            scope="colgroup"
            colSpan={group.count}
            className="dot-plot-group group-start"
            data-level={group.level}
          >
            <span>{group.label}</span>
          </th>
        ))}
      </tr>
      <tr>
        {columns.map((column) => (
          <th
            key={column.skill}
            scope="col"
            className={"dot-plot-skill" + groupStartClass(column.groupStart)}
            data-level={column.level}
          >
            <span title={column.skill}>{column.skill}</span>
          </th>
        ))}
      </tr>
    </thead>
  );
}

// One cell per (candidate, skill); cell carries via and cluster for a later hover detail.
function DotCell({ cell, groupStart }) {
  const { status } = cell;
  return (
    <td className={"dot-cell" + groupStartClass(groupStart)} data-status={status}>
      <span className={`dot dot-${status}`} aria-hidden="true"></span>
      <span className="sr-only">{STATUS_LABELS[status]}</span>
    </td>
  );
}

function PlotRow({ match, columns }) {
  const { evidence } = match;
  return (
    <tr data-candidate-row={match.id}>
      <th scope="row">{candidateLabel(match)}</th>
      <td className="dot-plot-count">{rowSummary(evidence, columns).text}</td>
      {columns.map((column) => (
        <DotCell
          key={column.skill}
          cell={cellStatus(evidence, column.skill)}
          groupStart={column.groupStart}
        />
      ))}
    </tr>
  );
}

function PlotTable({ matches, columns }) {
  const groups = columnGroups(columns);
  return (
    <div className="dot-plot-scroll" role="region" aria-label="Skill match plot" tabIndex={0}>
      <table className="dot-plot">
        <caption className="sr-only">{PLOT_CAPTION}</caption>
        <colgroup span={2}></colgroup>
        {groups.map((group) => (
          <colgroup key={group.level} span={group.count}></colgroup>
        ))}
        <PlotHead columns={columns} groups={groups} />
        <tbody>
          {matches.map((match) => (
            <PlotRow key={match.id} match={match} columns={columns} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function SkillDotPlot({ response }) {
  const headingId = useId();
  if (response.direction !== "posting_to_resume" || response.matches.length === 0) return null;
  const columns = markGroupStarts(plotColumns(response));
  if (columns.length === 0) return null;
  return (
    <section className="card" aria-labelledby={headingId}>
      <h3 id={headingId}>{PLOT_HEADING}</h3>
      <p>{PLOT_INTRO}</p>
      <Legend />
      <PlotTable matches={response.matches} columns={columns} />
      <p className="dot-plot-note">{difficultyNote(response.skill_difficulty)}</p>
    </section>
  );
}

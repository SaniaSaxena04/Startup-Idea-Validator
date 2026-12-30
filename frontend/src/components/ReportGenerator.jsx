import React, { useMemo, useState } from "react";
import {
  generateStartupReport,
  downloadStartupReportPdf,
} from "../services/api";

const STATUS_STYLES = {
  available: "bg-emerald-50 text-emerald-700 border-emerald-200",
  unavailable: "bg-slate-100 text-slate-500 border-slate-200",
};

function getPriorityBadge(item) {
  const lower = String(item || "").toLowerCase();
  if (lower.includes("[must-have]") || lower.startsWith("must-have")) {
    return {
      label: "Must-Have",
      className: "bg-rose-50 text-rose-700 border-rose-200",
    };
  }
  if (lower.includes("[should-have]") || lower.startsWith("should-have")) {
    return {
      label: "Should-Have",
      className: "bg-amber-50 text-amber-800 border-amber-200",
    };
  }
  if (lower.includes("[nice-to-have]") || lower.startsWith("nice-to-have")) {
    return {
      label: "Nice-to-Have",
      className: "bg-indigo-50 text-indigo-700 border-indigo-200",
    };
  }
  if (lower.startsWith("build step:")) {
    return {
      label: "Build Step",
      className: "bg-slate-100 text-slate-700 border-slate-300",
    };
  }
  return null;
}

function SectionCard({ section, highlighted = false }) {
  const isAvailable = section.status !== "unavailable";
  const hasTable =
    Array.isArray(section.table_rows) && section.table_rows.length > 0;
  const hasBullets =
    Array.isArray(section.bullets) && section.bullets.length > 0;

  return (
    <article
      id={`report-sec-${section.number}`}
      className={`rounded-xl border p-4 transition ${
        highlighted
          ? "border-blue-200 bg-gradient-to-br from-blue-50/80 via-white to-indigo-50/40 shadow-xs"
          : isAvailable
          ? "border-slate-200 bg-white"
          : "border-slate-200/80 bg-slate-50/70 opacity-80"
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-slate-900 text-[11px] font-bold text-white">
            {section.number}
          </span>
          <h3 className="text-sm font-semibold text-slate-900">
            {section.title}
          </h3>
        </div>
        <span
          className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-medium capitalize ${
            STATUS_STYLES[section.status] || STATUS_STYLES.unavailable
          }`}
        >
          {section.status || "unknown"}
        </span>
      </div>

      {section.content && (
        <p className="mt-2.5 whitespace-pre-line text-sm leading-relaxed text-slate-700">
          {section.content}
        </p>
      )}

      {hasBullets && (
        <ul className="mt-3 space-y-2 text-sm text-slate-700">
          {section.bullets.map((item, idx) => {
            const badge = section.number === 8 ? getPriorityBadge(item) : null;
            return (
              <li key={idx} className="flex items-start gap-2">
                {badge ? (
                  <span
                    className={`mt-0.5 shrink-0 rounded-md border px-1.5 py-0.5 text-[10px] font-semibold ${badge.className}`}
                  >
                    {badge.label}
                  </span>
                ) : (
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-600" />
                )}
                <span className="leading-relaxed">{item}</span>
              </li>
            );
          })}
        </ul>
      )}

      {hasTable && (
        <div className="mt-3 overflow-x-auto rounded-lg border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            {section.table_headers?.length > 0 && (
              <thead className="bg-slate-900 text-white">
                <tr>
                  {section.table_headers.map((header, i) => (
                    <th key={i} className="px-3 py-2 font-semibold">
                      {header}
                    </th>
                  ))}
                </tr>
              </thead>
            )}
            <tbody className="divide-y divide-slate-100 bg-white text-slate-700">
              {section.table_rows.map((row, rIdx) => (
                <tr
                  key={rIdx}
                  className={rIdx % 2 === 1 ? "bg-slate-50/70" : "bg-white"}
                >
                  {row.map((cell, cIdx) => (
                    <td
                      key={cIdx}
                      className={`px-3 py-2 align-top ${
                        cIdx === 0 ? "font-semibold text-slate-900" : ""
                      }`}
                    >
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </article>
  );
}

/**
 * Fallback editorial PDF builder (Color or B&W) using browser print/PDF styling
 * if the backend endpoint doesn't yet support `mode` or returns an unstyled blob.
 */
function openEditorialPrintPdf(report, mode = "color") {
  const isBw = mode === "bw";
  const palette = isBw
    ? {
        accent: "#111111",
        accentSoft: "#F3F4F6",
        text: "#000000",
        muted: "#374151",
        border: "#111111",
        rowAlt: "#F9FAFB",
        badgeBg: "#FFFFFF",
        badgeText: "#000000",
      }
    : {
        accent: "#1D4ED8",
        accentSoft: "#EFF6FF",
        text: "#0F172A",
        muted: "#475569",
        border: "#CBD5E1",
        rowAlt: "#F8FAFC",
        badgeBg: "#DBEAFE",
        badgeText: "#1E40AF",
      };

  const escapeHtml = (str) =>
    String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const sectionsHtml = (report.sections || [])
    .map((sec) => {
      const bulletsHtml =
        Array.isArray(sec.bullets) && sec.bullets.length > 0
          ? `<ul class="bullets">${sec.bullets
              .map((b) => `<li>${escapeHtml(b)}</li>`)
              .join("")}</ul>`
          : "";

      const tableHtml =
        Array.isArray(sec.table_rows) && sec.table_rows.length > 0
          ? `<table>
              ${
                sec.table_headers?.length
                  ? `<thead><tr>${sec.table_headers
                      .map((h) => `<th>${escapeHtml(h)}</th>`)
                      .join("")}</tr></thead>`
                  : ""
              }
              <tbody>
                ${sec.table_rows
                  .map(
                    (row) =>
                      `<tr>${row
                        .map((cell) => `<td>${escapeHtml(cell)}</td>`)
                        .join("")}</tr>`
                  )
                  .join("")}
              </tbody>
            </table>`
          : "";

      const isSpotlight = sec.number === 1 || sec.number === 12;
      return `
        <section class="sec ${isSpotlight ? "spotlight" : ""}">
          <div class="sec-head">
            <span class="num">${sec.number}</span>
            <h2>${escapeHtml(sec.title)}</h2>
            <span class="status">${escapeHtml(sec.status || "available")}</span>
          </div>
          ${
            sec.content
              ? `<p class="content">${escapeHtml(sec.content)}</p>`
              : ""
          }
          ${bulletsHtml}
          ${tableHtml}
        </section>
      `;
    })
    .join("");

  const html = `<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(report.startup_name || "Startup Validation Report")} (${
    isBw ? "B&W" : "Color"
  })</title>
  <style>
    @page { size: A4; margin: 16mm 14mm; }
    * { box-sizing: border-box; }
    body {
      font-family: "Inter", "Segoe UI", Arial, sans-serif;
      color: ${palette.text};
      margin: 0;
      ${isBw ? "filter: grayscale(100%);" : ""}
    }
    .cover {
      border-left: 6px solid ${palette.accent};
      background: ${palette.accentSoft};
      padding: 18px 20px;
      border-radius: 6px;
      margin-bottom: 18px;
    }
    .eyebrow {
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: ${palette.accent};
    }
    h1 { margin: 6px 0 4px; font-size: 22px; }
    .meta { font-size: 11px; color: ${palette.muted}; }
    .sec {
      border: 1px solid ${palette.border};
      border-radius: 6px;
      padding: 12px 14px;
      margin-bottom: 12px;
      break-inside: avoid;
    }
    .spotlight {
      background: ${palette.accentSoft};
      border-width: 1.5px;
    }
    .sec-head {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 6px;
    }
    .num {
      display: inline-flex;
      width: 20px;
      height: 20px;
      align-items: center;
      justify-content: center;
      border-radius: 4px;
      background: ${palette.accent};
      color: #fff;
      font-size: 11px;
      font-weight: 700;
    }
    h2 { margin: 0; font-size: 13.5px; flex: 1; }
    .status {
      font-size: 10px;
      text-transform: uppercase;
      padding: 2px 7px;
      border-radius: 999px;
      border: 1px solid ${palette.border};
      background: ${palette.badgeBg};
      color: ${palette.badgeText};
    }
    .content { margin: 0; font-size: 11.5px; line-height: 1.5; white-space: pre-line; }
    .bullets { margin: 8px 0 0; padding-left: 18px; font-size: 11.5px; line-height: 1.45; }
    .bullets li { margin-bottom: 4px; }
    table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 8px;
      font-size: 10.5px;
    }
    th {
      background: ${palette.accent};
      color: #fff;
      text-align: left;
      padding: 6px 8px;
      border: 1px solid ${palette.border};
    }
    td {
      padding: 6px 8px;
      border: 1px solid ${palette.border};
      vertical-align: top;
    }
    tr:nth-child(even) td { background: ${palette.rowAlt}; }
  </style>
</head>
<body>
  <div class="cover">
    <div class="eyebrow">Team Draco · Startup Validation Report (${
      isBw ? "Black & White Edition" : "Executive Color Edition"
    })</div>
    <h1>${escapeHtml(report.startup_name || "Startup Validation Report")}</h1>
    <div class="meta">Generated: ${escapeHtml(
      report.generated_at || "N/A"
    )} · Sections: ${(report.sections || []).length}</div>
  </div>
  ${sectionsHtml}
</body>
</html>`;

  const printWin = window.open("", "_blank", "width=960,height=760");
  if (!printWin) return false;
  printWin.document.open();
  printWin.document.write(html);
  printWin.document.close();
  printWin.focus();
  setTimeout(() => {
    printWin.print();
  }, 250);
  return true;
}

export default function ReportGenerator({ reportPayload }) {
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [pdfMode, setPdfMode] = useState("color"); // "color" | "bw"
  const [error, setError] = useState("");
  const [report, setReport] = useState(null);
  const [activeFilter, setActiveFilter] = useState("all");
  const [showCaveats, setShowCaveats] = useState(false);

  const sections = report?.sections || [];

  const stats = useMemo(() => {
    const availableCount = sections.filter(
      (s) => s.status !== "unavailable"
    ).length;
    return {
      availableCount,
      totalCount: sections.length || 12,
      missingCount: sections.length - availableCount,
    };
  }, [sections]);

  const filteredSections = useMemo(() => {
    if (activeFilter === "available") {
      return sections.filter((s) => s.status !== "unavailable");
    }
    if (activeFilter === "missing") {
      return sections.filter((s) => s.status === "unavailable");
    }
    return sections;
  }, [sections, activeFilter]);

  const handleGenerate = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await generateStartupReport(reportPayload);
      setReport(data);
      setActiveFilter("all");
    } catch (err) {
      setError(err.message || "Could not generate report.");
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadPdf = async () => {
    setDownloading(true);
    setError("");
    try {
      let blob = null;
      try {
        blob = await downloadStartupReportPdf(reportPayload, pdfMode);
      } catch {
        blob = await downloadStartupReportPdf(reportPayload);
      }

      if (blob instanceof Blob && blob.size > 0) {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        const safeName = (report?.startup_name || "startup_report")
          .replace(/[^a-zA-Z0-9_-]+/g, "_")
          .replace(/^_+|_+$/g, "");
        const suffix = pdfMode === "bw" ? "_bw" : "_color";
        a.href = url;
        a.download = `${safeName || "startup_report"}_validation_report${suffix}.pdf`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
      } else if (report) {
        openEditorialPrintPdf(report, pdfMode);
      }
    } catch (err) {
      if (report && openEditorialPrintPdf(report, pdfMode)) {
        return;
      }
      setError(err.message || "Could not download PDF report.");
    } finally {
      setDownloading(false);
    }
  };

  const jumpToSection = (num) => {
    const el = document.getElementById(`report-sec-${num}`);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const execSection = sections.find((s) => s.number === 1);
  const conclusionSection = sections.find((s) => s.number === 12);
  const bodySections = filteredSections.filter(
    (s) => s.number !== 1 && s.number !== 12
  );

  return (
    <section
      id="report"
      className="mt-8 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"
    >
      {/* Editorial Banner Header */}
      <div className="bg-gradient-to-r from-slate-900 via-slate-800 to-blue-900 px-6 py-5 text-white">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <span className="inline-block rounded-full bg-white/15 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-blue-100">
              Milestone 4 · Executive Report Studio
            </span>
            <h2 className="mt-2 text-xl font-bold tracking-tight">
              {report?.startup_name || "Startup Validation Report"}
            </h2>
            <p className="text-sm text-slate-300">
              Consolidate all 12 sections into a structured executive view and
              export a styled Color or Black &amp; White PDF.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={handleGenerate}
              disabled={loading}
              className="rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-blue-50 disabled:opacity-60"
            >
              {loading ? "Generating..." : "Generate Report"}
            </button>

            {report && (
              <>
                <div
                  className="inline-flex rounded-xl border border-white/20 bg-slate-950/50 p-1 text-xs font-semibold"
                  role="group"
                  aria-label="PDF Color Mode"
                >
                  <button
                    type="button"
                    onClick={() => setPdfMode("color")}
                    className={`rounded-lg px-3 py-1.5 transition ${
                      pdfMode === "color"
                        ? "bg-blue-500 text-white shadow-xs"
                        : "text-slate-300 hover:text-white"
                    }`}
                  >
                    Color PDF
                  </button>
                  <button
                    type="button"
                    onClick={() => setPdfMode("bw")}
                    className={`rounded-lg px-3 py-1.5 transition ${
                      pdfMode === "bw"
                        ? "bg-white text-slate-950 shadow-xs"
                        : "text-slate-300 hover:text-white"
                    }`}
                  >
                    B&amp;W PDF
                  </button>
                </div>

                <button
                  type="button"
                  onClick={handleDownloadPdf}
                  disabled={downloading}
                  className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:opacity-60"
                >
                  {downloading
                    ? "Preparing..."
                    : `Download ${pdfMode === "bw" ? "B&W" : "Color"} PDF`}
                </button>
              </>
            )}
          </div>
        </div>
      </div>

      <div className="p-6">
        {error && (
          <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {report && (
          <div className="space-y-6">
            {/* KPI Verdict Strip */}
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Section Coverage
                </div>
                <div className="mt-1 text-lg font-bold text-slate-900">
                  {stats.availableCount} / {stats.totalCount} Available
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Missing Agents
                </div>
                <div className="mt-1 text-lg font-bold text-slate-900">
                  {report.missing_agents?.length || 0}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Generated At
                </div>
                <div className="mt-1 text-sm font-semibold text-slate-800">
                  {report.generated_at || "Just now"}
                </div>
              </div>
            </div>

            {/* Jump Strip + Filter Pills */}
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div className="flex flex-wrap gap-1.5">
                {sections.map((sec) => (
                  <button
                    key={sec.number}
                    type="button"
                    onClick={() => jumpToSection(sec.number)}
                    className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                      sec.status === "unavailable"
                        ? "border-slate-200 bg-slate-50 text-slate-400 hover:bg-slate-100"
                        : "border-slate-200 bg-white text-slate-700 hover:border-blue-300 hover:text-blue-700"
                    }`}
                    title={sec.title}
                  >
                    #{sec.number}
                  </button>
                ))}
              </div>

              <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1 text-xs font-medium">
                {[
                  ["all", `All (${sections.length})`],
                  ["available", `Available (${stats.availableCount})`],
                  ["missing", `Unavailable (${stats.missingCount})`],
                ].map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setActiveFilter(key)}
                    className={`rounded-lg px-3 py-1.5 transition ${
                      activeFilter === key
                        ? "bg-white text-slate-900 shadow-sm"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            {/* Executive Summary Spotlight */}
            {execSection && activeFilter !== "missing" && (
              <SectionCard section={execSection} highlighted />
            )}

            {/* Core Sections Grid */}
            <div className="grid gap-4 md:grid-cols-2">
              {bodySections.map((sec) => {
                const isWide =
                  sec.number === 4 || sec.number === 6 || sec.number === 10;
                return (
                  <div
                    key={sec.number}
                    className={isWide ? "md:col-span-2" : ""}
                  >
                    <SectionCard section={sec} />
                  </div>
                );
              })}
            </div>

            {/* Conclusion Spotlight */}
            {conclusionSection && activeFilter !== "missing" && (
              <SectionCard section={conclusionSection} highlighted />
            )}

            {/* Collapsible Caveats & Missing Agents */}
            {(report.missing_agents?.length > 0 ||
              report.limitations?.length > 0) && (
              <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
                <button
                  type="button"
                  onClick={() => setShowCaveats((prev) => !prev)}
                  className="flex w-full items-center justify-between text-left text-xs font-semibold uppercase tracking-wide text-amber-900"
                >
                  <span>
                    Data Caveats &amp; Limitations (
                    {(report.missing_agents?.length || 0) +
                      (report.limitations?.length || 0)}
                    )
                  </span>
                  <span>{showCaveats ? "Hide" : "Show"}</span>
                </button>

                {showCaveats && (
                  <div className="mt-3 space-y-2 text-xs text-amber-900">
                    {report.missing_agents?.length > 0 && (
                      <p>
                        <strong>Missing agents:</strong>{" "}
                        {report.missing_agents.join(", ")}
                      </p>
                    )}
                    {report.limitations?.length > 0 && (
                      <ul className="list-disc space-y-1 pl-4">
                        {report.limitations.map((lim, i) => (
                          <li key={i}>{lim}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
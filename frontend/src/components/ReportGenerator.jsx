import React, { useState } from "react";
import {
  generateStartupReport,
  downloadStartupReportPdf,
} from "../services/api";

export default function ReportGenerator({ reportPayload }) {
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");
  const [report, setReport] = useState(null);

  const handleGenerate = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await generateStartupReport(reportPayload);
      setReport(data);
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
      const blob = await downloadStartupReportPdf(reportPayload);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      const safeName = (report?.startup_name || "startup_report")
        .replace(/[^a-zA-Z0-9_-]+/g, "_")
        .replace(/^_+|_+$/g, "");
      a.href = url;
      a.download = `${safeName || "startup_report"}_validation_report.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message || "Could not download PDF report.");
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="mt-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <span className="inline-block rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-blue-700">
            Milestone 4 · Final Report
          </span>
          <h2 className="mt-2 text-xl font-bold text-slate-900">
            Startup Validation Report
          </h2>
          <p className="text-sm text-slate-600">
            Consolidate all agent insights into a professional 12-section report
            and export it as a PDF.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            onClick={handleGenerate}
            disabled={loading}
            className="rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60"
          >
            {loading ? "Generating Report..." : "Generate Startup Report"}
          </button>

          {report && (
            <button
              onClick={handleDownloadPdf}
              disabled={downloading}
              className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-60"
            >
              {downloading ? "Preparing PDF..." : "Download PDF Report"}
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {report && (
        <div className="mt-6 space-y-4 border-t border-slate-100 pt-5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
            <span>Generated: {report.generated_at}</span>
            {report.missing_agents?.length > 0 && (
              <span className="rounded-lg bg-amber-50 px-2.5 py-1 text-amber-800">
                Missing agents: {report.missing_agents.join(", ")}
              </span>
            )}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {report.sections.slice(0, 2).map((sec) => (
              <div
                key={sec.number}
                className="rounded-xl border border-slate-100 bg-slate-50 p-4"
              >
                <h3 className="text-sm font-semibold text-slate-900">
                  {sec.number}. {sec.title}
                </h3>
                <p className="mt-1.5 whitespace-pre-line text-sm text-slate-700">
                  {sec.content}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
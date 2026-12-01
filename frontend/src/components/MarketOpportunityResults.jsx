import React from 'react';
import {
  TrendingUp,
  Users,
  AlertTriangle,
  Link2,
  ExternalLink,
  ShieldAlert,
} from 'lucide-react';

export default function MarketOpportunityResults({
  opportunityData,
  opportunityError,
}) {
  if (!opportunityData && !opportunityError) return null;

  if (!opportunityData && opportunityError) {
    return (
      <div className="rounded-2xl border border-amber-200 bg-amber-50/80 p-6 shadow-sm">
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <h4 className="text-sm font-bold text-amber-900">
              Market Opportunity Analysis Unavailable
            </h4>
            <p className="mt-1 text-sm text-amber-800">{opportunityError}</p>
          </div>
        </div>
      </div>
    );
  }

  const opp = opportunityData?.market_opportunity || {};
  const segments = Array.isArray(opportunityData?.customer_segmentation)
    ? opportunityData.customer_segmentation
    : [];
  const sources = Array.isArray(opportunityData?.sources)
    ? opportunityData.sources
    : [];
  const limitations = Array.isArray(opportunityData?.limitations)
    ? opportunityData.limitations
    : [];
  const scope = opportunityData?.geographic_scope || 'Global';

  const oppEntries = Object.entries(opp).filter(
    ([, val]) => val !== null && val !== undefined && String(val).trim() !== ''
  );

  return (
    <div className="space-y-5 rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
            <TrendingUp className="h-5 w-5" />
          </div>
          <div>
            <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-600">
              Market Opportunity & Segmentation
            </span>
            <h4 className="text-lg font-bold text-slate-900">
              Market Sizing Context & Buyer Segments
            </h4>
          </div>
        </div>
        <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
          Scope: {scope}
        </span>
      </div>

      {opportunityError && (
        <div className="rounded-xl border border-amber-200 bg-amber-50/80 p-3.5 text-xs text-amber-800">
          {opportunityError}
        </div>
      )}

      {/* Opportunity Overview */}
      {oppEntries.length > 0 && (
        <div className="grid gap-3.5 sm:grid-cols-2">
          {oppEntries.map(([key, value]) => (
            <div
              key={key}
              className="rounded-xl border border-slate-200/80 bg-slate-50/60 p-4"
            >
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                {key.replace(/_/g, ' ')}
              </p>
              {Array.isArray(value) ? (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {value.map((item, i) => (
                    <span
                      key={i}
                      className="rounded-full bg-white px-2.5 py-0.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200"
                    >
                      {typeof item === 'object' ? JSON.stringify(item) : String(item)}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="mt-1.5 text-sm leading-relaxed text-slate-800">
                  {typeof value === 'object' ? JSON.stringify(value) : String(value)}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Customer Segmentation */}
      {segments.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-600">
            <Users className="h-4 w-4 text-indigo-600" />
            <span>Customer Segmentation ({segments.length})</span>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            {segments.map((seg, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-slate-200/80 bg-white p-4 shadow-2xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <h5 className="text-sm font-bold text-slate-900">
                    {seg.segment || seg.name || `Segment ${idx + 1}`}
                  </h5>
                  {seg.priority && (
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
                      {seg.priority}
                    </span>
                  )}
                </div>
                {seg.core_pain_point && (
                  <p className="mt-1.5 text-xs text-slate-600">
                    <span className="font-semibold text-slate-700">Pain Point:</span>{' '}
                    {seg.core_pain_point}
                  </p>
                )}
                {seg.proposed_solution && (
                  <p className="mt-1 text-xs text-slate-600">
                    <span className="font-semibold text-slate-700">Fit:</span>{' '}
                    {seg.proposed_solution}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Sources */}
      {sources.length > 0 && (
        <div className="space-y-2 border-t border-slate-100 pt-4">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
            <Link2 className="h-3.5 w-3.5" />
            <span>Referenced Sources</span>
          </div>
          <ul className="space-y-1.5 text-xs">
            {sources.map((src, i) => (
              <li key={i} className="flex items-center gap-1.5 text-indigo-700">
                <ExternalLink className="h-3.5 w-3.5 shrink-0" />
                {src.url ? (
                  <a
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="hover:underline"
                  >
                    {src.title || src.url}
                  </a>
                ) : (
                  <span>{src.title || String(src)}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Limitations */}
      {limitations.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600">
          <div className="flex items-center gap-1.5 font-semibold text-slate-800">
            <ShieldAlert className="h-4 w-4 text-amber-600" />
            <span>Scope & Verification Caveats</span>
          </div>
          <ul className="mt-1.5 list-disc space-y-1 pl-5">
            {limitations.map((lim, i) => (
              <li key={i}>{lim}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

import React from 'react';
import {
  TrendingUp,
  Users,
  AlertTriangle,
  Link2,
  ExternalLink,
  ShieldAlert,
} from 'lucide-react';

function buildDerivedOpportunityData(payload) {
  if (!payload || typeof payload !== 'object') return null;

  const idea = payload.idea && typeof payload.idea === 'object' ? payload.idea : null;
  const research =
    payload.market_research?.research && typeof payload.market_research.research === 'object'
      ? payload.market_research.research
      : payload.research && typeof payload.research === 'object'
      ? payload.research
      : null;

  if (!idea && !research) return null;

  const industry = idea?.industry || 'Target Market';
  const audienceRaw = idea?.target_audience || 'Primary buyers and operators';
  const rawSegments = audienceRaw
    .split(/,| and | & /i)
    .map((item) => item.trim())
    .filter(Boolean);

  const trendItems = Array.isArray(research?.market_trends)
    ? research.market_trends.slice(0, 2)
    : [];
  const demandItems = Array.isArray(research?.customer_demand)
    ? research.customer_demand.slice(0, 2)
    : [];
  const gapItems = Array.isArray(research?.market_gaps)
    ? research.market_gaps.slice(0, 2)
    : [];

  const market_opportunity = {
    market_overview: idea
      ? `${idea.startup_name || 'This startup'} operates in ${industry}, addressing ${
          idea.problem || 'key value-chain inefficiencies'
        } via ${idea.solution || 'a direct digital workflow'}.`
      : `Market sizing context derived from live research signals in ${industry}.`,
    growth_and_trends:
      trendItems.length > 0
        ? trendItems.map((t) => t.title).filter(Boolean).join(' • ')
        : `Growing demand for direct sourcing and efficiency across ${industry}.`,
    opportunity_and_monetization:
      gapItems.length > 0
        ? `${gapItems.map((g) => g.title).filter(Boolean).join(' • ')}${
            idea?.business_model ? ` | Model: ${idea.business_model}` : ''
          }`
        : idea?.business_model || 'Direct transaction / platform value capture.',
  };

  const customer_segmentation =
    rawSegments.length > 0
      ? rawSegments.map((segName, idx) => ({
          segment: segName,
          priority: idx === 0 ? 'Primary' : idx === 1 ? 'Core Buyer' : 'Secondary',
          core_pain_point:
            demandItems[idx]?.title ||
            idea?.problem ||
            'Friction, high intermediary costs, or inconsistent supply/demand.',
          proposed_solution:
            idea?.solution || 'Direct platform connection and demand visibility.',
        }))
      : [
          {
            segment: audienceRaw,
            priority: 'Primary',
            core_pain_point:
              demandItems[0]?.title || idea?.problem || 'Core workflow friction.',
            proposed_solution: idea?.solution || 'Direct platform workflow.',
          },
        ];

  const sources = [...trendItems, ...demandItems, ...gapItems]
    .filter((item) => item?.url)
    .slice(0, 5)
    .map((item) => ({
      title: item.title || item.url,
      url: item.url,
    }));

  const limitations = [
    'Synthesized on the frontend from extracted idea fields and live research results because dedicated market opportunity / segmentation keys were not present in the API response.',
  ];

  return {
    geographic_scope: payload.geographic_scope || 'Global / Regional',
    market_opportunity,
    customer_segmentation,
    sources,
    limitations,
  };
}

function normalizeOpportunityData(opportunityData) {
  if (!opportunityData || typeof opportunityData !== 'object') return null;

  if (opportunityData.market_opportunity_analysis) {
    return opportunityData.market_opportunity_analysis;
  }

  const hasStructuredOpp =
    opportunityData.market_opportunity &&
    typeof opportunityData.market_opportunity === 'object' &&
    !Array.isArray(opportunityData.market_opportunity) &&
    Object.keys(opportunityData.market_opportunity).length > 0;

  const hasStructuredSegments =
    Array.isArray(opportunityData.customer_segmentation) &&
    opportunityData.customer_segmentation.length > 0;

  if (hasStructuredOpp || hasStructuredSegments) {
    return opportunityData;
  }

  return buildDerivedOpportunityData(opportunityData);
}

function formatNestedValue(val) {
  if (val === null || val === undefined || val === '') return null;
  if (typeof val === 'string' || typeof val === 'number' || typeof val === 'boolean') {
    return String(val);
  }
  if (Array.isArray(val)) {
    return val
      .map((item) => formatNestedValue(item))
      .filter(Boolean)
      .join(', ');
  }
  if (typeof val === 'object') {
    return Object.entries(val)
      .filter(([k, v]) => k !== 'source_urls' && v !== null && v !== undefined && v !== '')
      .map(([k, v]) => `${k.replace(/_/g, ' ')}: ${formatNestedValue(v)}`)
      .join(' • ');
  }
  return String(val);
}

function renderOpportunityFieldValue(value) {
  if (value === null || value === undefined || value === '') return null;

  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
    return <p className="mt-1.5 text-sm leading-relaxed text-slate-800">{String(value)}</p>;
  }

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <p className="mt-1.5 text-xs text-slate-500">None listed</p>;
    }

    return (
      <div className="mt-2 space-y-2">
        {value.map((item, i) => {
          if (typeof item === 'string' || typeof item === 'number') {
            return (
              <span
                key={i}
                className="mr-1.5 inline-block rounded-full bg-white px-2.5 py-0.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200"
              >
                {String(item)}
              </span>
            );
          }

          if (item && typeof item === 'object') {
            const heading = item.trend || item.title || item.name || `Item ${i + 1}`;
            const desc = item.description || item.summary || '';
            const evidence = item.evidence || item.source_excerpt || '';
            const notes = item.notes || '';

            return (
              <div
                key={i}
                className="rounded-lg border border-slate-200/80 bg-white p-2.5 text-xs space-y-1"
              >
                <p className="font-semibold text-slate-900">{heading}</p>
                {desc && <p className="leading-relaxed text-slate-700">{desc}</p>}
                {evidence && (
                  <p className="leading-relaxed text-slate-500">
                    <span className="font-medium text-slate-600">Evidence:</span> {evidence}
                  </p>
                )}
                {notes && <p className="leading-relaxed text-slate-500">{notes}</p>}
              </div>
            );
          }

          return null;
        })}
      </div>
    );
  }

  const entries = Object.entries(value).filter(
    ([k, v]) => k !== 'source_urls' && v !== null && v !== undefined && String(v).trim() !== ''
  );

  return (
    <dl className="mt-2 space-y-1.5 text-xs">
      {entries.map(([subKey, subVal]) => (
        <div key={subKey} className="break-words">
          <dt className="inline font-semibold capitalize text-slate-600">
            {subKey.replace(/_/g, ' ')}:{' '}
          </dt>
          <dd className="inline text-slate-800">{formatNestedValue(subVal)}</dd>
        </div>
      ))}
    </dl>
  );
}

export default function MarketOpportunityResults({
  opportunityData,
  opportunityError,
}) {
  const normalizedData = normalizeOpportunityData(opportunityData);

  if (!normalizedData && !opportunityError) return null;

  if (!normalizedData && opportunityError) {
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

  const opp = normalizedData?.market_opportunity || {};
  const segments = Array.isArray(normalizedData?.customer_segmentation)
    ? normalizedData.customer_segmentation
    : [];
  const sources = Array.isArray(normalizedData?.sources)
    ? normalizedData.sources
    : [];
  const limitations = Array.isArray(normalizedData?.limitations)
    ? normalizedData.limitations
    : [];
  const scope = normalizedData?.geographic_scope || 'Global';

  const oppEntries = Object.entries(opp).filter(
    ([, val]) => val !== null && val !== undefined && String(val).trim() !== ''
  );

  return (
    <div className="overflow-hidden space-y-5 rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
            <TrendingUp className="h-5 w-5" />
          </div>
          <div>
            <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-600">
              Market Opportunity &amp; Segmentation
            </span>
            <h4 className="text-lg font-bold text-slate-900">
              Market Sizing Context &amp; Buyer Segments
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
              className="min-w-0 rounded-xl border border-slate-200/80 bg-slate-50/60 p-4"
            >
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                {key.replace(/_/g, ' ')}
              </p>
              {renderOpportunityFieldValue(value)}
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
                className="min-w-0 rounded-xl border border-slate-200/80 bg-white p-4 shadow-2xs"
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
            <span>Scope &amp; Verification Caveats</span>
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
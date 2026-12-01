import type { EquivalencePreAnalysis } from "@/lib/types";

const verdictLabels: Record<EquivalencePreAnalysis["verdict"], string> = {
  favorable: "Plutôt favorable",
  a_examiner: "À examiner",
  defavorable: "Plutôt défavorable",
};

const verdictStyles: Record<EquivalencePreAnalysis["verdict"], string> = {
  favorable: "bg-emerald-50 text-emerald-800 border-emerald-200",
  a_examiner: "bg-amber-50 text-amber-900 border-amber-200",
  defavorable: "bg-red-50 text-red-800 border-red-200",
};

/** Pré-analyse automatique et indicative d'une demande d'équivalence (SA-69). */
export function PreAnalysis({ analysis }: { analysis: EquivalencePreAnalysis }) {
  return (
    <div className="mt-3 rounded-lg border border-border bg-bg/60 p-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-navy-800">Pré-analyse automatique</span>
        <span
          className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${verdictStyles[analysis.verdict]}`}
        >
          {verdictLabels[analysis.verdict]} · {analysis.score}/100
        </span>
      </div>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-navy-700">
        {analysis.reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
      {analysis.checks.length > 0 && (
        <p className="mt-2 text-navy-700">
          <span className="font-semibold">Pièces à prévoir :</span> {analysis.checks.join(" · ")}
        </p>
      )}
      <p className="mt-2 text-xs text-text-muted">{analysis.disclaimer}</p>
    </div>
  );
}

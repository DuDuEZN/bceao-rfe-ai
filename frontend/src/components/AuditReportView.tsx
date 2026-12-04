import { AuditReport, CheckResult } from "../types";

interface Props {
  audit: AuditReport;
}

const STATUTS: Record<string, { label: string; classe: string }> = {
  conforme: { label: "✅ Conforme", classe: "conforme" },
  manquant: { label: "❌ Manquant", classe: "manquant" },
  incoherent: { label: "⚠️ Incohérent", classe: "incoherent" },
  info: { label: "ℹ️ Info", classe: "info" },
  non_applicable: { label: "—", classe: "non_applicable" },
};

function Bloc({ titre, checks }: { titre: string; checks: CheckResult[] }) {
  if (checks.length === 0) return null;
  return (
    <div className="audit-bloc">
      <h4>{titre}</h4>
      <ul>
        {checks.map((c) => (
          <li key={c.code} className={`check check-${STATUTS[c.statut]?.classe ?? "info"}`}>
            <strong>{c.titre}</strong> : {c.message}
            {c.reference && <em className="ref"> ({c.reference})</em>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function AuditReportView({ audit }: Props) {
  const pct = Math.round((audit.score_conformite ?? 0) * 100);
  const couleur = pct >= 80 ? "#1c7c43" : pct >= 50 ? "#c98a00" : "#b02a2a";

  return (
    <div className="audit-rapport">
      <div className="audit-entete">
        <h3>📋 Rapport d'audit — {audit.motif_libelle}</h3>
        <div className="score" style={{ borderColor: couleur, color: couleur }}>
          {pct} %
        </div>
      </div>
      {audit.montant_fcfa != null && (
        <p className="audit-meta">
          Contrevaleur estimée : <strong>{audit.montant_fcfa.toLocaleString("fr-FR")} FCFA</strong>
          {audit.sens && <> · sens : {audit.sens}</>}
        </p>
      )}

      <Bloc titre="✅ Présent / conforme" checks={audit.conforme} />
      <Bloc titre="❌ Manquant" checks={audit.manquants} />
      <Bloc titre="⚠️ Incohérences" checks={audit.incoherences} />
      <Bloc titre="ℹ️ Informations" checks={audit.infos} />

      {audit.incoherences_pieces?.length > 0 && (
        <div className="audit-bloc">
          <h4>⚠️ Incohérences inter-pièces</h4>
          <ul>
            {audit.incoherences_pieces.map((i, idx) => (
              <li key={idx} className={`check gravite-${i.gravite}`}>
                [{i.gravite}] {i.message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {audit.anomalies_scans?.length > 0 && (
        <div className="audit-bloc">
          <h4>🔍 Anomalies visuelles / lisibilité</h4>
          <ul>
            {audit.anomalies_scans.map((a, idx) => (
              <li key={idx} className={`check ${a.score_lisibilite < 0.5 ? "check-manquant" : ""}`}>
                <strong>{a.nom_fichier}</strong> (lisibilité {Math.round(a.score_lisibilite * 100)} %) :{" "}
                {a.anomalies.length > 0 ? a.anomalies.join(" ; ") : "aucune"}
              </li>
            ))}
          </ul>
        </div>
      )}

      {audit.recommandations?.length > 0 && (
        <div className="audit-bloc">
          <h4>🧭 Recommandations d'action</h4>
          <ol>
            {audit.recommandations.map((r, idx) => (
              <li key={idx}>{r}</li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}

export interface TransferSpec {
  motif: string;
  sens: string;
  montant: string;
  devise: string;
  contrevaleurFcfa: string;
  paysContrepartie: string;
  zoneUemoa: string;
  typeReglement: string;
  dateOperation: string;
  observations: string;
}

export const EMPTY_TRANSFER: TransferSpec = {
  motif: "autre",
  sens: "",
  montant: "",
  devise: "XOF",
  contrevaleurFcfa: "",
  paysContrepartie: "",
  zoneUemoa: "",
  typeReglement: "",
  dateOperation: "",
  observations: "",
};

export interface ScanInfo {
  nom_fichier: string;
  type_document: string;
  score_lisibilite: number;
  anomalies_visuelles: string[];
  resume?: string;
}

export interface SourceInfo {
  texte_reference: string;
  article_ou_section: string;
  titre: string;
  extrait?: string;
  score?: number;
}

export interface CheckResult {
  code: string;
  titre: string;
  statut: "conforme" | "manquant" | "incoherent" | "info" | "non_applicable";
  message: string;
  reference?: string;
}

export interface AuditReport {
  motif: string;
  motif_libelle: string;
  sens?: string | null;
  montant_fcfa?: number | null;
  conforme: CheckResult[];
  manquants: CheckResult[];
  incoherences: CheckResult[];
  infos: CheckResult[];
  incoherences_pieces: { gravite: string; message: string }[];
  anomalies_scans: { nom_fichier: string; score_lisibilite: number; anomalies: string[] }[];
  recommandations: string[];
  score_conformite: number;
}

export interface ChatMessage {
  id: number | string;
  role: "user" | "assistant";
  contenu: string;
  meta: {
    type?: "reponse" | "simulation" | "questions_clarification" | "rapport_audit";
    questions?: string[];
    sources?: SourceInfo[];
    scans?: ScanInfo[];
    audit?: AuditReport | null;
  };
  created_at?: string;
}

export interface SessionInfo {
  id: number;
  titre: string;
  created_at: string;
  nb_messages?: number;
}

export interface MotifInfo {
  code: string;
  libelle: string;
  reference: string;
  description: string;
  pieces: string[];
  delai_apurement_jours: number;
  plafond_acompte_pct: number | null;
}

export interface ChatApiResponse {
  session_id: number;
  message_id: number;
  type: string;
  contenu_markdown: string;
  questions?: string[];
  sources?: SourceInfo[];
  scans?: ScanInfo[];
  audit?: AuditReport | null;
}

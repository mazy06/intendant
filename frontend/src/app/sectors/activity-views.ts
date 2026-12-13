import { CertificateField } from '../ui/metiers/assurance/certificate-check';
import { ClaimCoverage } from '../ui/metiers/assurance/claim-settlement';
import { PolicyClause } from '../ui/metiers/assurance/policy-amendment';
import { InsuranceQuote } from '../ui/metiers/assurance/quote-comparison';
import { InsuranceSubmission } from '../ui/metiers/assurance/submission-triage';
import { ForecastSeries } from '../ui/visuals/forecast-chart';
import { VisualScore } from '../ui/visuals/score-cards';
import { ReconciliationRow } from '../ui/workflow/reconciliation';
import { ReportFigure, ReportSource } from '../ui/workflow/report-preview';
import { ReviewShare, ReviewTask } from '../ui/workflow/review-summary';
import { WorkspaceModule } from '../workspace/workspace-sectors';

/**
 * Motif du design system ou composant métier affiché en tête d'un écran d'activité.
 *
 * `evidence` se construit à partir des dossiers réels du registre. Les autres motifs ont besoin de
 * quantités (stocks, scores, montants) que les registres ne portent pas encore : ils affichent des
 * données d'exemple, signalées comme telles, jusqu'à ce que les agents de l'activité les produisent.
 * Une activité absente de cette table suit ses dossiers étape par étape (frise animée).
 */
export type ActivityView =
  | { readonly kind: 'timeline'; readonly title: string }
  | { readonly kind: 'evidence'; readonly title: string }
  | {
      readonly kind: 'claim';
      readonly title: string;
      readonly reference: string;
      readonly peril: string;
      readonly coverages: readonly ClaimCoverage[];
    }
  | {
      readonly kind: 'quotes';
      readonly title: string;
      readonly coverages: readonly string[];
      readonly quotes: readonly InsuranceQuote[];
    }
  | {
      readonly kind: 'amendment';
      readonly title: string;
      readonly policy: string;
      readonly premiumBeforeCents: number;
      readonly premiumAfterCents: number;
      readonly clauses: readonly PolicyClause[];
    }
  | {
      readonly kind: 'certificate';
      readonly title: string;
      readonly reference: string;
      readonly checks: readonly CertificateField[];
    }
  | {
      readonly kind: 'triage';
      readonly title: string;
      readonly submissions: readonly InsuranceSubmission[];
    }
  | {
      readonly kind: 'forecast';
      readonly title: string;
      readonly series: ForecastSeries;
      readonly direction: 'below' | 'above';
      readonly thresholdLabel: string;
      readonly riskLabel: string;
    }
  | { readonly kind: 'scores'; readonly title: string; readonly scores: readonly VisualScore[] }
  | {
      readonly kind: 'reconciliation';
      readonly title: string;
      readonly rows: readonly ReconciliationRow[];
    }
  | {
      readonly kind: 'report';
      readonly title: string;
      readonly period: string;
      readonly sources: readonly ReportSource[];
      readonly figures: readonly ReportFigure[];
      readonly total: ReportFigure;
    }
  | {
      readonly kind: 'review';
      readonly title: string;
      readonly allocationLabel: string;
      readonly allocationTotal: string;
      readonly shares: readonly ReviewShare[];
      readonly meeting: string;
      readonly dateTime: string;
      readonly dateLabel: string;
      readonly attendees: string;
      readonly tasks: readonly ReviewTask[];
    };

export const evidence = (title: string): ActivityView => ({ kind: 'evidence', title });

const stockForecast = (title: string, actual: number[], forecast: number[]): ActivityView => ({
  kind: 'forecast',
  title,
  series: { actual, forecast, threshold: 40, forceMax: 160 },
  direction: 'below',
  thresholdLabel: 'Seuil de réassort',
  riskLabel: 'Stock prévu sous le seuil',
});

const workload = (title: string, actual: number[], forecast: number[]): ActivityView => ({
  kind: 'forecast',
  title,
  series: { actual, forecast, threshold: 30, forceMax: 50 },
  direction: 'above',
  thresholdLabel: 'Capacité de traitement',
  riskLabel: 'Charge prévue au-dessus de la capacité',
});

const STANDARD_VIEWS: Partial<Record<WorkspaceModule, ActivityView>> = {
  conformite: evidence('Preuves de conformité'),
  'integration-clients': evidence('Dossiers d’intégration'),
  'ressources-humaines': evidence('Demandes des collaborateurs'),
  stocks: stockForecast('Stock projeté à sept jours', [136, 124, 112, 95, 78], [64, 46, 28]),
  reassorts: stockForecast('Rayon cahiers · stock projeté', [118, 104, 96, 81, 70], [57, 44, 33]),
  'demandes-clients': workload('Demandes à traiter cette semaine', [18, 22, 25, 27, 29], [33, 36]),
  'systemes-information': workload('Tickets ouverts cette semaine', [21, 19, 24, 26, 28], [31, 34]),
  fournisseurs: {
    kind: 'scores',
    title: 'Livraisons à l’heure · 90 derniers jours',
    scores: [
      {
        id: 'iris',
        name: 'Iris Équipements',
        category: 'Équipement',
        value: 94,
        status: 'Dans les délais',
        tone: 'success',
        detail: '47 livraisons à l’heure sur 50, sur les 90 derniers jours.',
        summary: '47 livraisons à l’heure',
      },
      {
        id: 'roche',
        name: 'Roche Industrie',
        category: 'Pièces industrielles',
        value: 83,
        status: 'À surveiller',
        tone: 'warning',
        detail: '25 livraisons à l’heure sur 30. Deux retards sont encore ouverts.',
        summary: '2 retards ouverts',
      },
      {
        id: 'sillon',
        name: 'Sillon Logistique',
        category: 'Transport',
        value: 65,
        status: 'À traiter',
        tone: 'error',
        detail: '13 livraisons à l’heure sur 20. Une réception a été replanifiée.',
        summary: '1 réception replanifiée',
      },
    ],
  },
  'sous-traitants': {
    kind: 'scores',
    title: 'Situations validées dans les délais · trimestre',
    scores: [
      {
        id: 'charpente',
        name: 'Charpentes Vallée',
        category: 'Charpente',
        value: 96,
        status: 'Fiable',
        tone: 'success',
        detail: '24 situations sur 25 remises complètes et à la date prévue.',
        summary: '24 situations à l’heure',
      },
      {
        id: 'electricite',
        name: 'Élec Horizon',
        category: 'Électricité',
        value: 78,
        status: 'À surveiller',
        tone: 'warning',
        detail:
          '14 situations sur 18 à l’heure. Deux attestations d’assurance expirent ce mois-ci.',
        summary: '2 attestations à renouveler',
      },
      {
        id: 'plomberie',
        name: 'Réseaux Delta',
        category: 'Plomberie',
        value: 61,
        status: 'À traiter',
        tone: 'error',
        detail: '8 situations sur 13 à l’heure. Une réserve de chantier reste ouverte.',
        summary: '1 réserve ouverte',
      },
    ],
  },
  rapprochements: {
    kind: 'reconciliation',
    title: 'Factures et mouvements bancaires',
    rows: [
      {
        reference: 'FAC-0142',
        supplier: 'Papeterie du Canal',
        invoiceCents: 28400,
        transactionCents: 28400,
      },
      {
        reference: 'FAC-0156',
        supplier: 'Atelier Méridien',
        invoiceCents: 68000,
        transactionCents: 65000,
      },
      {
        reference: 'FAC-0161',
        supplier: 'Coursiers du Parc',
        invoiceCents: 7500,
        transactionCents: null,
      },
    ],
  },
  'rapports-clients': {
    kind: 'report',
    title: 'Rapport mensuel client',
    period: 'Portail de support · Novembre 2026',
    sources: [
      { id: 'tickets', label: 'Tickets traités', detail: '128 tickets', ready: true },
      { id: 'temps', label: 'Temps passé', detail: '214 heures', ready: true },
      { id: 'satisfaction', label: 'Enquête de satisfaction', detail: 'En cours', ready: false },
    ],
    figures: [
      { label: 'Tickets résolus', value: '121' },
      { label: 'Délai moyen', value: '6 h 40' },
      { label: 'Heures facturables', value: '186 h' },
    ],
    total: { label: 'Montant du mois', value: '17 670 €' },
  },
  patrimoine: {
    kind: 'report',
    title: 'Synthèse patrimoniale',
    period: 'Portefeuille immobilier · T4 2026',
    sources: [
      { id: 'baux', label: 'Baux en cours', detail: '12 baux', ready: true },
      { id: 'valorisation', label: 'Valorisations', detail: 'Expertise de septembre', ready: true },
      { id: 'travaux', label: 'Travaux engagés', detail: 'À confirmer', ready: false },
    ],
    figures: [
      { label: 'Valeur des actifs', value: '8,4 M€' },
      { label: 'Loyers annuels', value: '+612 k€' },
      { label: 'Charges et travaux', value: '−148 k€' },
    ],
    total: { label: 'Rendement net', value: '5,5 %' },
  },
  'clotures-financieres': {
    kind: 'review',
    title: 'Revue de clôture',
    allocationLabel: 'Répartition des 1 284 écritures',
    allocationTotal: '1 284',
    shares: [
      { label: 'Rapprochées', weight: 71 },
      { label: 'À justifier', weight: 21 },
      { label: 'En anomalie', weight: 8 },
    ],
    meeting: 'Point de clôture',
    dateTime: '2026-12-17T10:30',
    dateLabel: '17 déc. à 10 h 30',
    attendees: '3 participants',
    tasks: [
      { id: 'balance', label: 'Éditer la balance provisoire', done: true },
      { id: 'cutoff', label: 'Contrôler les charges à payer', done: false },
      { id: 'notes', label: 'Joindre les notes de clôture', done: false },
    ],
  },
  fonds: {
    kind: 'review',
    title: 'Comité d’allocation',
    allocationLabel: 'Allocation du fonds',
    allocationTotal: '42 M€',
    shares: [
      { label: 'Actions', weight: 48 },
      { label: 'Obligations', weight: 37 },
      { label: 'Liquidités', weight: 15 },
    ],
    meeting: 'Comité d’investissement',
    dateTime: '2026-12-19T14:00',
    dateLabel: '19 déc. à 14 h',
    attendees: '5 participants',
    tasks: [
      { id: 'nav', label: 'Valider la valeur liquidative', done: true },
      { id: 'ratios', label: 'Contrôler les ratios réglementaires', done: false },
      { id: 'reporting', label: 'Préparer le reporting investisseurs', done: false },
    ],
  },
};

/** Vue par défaut : les dossiers réels de l'activité, étape par étape. */
export const TIMELINE: ActivityView = { kind: 'timeline', title: 'Suivi par étape' };

export type ActivityViews = Partial<Record<WorkspaceModule, readonly ActivityView[]>>;

/** Vues de chaque activité, dans l'ordre d'affichage ; les secteurs détaillés complètent la table. */
export function activityViews(...sectors: readonly ActivityViews[]): ActivityViews {
  const standard = Object.entries(STANDARD_VIEWS).map(([module, view]) => [module, [view]]);
  return Object.assign(Object.fromEntries(standard) as ActivityViews, ...sectors);
}

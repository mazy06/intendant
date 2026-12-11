import { Component, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatTabsModule } from '@angular/material/tabs';

import { EvidenceDecision, EvidenceDetail, UiEvidenceCard } from '../ui/visuals/evidence-card';
import { ForecastSeries, UiForecastChart } from '../ui/visuals/forecast-chart';
import { ProcessStep, UiProcessTimeline } from '../ui/visuals/process-timeline';
import { UiScoreCards, VisualScore } from '../ui/visuals/score-cards';

const SUPPLIES = [
  {
    id: 'gants',
    name: 'Gants de protection',
    series: {
      actual: [136, 124, 112, 95, 78],
      forecast: [64, 46, 28],
      threshold: 40,
      forceMax: 160,
    },
  },
  {
    id: 'filtres',
    name: 'Filtres',
    series: {
      actual: [108, 99, 114, 94, 91],
      forecast: [86, 73, 62],
      threshold: 40,
      forceMax: 160,
    },
  },
] satisfies { id: string; name: string; series: ForecastSeries }[];

@Component({
  selector: 'app-visual-showcase',
  imports: [
    MatButtonModule,
    MatTabsModule,
    UiForecastChart,
    UiProcessTimeline,
    UiEvidenceCard,
    UiScoreCards,
  ],
  templateUrl: './visual-showcase.html',
  styleUrl: './visual-showcase.scss',
})
export class VisualShowcase {
  protected readonly supplies = SUPPLIES;
  protected readonly supply = signal(SUPPLIES[0]);
  protected readonly workload: ForecastSeries = {
    actual: [18, 22, 27, 24, 31],
    forecast: [34, 41, 47],
    threshold: 36,
    forceMax: 50,
  };
  protected readonly delivery: readonly ProcessStep[] = [
    {
      id: 'order',
      title: 'Commande',
      state: 'Validée',
      tone: 'success',
      detail: '24 caisses commandées pour l’atelier Nord.',
      trace: 'BC-4128 · Achats · 9 déc., 08 h 30',
    },
    {
      id: 'pickup',
      title: 'Enlèvement',
      state: 'Confirmé',
      tone: 'success',
      detail: 'Les 24 caisses ont été remises au transporteur.',
      trace: 'Bon d’enlèvement reçu · 10 déc., 11 h 10',
    },
    {
      id: 'transit',
      title: 'Transport',
      state: 'Retard signalé',
      tone: 'warning',
      detail: 'Le créneau annoncé dépasse de deux jours la date requise.',
      trace: 'Suivi transporteur · Vérification requise par les achats',
    },
    {
      id: 'receipt',
      title: 'Réception',
      state: 'En attente',
      detail: 'Le quai de réception attend un nouveau créneau.',
      trace: 'Prochaine étape · Confirmer le créneau',
    },
  ];
  protected readonly documents: readonly EvidenceDetail[] = [
    {
      id: 'BC-4128',
      title: 'Bon de commande',
      origin: 'ERP · Achats',
      state: 'Vérifié',
      verified: true,
      detail: 'Le bon de commande associe 24 caisses au centre de coûts Atelier Nord.',
    },
    {
      id: 'BE-5582',
      title: 'Bon d’enlèvement',
      origin: 'Transporteur · Portail',
      state: 'Vérifié',
      verified: true,
      detail: 'La quantité enlevée correspond à la commande. Le document est signé.',
    },
    {
      id: 'AT-2611',
      title: 'Attestation de conformité',
      origin: 'Fournisseur · Dépôt',
      state: 'À vérifier',
      verified: false,
      detail: 'L’attestation indique le lot précédent. L’équipe achats doit vérifier la référence.',
    },
    {
      id: 'FT-424',
      title: 'Fiche technique',
      origin: 'Fournisseur · Révision B',
      state: 'Vérifié',
      verified: true,
      detail: 'La fiche confirme la spécification retenue pour les 24 caisses de la commande.',
    },
  ];
  protected readonly decision: EvidenceDecision = {
    reference: 'CT-4128',
    status: 'À vérifier',
    approved: false,
    rationale:
      'Le bon de commande et le bon d’enlèvement concordent. La validation attend une attestation portant sur le lot réceptionné.',
    sourceIds: ['BC-4128', 'AT-2611'],
  };
  protected readonly suppliers: readonly VisualScore[] = [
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
  ];
  protected readonly governance: readonly ProcessStep[] = [
    {
      id: 'proposal',
      title: 'Proposition',
      state: 'Préparée',
      tone: 'success',
      detail: 'L’agent propose un brouillon de commande de réassort.',
      trace: 'Agent Stocks · Motif : seuil de 40 unités',
    },
    {
      id: 'rule',
      title: 'Règle',
      state: 'Contrôlée',
      tone: 'success',
      detail:
        'La règle Groupe autorise le brouillon. Une validation est requise au-delà de 1 000 €.',
      trace: 'Source · Groupe / Politique d’achat',
    },
    {
      id: 'approval',
      title: 'Approbation',
      state: 'En attente',
      tone: 'warning',
      detail: 'Le montant prévu de 1 240 € attend une décision de l’équipe achats.',
      trace: 'Aucune commande émise',
    },
    {
      id: 'log',
      title: 'Journal',
      state: 'Consigné',
      detail: 'La proposition et le contrôle de règle sont visibles dans le journal.',
      trace: 'Événement · ACH-902',
    },
  ];
}

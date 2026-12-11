import { Component, signal } from '@angular/core';
import { MatTabsModule } from '@angular/material/tabs';

import { EvidenceItem, UiEvidenceProgress } from '../ui/workflow/evidence-progress';
import { ReconciliationRow, UiReconciliation } from '../ui/workflow/reconciliation';
import { ReportFigure, ReportSource, UiReportPreview } from '../ui/workflow/report-preview';
import { ReviewShare, ReviewTask, UiReviewSummary } from '../ui/workflow/review-summary';

@Component({
  selector: 'app-workflow-showcase',
  imports: [MatTabsModule, UiEvidenceProgress, UiReconciliation, UiReportPreview, UiReviewSummary],
  templateUrl: './workflow-showcase.html',
  styleUrl: './workflow-showcase.scss',
})
export class WorkflowShowcase {
  protected readonly invoices: readonly ReconciliationRow[] = [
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
  ];

  protected readonly sources = signal<readonly ReportSource[]>([
    { id: 'bank', label: 'Relevés bancaires', detail: '3 comptes', ready: true },
    { id: 'expenses', label: 'Journal des dépenses', detail: '42 écritures', ready: true },
    { id: 'forecast', label: 'Prévisions', detail: 'Budget de novembre', ready: false },
  ]);

  protected readonly figures: readonly ReportFigure[] = [
    { label: 'Solde initial', value: '38 200 €' },
    { label: 'Encaissements', value: '+12 840 €' },
    { label: 'Décaissements', value: '−8 640 €' },
  ];
  protected readonly total: ReportFigure = { label: 'Solde final', value: '42 400 €' };

  protected readonly shares: readonly ReviewShare[] = [
    { label: 'Fonctionnement', weight: 52 },
    { label: 'Investissement', weight: 33 },
    { label: 'Réserve', weight: 15 },
  ];
  protected readonly reviewTasks = signal<readonly ReviewTask[]>([
    { id: 'budget', label: 'Préparer la synthèse budgétaire', done: true },
    { id: 'confirm', label: 'Confirmer les participants', done: false },
    { id: 'notes', label: 'Joindre les notes de clôture', done: false },
  ]);

  protected readonly evidence = signal<readonly EvidenceItem[]>([
    {
      id: 'certificate',
      label: 'Attestation fiscale',
      detail: 'attestation-2026.pdf',
      state: 'collected',
    },
    { id: 'mandate', label: 'Mandat signé', detail: 'Signature en attente', state: 'missing' },
    {
      id: 'minutes',
      label: 'Compte rendu',
      detail: 'Demandé à l’équipe finance',
      state: 'requested',
    },
    {
      id: 'register',
      label: 'Registre fournisseurs',
      detail: 'registre-novembre.xlsx',
      state: 'verified',
    },
  ]);

  protected updateSource({ id, ready }: { id: string; ready: boolean }): void {
    this.sources.update((sources) =>
      sources.map((source) => (source.id === id ? { ...source, ready } : source)),
    );
  }

  protected updateTask({ id, done }: { id: string; done: boolean }): void {
    this.reviewTasks.update((tasks) =>
      tasks.map((task) => (task.id === id ? { ...task, done } : task)),
    );
  }

  protected updateEvidence({ id, verified }: { id: string; verified: boolean }): void {
    this.evidence.update((items) =>
      items.map((item) =>
        item.id === id ? { ...item, state: verified ? 'verified' : 'collected' } : item,
      ),
    );
  }
}

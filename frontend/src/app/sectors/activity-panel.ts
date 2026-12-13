import { Component, computed, input, linkedSignal } from '@angular/core';

import { RegisterEntry } from '../api/models/register-entry';
import { SectorRegister } from '../api/models/sector-register';
import { UiForecastChart } from '../ui/visuals/forecast-chart';
import { ProcessStep, UiProcessTimeline } from '../ui/visuals/process-timeline';
import { UiScoreCards } from '../ui/visuals/score-cards';
import { EvidenceItem, UiEvidenceProgress } from '../ui/workflow/evidence-progress';
import { UiReconciliation } from '../ui/workflow/reconciliation';
import { ReportSource, UiReportPreview } from '../ui/workflow/report-preview';
import { ReviewTask, UiReviewSummary } from '../ui/workflow/review-summary';
import { UiCertificateCheck } from '../ui/metiers/assurance/certificate-check';
import { UiClaimSettlement } from '../ui/metiers/assurance/claim-settlement';
import { UiPolicyAmendment } from '../ui/metiers/assurance/policy-amendment';
import { UiQuoteComparison } from '../ui/metiers/assurance/quote-comparison';
import { UiSubmissionTriage } from '../ui/metiers/assurance/submission-triage';
import { ActivityView } from './activity-views';

/** Une vue d'un écran d'activité : un motif du design system ou un composant métier. */
@Component({
  selector: 'app-activity-panel',
  imports: [
    UiCertificateCheck,
    UiClaimSettlement,
    UiPolicyAmendment,
    UiQuoteComparison,
    UiSubmissionTriage,
    UiEvidenceProgress,
    UiForecastChart,
    UiProcessTimeline,
    UiReconciliation,
    UiReportPreview,
    UiReviewSummary,
    UiScoreCards,
  ],
  templateUrl: './activity-panel.html',
  styleUrl: './activity-panel.scss',
})
export class ActivityPanel {
  readonly view = input.required<ActivityView>();
  readonly register = input.required<SectorRegister>();
  readonly entries = input.required<readonly RegisterEntry[]>();
  /** Identifiant unique du titre, pour nommer la région. */
  readonly headingId = input.required<string>();

  /** Les vues construites à partir des dossiers réels ne portent pas la mention d'exemple. */
  protected readonly sample = computed(
    () => this.view().kind !== 'timeline' && this.view().kind !== 'evidence',
  );

  /** Une étape de la frise par étape du registre, avec ses dossiers : O(étapes + dossiers). */
  protected readonly steps = computed<ProcessStep[]>(() => {
    const byStage = new Map<string, RegisterEntry[]>();
    for (const entry of this.entries()) {
      const stage = byStage.get(entry.etape);
      if (stage) stage.push(entry);
      else byStage.set(entry.etape, [entry]);
    }
    const stages = this.register().etapes;
    return stages.map((stage, index) => {
      const entries = byStage.get(stage.id) ?? [];
      const last = index === stages.length - 1;
      return {
        id: stage.id,
        title: stage.libelle,
        state: entries.length > 1 ? `${entries.length} dossiers` : `${entries.length} dossier`,
        tone: entries.length && last ? 'success' : undefined,
        detail: entries.length
          ? entries.map((entry) => entry.intitule).join(' · ')
          : 'Aucun dossier à cette étape.',
        trace: entries.map((entry) => entry.reference).join(' · ') || stage.libelle,
      };
    });
  });

  /** L'étape ouverte d'emblée : la plus chargée, la première en cas d'égalité. */
  protected readonly busiestStep = computed(() => {
    const steps = this.steps();
    const counts = steps.map((step) => Number.parseInt(step.state, 10));
    return steps[counts.indexOf(Math.max(0, ...counts))]?.id ?? '';
  });

  /** Première étape : demandé ; dernière : vérifié ; entre les deux : reçu. */
  protected readonly evidence = computed<EvidenceItem[]>(() => {
    const stages = this.register().etapes;
    const last = stages.length - 1;
    return this.entries().map((entry) => {
      const index = stages.findIndex((stage) => stage.id === entry.etape);
      return {
        id: entry.id,
        label: entry.intitule,
        detail: `${entry.reference} · ${stages[index]?.libelle ?? entry.etape}`,
        state: index <= 0 ? 'requested' : index === last ? 'verified' : 'collected',
      };
    });
  });

  protected readonly sources = linkedSignal<readonly ReportSource[]>(() => {
    const view = this.view();
    return view.kind === 'report' ? view.sources : [];
  });

  protected readonly tasks = linkedSignal<readonly ReviewTask[]>(() => {
    const view = this.view();
    return view.kind === 'review' ? view.tasks : [];
  });

  protected updateSource({ id, ready }: { id: string; ready: boolean }): void {
    this.sources.update((sources) =>
      sources.map((source) => (source.id === id ? { ...source, ready } : source)),
    );
  }

  protected updateTask({ id, done }: { id: string; done: boolean }): void {
    this.tasks.update((tasks) => tasks.map((task) => (task.id === id ? { ...task, done } : task)));
  }
}

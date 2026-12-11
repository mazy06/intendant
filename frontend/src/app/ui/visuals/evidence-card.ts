import { NgTemplateOutlet } from '@angular/common';
import { Component, TemplateRef, computed, input, signal } from '@angular/core';

import { UiAlert } from '../alert/alert';
import { ReplayOnHover } from '../motion/replay-on-hover';

const stepLabels = {
  terminee: 'Terminée',
  en_attente: 'En attente',
  en_cours: 'En cours',
  bloquee: 'Bloquée',
  a_venir: 'À venir',
  non_requise: 'Non requise',
  non_executee: 'Non exécutée',
} as const;

export interface EvidenceStep {
  readonly code: string;
  readonly libelle: string;
  readonly statut: keyof typeof stepLabels;
}

export interface EvidenceDetail {
  readonly id: string;
  readonly reference?: string;
  readonly title: string;
  readonly origin: string;
  readonly state: string;
  readonly detail: string;
  readonly verified: boolean;
  readonly steps?: readonly EvidenceStep[];
  readonly reason?: string | null;
}

export interface EvidenceDecision {
  readonly reference: string;
  readonly status: string;
  readonly approved: boolean;
  readonly rationale: string;
  readonly sourceIds: readonly string[];
}

@Component({
  selector: 'app-ui-evidence-card',
  imports: [NgTemplateOutlet, ReplayOnHover, UiAlert],
  templateUrl: './evidence-card.html',
  styleUrl: './evidence-card.scss',
})
export class UiEvidenceCard {
  readonly sources = input.required<readonly EvidenceDetail[]>();
  readonly decision = input<EvidenceDecision>();
  readonly showState = input(false);
  readonly checklistActions = input<TemplateRef<{ $implicit: EvidenceDetail }>>();
  readonly checklistDetails = input<TemplateRef<{ $implicit: EvidenceDetail }>>();
  readonly checklistPreview = input<TemplateRef<{ $implicit: EvidenceDetail }>>();
  protected readonly stepLabels = stepLabels;
  protected readonly selected = signal('');
  protected readonly active = computed(() =>
    this.sources().find((source) => source.id === this.selected()),
  );
  protected readonly supportingSources = computed(() =>
    this.sources().filter((source) => this.decision()?.sourceIds.includes(source.id)),
  );

  protected toggleSource(id: string): void {
    this.selected.update((selected) => (selected === id ? '' : id));
  }
}

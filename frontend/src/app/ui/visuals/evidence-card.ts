import { NgTemplateOutlet } from '@angular/common';
import {
  Component,
  TemplateRef,
  afterRenderEffect,
  computed,
  effect,
  input,
  linkedSignal,
  output,
  viewChild,
  ElementRef,
} from '@angular/core';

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
  readonly statusLabel?: string;
  readonly details?: {
    readonly summary?: string;
    readonly reason?: string;
    readonly open: boolean;
  };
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
  readonly initialSelection = input<string | null>(null);
  readonly detailFallback = input<EvidenceDetail>();
  readonly showRecordsHeading = input(true);
  readonly initialScrollTop = input(0);
  readonly scrollPosition = output<number>();
  readonly checklistActions = input<TemplateRef<{ $implicit: EvidenceDetail }>>();
  readonly checklistStepDetails =
    input<TemplateRef<{ $implicit: EvidenceStep; piece: EvidenceDetail }>>();
  readonly checklistPreview = input<TemplateRef<{ $implicit: EvidenceDetail }>>();
  readonly recordsFooter = input<TemplateRef<unknown>>();
  readonly observeRecordsEnd = input(false);
  readonly recordsEnd = output<void>();
  private readonly recordsScroll = viewChild<ElementRef<HTMLElement>>('recordsScroll');
  private readonly recordsSentinel = viewChild<ElementRef<HTMLElement>>('recordsSentinel');
  protected readonly selected = linkedSignal(() => this.initialSelection() ?? '');
  protected readonly active = computed(
    () =>
      this.sources().find((source) => source.id === this.selected()) ??
      (this.detailFallback()?.id === this.selected() ? this.detailFallback() : undefined),
  );
  protected readonly supportingSources = computed(() =>
    this.sources().filter((source) => this.decision()?.sourceIds.includes(source.id)),
  );

  constructor() {
    afterRenderEffect({
      write: () => {
        const root = this.recordsScroll()?.nativeElement;
        const position = this.initialScrollTop();
        if (root && position > 0) root.scrollTop = position;
      },
    });
    effect((onCleanup) => {
      const root = this.recordsScroll()?.nativeElement;
      const sentinel = this.recordsSentinel()?.nativeElement;
      if (!root || !sentinel || typeof IntersectionObserver === 'undefined') return;

      const observer = new IntersectionObserver(
        (entries) => {
          if (
            this.recordsSentinel()?.nativeElement === sentinel &&
            entries.some((entry) => entry.isIntersecting)
          ) {
            this.recordsEnd.emit();
          }
        },
        { root, rootMargin: '0px 0px 120px' },
      );
      observer.observe(sentinel);
      onCleanup(() => observer.disconnect());
    });
  }

  protected toggleSource(id: string): void {
    this.selected.update((selected) => (selected === id ? '' : id));
  }

  protected labelForStep(step: EvidenceStep): string {
    return step.statusLabel ?? stepLabels[step.statut];
  }
}

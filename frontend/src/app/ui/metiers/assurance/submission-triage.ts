import { Component, ViewEncapsulation, computed, input, signal } from '@angular/core';

export type SubmissionChannel = 'email' | 'formulaire' | 'courtier';

export interface InsuranceSubmission {
  readonly id: string;
  readonly client: string;
  readonly risk: string;
  readonly channel: SubmissionChannel;
  readonly missing: readonly string[];
}

const CHANNELS: readonly { id: SubmissionChannel | null; label: string }[] = [
  { id: null, label: 'Tous les canaux' },
  { id: 'email', label: 'Email' },
  { id: 'formulaire', label: 'Formulaire' },
  { id: 'courtier', label: 'Courtier' },
];

/** Qualification des demandes entrantes : origine, risque et pièces manquantes avant tarification. */
@Component({
  selector: 'app-ui-submission-triage',
  host: { class: 'ui-workflow ui-metier' },
  styleUrls: ['../../workflow/workflow.scss', '../metiers.scss'],
  encapsulation: ViewEncapsulation.None,
  template: `
    <div class="metier-summary">
      <span class="workflow-summary"
        >{{ ready() }} sur {{ submissions().length }} prêtes à tarifer</span
      >
      <div class="metier-filters" role="group" aria-label="Canal de la demande">
        @for (option of channels; track option.label) {
          <button
            type="button"
            class="ui-status"
            [class.ui-status-strong]="channel() === option.id"
            [attr.data-channel]="option.id"
            [attr.aria-pressed]="channel() === option.id"
            (click)="channel.set(option.id)"
          >
            {{ option.label }}
          </button>
        }
      </div>
    </div>
    <ul class="metier-list">
      @for (submission of visible(); track submission.id) {
        <li class="ui-panel metier-item">
          <span class="workflow-label">
            <strong>{{ submission.client }}</strong>
            <small>{{ submission.risk }} · {{ channelLabel(submission.channel) }}</small>
          </span>
          <span
            class="ui-status"
            [class.ui-status-success]="!submission.missing.length"
            [class.ui-status-warning]="submission.missing.length"
            >{{ status(submission) }}</span
          >
          @if (submission.missing.length) {
            <small class="metier-compare">À demander · {{ submission.missing.join(', ') }}</small>
          }
        </li>
      } @empty {
        <li class="workflow-empty" role="status">Aucune demande sur ce canal.</li>
      }
    </ul>
  `,
})
export class UiSubmissionTriage {
  readonly submissions = input.required<readonly InsuranceSubmission[]>();

  protected readonly channels = CHANNELS;
  protected readonly channel = signal<SubmissionChannel | null>(null);
  protected readonly visible = computed(() => {
    const channel = this.channel();
    return channel
      ? this.submissions().filter((submission) => submission.channel === channel)
      : this.submissions();
  });
  protected readonly ready = computed(
    () => this.submissions().filter((submission) => !submission.missing.length).length,
  );

  protected channelLabel(channel: SubmissionChannel): string {
    return CHANNELS.find((option) => option.id === channel)?.label ?? channel;
  }

  protected status(submission: InsuranceSubmission): string {
    const missing = submission.missing.length;
    if (!missing) return 'Prête à tarifer';
    return `${missing} pièce${missing > 1 ? 's' : ''} manquante${missing > 1 ? 's' : ''}`;
  }
}

import { Component, computed, input, signal } from '@angular/core';

import { ReplayOnHover } from '../motion/replay-on-hover';

export interface VisualScore {
  readonly id: string;
  readonly name: string;
  readonly category: string;
  readonly value: number;
  readonly status: string;
  readonly tone: 'success' | 'warning' | 'error';
  readonly detail: string;
  readonly summary: string;
}

@Component({
  selector: 'app-ui-score-cards',
  imports: [ReplayOnHover],
  template: `
    <ul class="scores" aria-label="Fiabilité fournisseur">
      @for (score of scores(); track score.id) {
        <li>
          <button
            type="button"
            class="score-card ui-panel"
            appReplayOnHover
            [attr.aria-pressed]="active() === score"
            (click)="selected.set(score.id)"
          >
            <span class="score-heading">
              <span class="score-initial" aria-hidden="true">{{ score.name.charAt(0) }}</span>
              <span class="score-copy">
                <span>{{ score.name }}</span>
                <span class="score-category">{{ score.category }}</span>
              </span>
            </span>
            <span class="score-meter">
              <svg viewBox="0 0 44 44" aria-hidden="true" [class]="score.tone">
                <circle class="track" cx="22" cy="22" r="18" />
                <circle
                  class="value"
                  cx="22"
                  cy="22"
                  r="18"
                  pathLength="100"
                  [style.--score-offset]="100 - score.value"
                />
              </svg>
              <span class="score-reading">
                <span class="score-value">{{ score.value }}&#8239;%</span>
                <span class="score-caption">à l’heure</span>
              </span>
            </span>
            <span class="score-summary">{{ score.summary }}</span>
            <span
              class="ui-status"
              [class.ui-status-success]="score.tone === 'success'"
              [class.ui-status-warning]="score.tone === 'warning'"
              [class.ui-status-error]="score.tone === 'error'"
              >{{ score.status }}</span
            >
          </button>
        </li>
      }
    </ul>
    <div aria-live="polite">
      @for (score of activeScores(); track score.id) {
        <p class="score-detail">{{ score.name }} · {{ score.detail }}</p>
      }
    </div>
  `,
  styleUrl: './score-cards.scss',
})
export class UiScoreCards {
  readonly scores = input.required<readonly VisualScore[]>();
  protected readonly selected = signal('');
  protected readonly active = computed(
    () => this.scores().find((score) => score.id === this.selected()) ?? this.scores()[0],
  );
  protected readonly activeScores = computed(() => {
    const score = this.active();
    return score ? [score] : [];
  });
}

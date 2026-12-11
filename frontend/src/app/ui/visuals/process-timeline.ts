import { Component, computed, input, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';

import { ReplayOnHover } from '../motion/replay-on-hover';

export interface ProcessStep {
  readonly id: string;
  readonly title: string;
  readonly state: string;
  readonly tone?: 'success' | 'warning' | 'error';
  readonly detail: string;
  readonly trace: string;
}

@Component({
  selector: 'app-ui-process-timeline',
  imports: [MatButtonModule, ReplayOnHover],
  template: `
    <div class="timeline">
      <ol class="steps" aria-label="Étapes">
        @for (step of steps(); track step.id) {
          <li>
            <button
              mat-button
              type="button"
              [attr.aria-current]="step === active() ? 'step' : null"
              (click)="selected.set(step.id)"
            >
              <span class="marker" aria-hidden="true"></span>
              <span>{{ step.title }}</span>
            </button>
          </li>
        }
      </ol>

      <div aria-live="polite" appReplayOnHover>
        @for (step of activeSteps(); track step.id) {
          <div class="detail ui-panel ui-motion-card">
            <div class="detail-heading">
              <h3>{{ step.title }}</h3>
              <span
                class="ui-status"
                [class.ui-status-success]="step.tone === 'success'"
                [class.ui-status-warning]="step.tone === 'warning'"
                [class.ui-status-error]="step.tone === 'error'"
                >{{ step.state }}</span
              >
            </div>
            <p>{{ step.detail }}</p>
            <p class="trace">{{ step.trace }}</p>
          </div>
        }
      </div>
    </div>
  `,
  styleUrl: './process-timeline.scss',
})
export class UiProcessTimeline {
  readonly steps = input.required<readonly ProcessStep[]>();
  readonly initialStep = input('');
  protected readonly selected = signal('');
  protected readonly active = computed(
    () =>
      this.steps().find((step) => step.id === (this.selected() || this.initialStep())) ??
      this.steps()[0],
  );
  protected readonly activeSteps = computed(() => {
    const active = this.active();
    return active ? [active] : [];
  });
}

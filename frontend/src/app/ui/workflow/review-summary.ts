import { Component, ViewEncapsulation, computed, input, output } from '@angular/core';
import { MatCheckboxModule } from '@angular/material/checkbox';

export interface ReviewShare {
  label: string;
  weight: number;
}

export interface ReviewTask {
  id: string;
  label: string;
  done: boolean;
}

const tones = ['#191919', '#777', '#b7b7b7', '#dedede'];

@Component({
  selector: 'app-ui-review-summary',
  imports: [MatCheckboxModule],
  host: { class: 'ui-workflow' },
  styleUrl: './workflow.scss',
  encapsulation: ViewEncapsulation.None,
  template: `
    <div class="workflow-split">
      <div>
        <p class="workflow-caption">{{ allocationLabel() }}</p>
        <div class="workflow-allocation">
          <div class="workflow-donut" [style.background]="gradient()">
            <span class="workflow-number">{{ allocationTotal() }}</span>
          </div>
          <dl class="workflow-figures">
            @for (share of shares(); track share.label; let index = $index) {
              <div>
                <dt>
                  <span class="workflow-swatch" [style.background]="tone(index)"></span
                  >{{ share.label }}
                </dt>
                <dd class="workflow-number">{{ percent(share.weight) }}</dd>
              </div>
            } @empty {
              <div><dt>Aucune répartition</dt></div>
            }
          </dl>
        </div>
      </div>
      <div class="ui-panel workflow-sheet">
        <div class="workflow-toolbar">
          <div class="workflow-label">
            <span>{{ title() }}</span>
            <small
              ><time [attr.datetime]="dateTime()">{{ dateLabel() }}</time> ·
              {{ attendees() }}</small
            >
          </div>
          <span
            class="ui-status"
            [class.ui-status-success]="tasks().length > 0 && completed() === tasks().length"
            role="status"
            >{{ completed() }} / {{ tasks().length }} prêtes</span
          >
        </div>
        <ul class="workflow-list">
          @for (task of tasks(); track task.id) {
            <li class="workflow-check-row">
              <mat-checkbox
                [checked]="task.done"
                (change)="taskChanged.emit({ id: task.id, done: $event.checked })"
                >{{ task.label }}</mat-checkbox
              >
            </li>
          } @empty {
            <li class="workflow-empty">Aucune tâche.</li>
          }
        </ul>
      </div>
    </div>
  `,
})
export class UiReviewSummary {
  readonly allocationLabel = input.required<string>();
  readonly allocationTotal = input.required<string>();
  readonly shares = input.required<readonly ReviewShare[]>();
  readonly title = input.required<string>();
  readonly dateTime = input.required<string>();
  readonly dateLabel = input.required<string>();
  readonly attendees = input.required<string>();
  readonly tasks = input.required<readonly ReviewTask[]>();
  readonly taskChanged = output<{ id: string; done: boolean }>();

  protected readonly completed = computed(() => this.tasks().filter((task) => task.done).length);
  private readonly totalWeight = computed(() =>
    this.shares().reduce((sum, share) => sum + share.weight, 0),
  );
  private readonly percentage = new Intl.NumberFormat('fr-FR', {
    style: 'percent',
    maximumFractionDigits: 1,
  });
  protected readonly gradient = computed(() => {
    let end = 0;
    const stops = this.shares().map((share, index) => {
      const start = end;
      end += this.fraction(share.weight) * 100;
      return `${this.tone(index)} ${start}% ${end}%`;
    });
    return end > 0 ? `conic-gradient(${stops.join(', ')})` : 'var(--line)';
  });

  protected percent(weight: number): string {
    return this.percentage.format(this.fraction(weight));
  }

  protected tone(index: number): string {
    return tones[index % tones.length];
  }

  private fraction(weight: number): number {
    return this.totalWeight() > 0 ? weight / this.totalWeight() : 0;
  }
}

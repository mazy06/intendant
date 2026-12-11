import { Component, ViewEncapsulation, computed, input, output } from '@angular/core';
import { MatCheckboxModule } from '@angular/material/checkbox';

export interface ReportSource {
  id: string;
  label: string;
  detail: string;
  ready: boolean;
}

export interface ReportFigure {
  label: string;
  value: string;
}

@Component({
  selector: 'app-ui-report-preview',
  imports: [MatCheckboxModule],
  host: { class: 'ui-workflow' },
  styleUrl: './workflow.scss',
  encapsulation: ViewEncapsulation.None,
  template: `
    <div class="workflow-split">
      <div>
        <p class="workflow-caption">Sources validées</p>
        <ul class="workflow-list">
          @for (source of sources(); track source.id) {
            <li class="workflow-check-row">
              <mat-checkbox
                [checked]="source.ready"
                (change)="sourceChanged.emit({ id: source.id, ready: $event.checked })"
              >
                <span class="workflow-label">
                  <span>{{ source.label }}</span>
                  <small>{{ source.detail }}</small>
                </span>
              </mat-checkbox>
            </li>
          } @empty {
            <li class="workflow-empty">Aucune source.</li>
          }
        </ul>
      </div>
      <div class="ui-panel workflow-sheet">
        <div class="workflow-toolbar">
          <div class="workflow-label">
            <span>{{ title() }}</span>
            <small>{{ period() }}</small>
          </div>
          <span
            class="ui-status"
            [class.ui-status-success]="ready()"
            [class.ui-status-warning]="!ready()"
            role="status"
          >
            {{ ready() ? 'Prêt' : 'Brouillon' }}
          </span>
        </div>
        <dl class="workflow-figures">
          @for (figure of figures(); track figure.label) {
            <div>
              <dt>{{ figure.label }}</dt>
              <dd class="workflow-number">{{ figure.value }}</dd>
            </div>
          }
          <div class="workflow-total">
            <dt>{{ total().label }}</dt>
            <dd class="workflow-number">{{ total().value }}</dd>
          </div>
        </dl>
      </div>
    </div>
  `,
})
export class UiReportPreview {
  readonly title = input.required<string>();
  readonly period = input.required<string>();
  readonly sources = input.required<readonly ReportSource[]>();
  readonly figures = input.required<readonly ReportFigure[]>();
  readonly total = input.required<ReportFigure>();
  readonly sourceChanged = output<{ id: string; ready: boolean }>();

  protected readonly ready = computed(
    () => this.sources().length > 0 && this.sources().every((source) => source.ready),
  );
}

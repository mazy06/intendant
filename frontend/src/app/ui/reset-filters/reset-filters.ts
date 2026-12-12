import { Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';

@Component({
  selector: 'app-ui-reset-filters',
  imports: [MatButtonModule],
  template: `
    <button
      matIconButton
      type="button"
      aria-label="Réinitialiser les filtres"
      title="Réinitialiser les filtres"
      [disabled]="disabled()"
      (click)="resetRequested.emit()"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 5v5h5m-4.3 0a7.5 7.5 0 1 1 1.15 7" />
      </svg>
    </button>
  `,
  styles: `
    :host {
      display: inline-flex;
    }

    svg {
      display: block;
      inline-size: 1.1rem;
      margin-inline: auto;
      fill: none;
      stroke: currentColor;
      stroke-width: 1.65;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
  `,
})
export class UiResetFilters {
  readonly disabled = input(false);
  readonly resetRequested = output<void>();
}

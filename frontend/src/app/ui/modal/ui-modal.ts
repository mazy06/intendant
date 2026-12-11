import { Component, input } from '@angular/core';
import { MatDialogConfig, MatDialogModule } from '@angular/material/dialog';

export const UI_MODAL_OPTIONS = {
  width: '23rem',
  maxWidth: 'calc(100vw - 1.5rem)',
  maxHeight: 'calc(100dvh - 1.5rem)',
  minWidth: 0,
  panelClass: 'ui-modal-panel',
  backdropClass: 'ui-modal-backdrop',
  enterAnimationDuration: 160,
  exitAnimationDuration: 120,
} satisfies MatDialogConfig;

@Component({
  selector: 'app-ui-modal',
  imports: [MatDialogModule],
  template: `
    <h2 mat-dialog-title class="modal-title">{{ title() }}</h2>
    <mat-dialog-content class="modal-content">
      <ng-content />
    </mat-dialog-content>
    <mat-dialog-actions align="end" class="modal-actions">
      <ng-content select="[modalActions]" />
    </mat-dialog-actions>
  `,
  styleUrl: './ui-modal.scss',
})
export class UiModal {
  readonly title = input.required<string>();
}

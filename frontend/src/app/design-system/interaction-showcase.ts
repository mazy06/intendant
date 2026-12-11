import { Component, TemplateRef, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatMenuModule } from '@angular/material/menu';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { MatTooltipModule } from '@angular/material/tooltip';

import { UI_MODAL_OPTIONS, UiModal } from '../ui/modal/ui-modal';

@Component({
  selector: 'app-interaction-showcase',
  imports: [
    MatButtonModule,
    MatDialogModule,
    MatMenuModule,
    MatProgressBarModule,
    MatSnackBarModule,
    MatTooltipModule,
    UiModal,
  ],
  templateUrl: './interaction-showcase.html',
  styleUrl: './interaction-showcase.scss',
})
export class InteractionShowcase {
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  protected readonly progress = signal(35);
  protected readonly processing = signal(false);

  protected openDetails(details: TemplateRef<unknown>): void {
    this.dialog.open(details, UI_MODAL_OPTIONS);
  }

  protected showNotification(): void {
    this.snackBar.open('Contrôle terminé.', 'Fermer', { duration: 5000 });
  }

  protected advance(): void {
    this.progress.update((current) => Math.min(current + 15, 100));
  }
}

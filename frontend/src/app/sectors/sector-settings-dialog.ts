import { Component, inject, linkedSignal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';

import { UiAlert } from '../ui/alert/alert';
import { UiModal } from '../ui/modal/ui-modal';
import { UiViewState } from '../ui/view-state/view-state';
import { WorkspaceSectors } from '../workspace/workspace-sectors';
import { activitySectors } from './activity-sectors';

/** Choix du secteur de l'unité active, ouvert depuis l'en-tête de « Secteurs et métiers ». */
@Component({
  selector: 'app-sector-settings-dialog',
  imports: [
    MatButtonModule,
    MatDialogModule,
    MatFormFieldModule,
    MatSelectModule,
    UiAlert,
    UiModal,
    UiViewState,
  ],
  templateUrl: './sector-settings-dialog.html',
  styleUrl: './sector-settings-dialog.scss',
})
export class SectorSettingsDialog {
  protected readonly workspace = inject(WorkspaceSectors);
  protected readonly sectors = activitySectors;
  protected readonly choice = linkedSignal({
    source: this.workspace.active,
    computation: (unit) => unit?.choix ?? '',
  });

  protected sectorName(id: string | null): string {
    return this.sectors.find((sector) => sector.id === id)?.name ?? 'Modules par défaut';
  }

  protected save(unit: string): void {
    void this.workspace.save(unit, this.choice() || null);
  }
}

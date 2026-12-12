import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import {
  MAT_DIALOG_DATA,
  MatDialog,
  MatDialogModule,
  MatDialogRef,
} from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';

import { Api } from '../api/api';
import { importerPieceLocale } from '../api/fn/documents/importer-piece-locale';
import { lireSourceFactures } from '../api/fn/documents/lire-source-factures';
import { modifierSourceFactures } from '../api/fn/documents/modifier-source-factures';
import { synchroniserSourceFactures } from '../api/fn/documents/synchroniser-source-factures';
import { IntakeInput } from '../api/models/intake-input';
import { IntakeState } from '../api/models/intake-state';
import { UiAlert } from '../ui/alert/alert';
import { UI_MODAL_OPTIONS, UiModal } from '../ui/modal/ui-modal';
import { UiViewState } from '../ui/view-state/view-state';
import { IntakeFolderData, IntakeFolderDialog } from './intake-folder-dialog';

type DirectoryPickerWindow = Window & {
  showDirectoryPicker?: (options: { mode: 'read' }) => Promise<FileSystemDirectoryHandle>;
};

interface LocalSelection {
  name: string;
  files: File[];
}

const LOCAL_MAX_BYTES = 20 * 1024 * 1024;
const DOCUMENT_EXTENSION = /\.(pdf|xml|png|jpe?g|tiff?)$/i;

export interface IntakeDialogData {
  unit: string;
  onSync: () => void;
}

@Component({
  selector: 'app-intake-sources-dialog',
  imports: [
    MatButtonModule,
    MatDialogModule,
    MatFormFieldModule,
    MatSelectModule,
    UiAlert,
    UiModal,
    UiViewState,
  ],
  templateUrl: './intake-sources-dialog.html',
  styleUrl: './intake-sources-dialog.scss',
})
export class IntakeSourcesDialog {
  private readonly api = inject(Api);
  private readonly data = inject<IntakeDialogData>(MAT_DIALOG_DATA);
  private readonly dialogs = inject(MatDialog);
  private readonly dialog = inject(MatDialogRef<IntakeSourcesDialog>);
  protected readonly state = signal<IntakeState | null>(null);
  protected readonly kind = signal<IntakeInput['type'] | null>(null);
  protected readonly local = signal<LocalSelection | null>(null);
  protected readonly picking = signal(false);
  protected readonly target = signal('');
  protected readonly folder = signal('');
  protected readonly busy = signal(false);
  protected readonly message = signal('');
  protected readonly error = signal('');
  protected readonly providers: readonly {
    type: IntakeInput['type'];
    label: string;
    icon?: string;
  }[] = [
    { type: 'dossier', label: 'Dossier local' },
    { type: 'google-drive', label: 'Google Drive', icon: 'google-drive' },
    { type: 'sharepoint', label: 'SharePoint', icon: 'sharepoint' },
    { type: 'onedrive', label: 'OneDrive', icon: 'onedrive' },
    { type: 'sftp', label: 'Serveur SFTP' },
  ];
  protected readonly providerLabel = computed(
    () => this.providers.find((provider) => provider.type === this.kind())?.label,
  );
  protected readonly savedLabel = computed(() => {
    const source = this.state()?.source;
    return this.providers.find((provider) => provider.type === source?.type)?.label;
  });
  protected readonly sftpPath = computed(() => {
    const root = this.profiles().find((profile) => profile.id === this.target())?.racine ?? '/';
    return this.folder() ? `${root.replace(/\/$/, '')}/${this.folder()}` : root;
  });
  protected readonly profiles = computed(
    () => this.state()?.profils.filter((item) => item.type === this.kind()) ?? [],
  );
  protected readonly validTarget = computed(() =>
    this.profiles().some((profile) => profile.id === this.target()),
  );
  protected readonly saved = computed(() => {
    const source = this.state()?.source;
    return (
      !!source &&
      source.type === this.kind() &&
      source.cible === this.target() &&
      (source.dossier ?? '') === this.folder()
    );
  });

  constructor() {
    void this.load(this.data.unit || undefined);
  }

  protected async load(unit?: string): Promise<void> {
    await this.run(async () =>
      this.setState(await this.api.invoke(lireSourceFactures, { uo: unit })),
    );
  }

  protected select(kind: IntakeInput['type'], input: HTMLInputElement): void {
    if (kind === 'dossier') {
      void this.pickLocal(input);
      return;
    }
    this.kind.set(kind);
    this.local.set(null);
    const saved = this.state()?.source;
    this.target.set(saved?.type === kind ? saved.cible : '');
    this.folder.set(saved?.type === kind ? (saved.dossier ?? '') : '');
    this.message.set('');
    this.error.set('');
  }

  private async pickLocal(input: HTMLInputElement): Promise<void> {
    if (!this.state()?.modifiable || this.busy() || this.picking()) return;
    const browser: DirectoryPickerWindow = window;
    if (!browser.showDirectoryPicker) {
      input.click();
      return;
    }
    this.picking.set(true);
    try {
      const directory = await browser.showDirectoryPicker({ mode: 'read' });
      const files: File[] = [];
      for await (const entry of directory.values()) {
        if (entry.kind === 'file' && DOCUMENT_EXTENSION.test(entry.name)) {
          files.push(await (entry as FileSystemFileHandle).getFile());
        }
      }
      this.selectLocal(directory.name, files);
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') return;
      if (error instanceof DOMException && error.name === 'SecurityError') {
        input.click();
        return;
      }
      this.error.set('Impossible de lire ce dossier.');
    } finally {
      this.picking.set(false);
    }
  }

  protected pickFromInput(input: HTMLInputElement): void {
    const files = Array.from(input.files ?? []);
    input.value = '';
    const name = files[0]?.webkitRelativePath.split('/')[0];
    if (name) {
      this.selectLocal(
        name,
        files.filter(
          (file) =>
            file.webkitRelativePath.split('/').length === 2 && DOCUMENT_EXTENSION.test(file.name),
        ),
      );
    }
  }

  private selectLocal(name: string, files: File[]): void {
    this.kind.set('dossier');
    this.target.set('');
    this.folder.set('');
    this.local.set({ name, files });
    this.message.set('');
    this.error.set('');
  }

  protected async importLocal(): Promise<void> {
    const state = this.state();
    const folder = this.local();
    if (!state?.uo || !state.modifiable || !folder?.files.length) return;
    const uo = state.uo;
    const totals: Record<string, number> = {};
    await this.run(async () => {
      try {
        for (const file of folder.files) {
          if (file.size > LOCAL_MAX_BYTES) {
            totals['refuse'] = (totals['refuse'] ?? 0) + 1;
            continue;
          }
          const result = await this.api.invoke(importerPieceLocale, {
            uo,
            nom: file.name,
            body: file.slice(),
          });
          for (const [outcome, count] of Object.entries(result.bilan)) {
            totals[outcome] = (totals[outcome] ?? 0) + count;
          }
        }
      } finally {
        const { admis = 0, doublon = 0, refuse = 0, attente = 0, ignore = 0, erreur = 0 } = totals;
        if (Object.keys(totals).length) {
          this.message.set(
            `Import · ${admis} admis · ${doublon} doublon(s) · ${refuse} refusé(s) · ${attente} en attente · ${ignore} ignoré(s) · ${erreur} en erreur.`,
          );
        }
        if (admis) this.data.onSync();
      }
    });
  }

  protected selectProfile(profile: string): void {
    const saved = this.state()?.source;
    this.target.set(profile);
    this.folder.set(saved?.cible === profile ? (saved.dossier ?? '') : '');
    this.message.set('');
  }

  protected chooseSftpFolder(): void {
    const state = this.state();
    if (!state?.uo || !state.modifiable || this.busy()) return;
    this.dialogs
      .open<IntakeFolderDialog, IntakeFolderData, string>(IntakeFolderDialog, {
        ...UI_MODAL_OPTIONS,
        width: '29rem',
        data: {
          unit: state.uo,
          profile: this.target(),
          folder: this.folder(),
        },
      })
      .afterClosed()
      .subscribe((selected) => {
        if (selected === undefined) return;
        this.folder.set(selected);
        this.message.set('');
        this.error.set('');
      });
  }

  protected async save(): Promise<void> {
    const state = this.state();
    const kind = this.kind();
    if (!state?.uo || !state.modifiable || !kind || this.saved() || !this.validTarget()) return;
    const uo = state.uo;
    await this.run(async () => {
      this.setState(
        await this.api.invoke(modifierSourceFactures, {
          uo,
          body: { type: kind, cible: this.target(), dossier: this.folder() || undefined },
        }),
      );
      this.message.set('Source enregistrée.');
    });
  }

  protected async sync(): Promise<void> {
    const state = this.state();
    if (!state?.uo || !state.modifiable || !state.source || (this.kind() && !this.saved())) return;
    const uo = state.uo;
    await this.run(async () => {
      const result = await this.api.invoke(synchroniserSourceFactures, { uo });
      const { admis = 0, doublon = 0, refuse = 0, attente = 0, ignore = 0 } = result.bilan;
      this.message.set(
        `Relève terminée · ${admis} admis · ${doublon} doublon(s) · ${refuse} refusé(s) · ${attente} en attente · ${ignore} ignoré(s).`,
      );
      this.data.onSync();
    });
  }

  private setState(state: IntakeState): void {
    this.state.set(state);
    this.kind.set(null);
    this.local.set(null);
    this.target.set('');
    this.folder.set('');
  }

  private async run(action: () => Promise<void>): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.dialog.disableClose = true;
    this.error.set('');
    this.message.set('');
    try {
      await action();
    } catch (error) {
      this.error.set(
        error instanceof HttpErrorResponse && typeof error.error?.detail === 'string'
          ? error.error.detail
          : 'La configuration ou la relève est momentanément indisponible.',
      );
    } finally {
      this.dialog.disableClose = false;
      this.busy.set(false);
    }
  }
}

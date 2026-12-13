import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';

import { Api } from '../api/api';
import { listerDossiersSourceFactures } from '../api/fn/documents/lister-dossiers-source-factures';
import { IntakeFolders } from '../api/models/intake-folders';
import { UiAlert } from '../ui/alert/alert';
import { UiModal } from '../ui/modal/ui-modal';

export interface IntakeFolderData {
  unit: string;
  profile: string;
  folder: string;
}

@Component({
  selector: 'app-intake-folder-dialog',
  imports: [MatButtonModule, MatDialogModule, MatFormFieldModule, MatInputModule, UiAlert, UiModal],
  templateUrl: './intake-folder-dialog.html',
  styleUrl: './intake-folder-dialog.scss',
})
export class IntakeFolderDialog {
  private readonly api = inject(Api);
  protected readonly data = inject<IntakeFolderData>(MAT_DIALOG_DATA);
  protected readonly dialog = inject(MatDialogRef<IntakeFolderDialog, string>);
  protected readonly listing = signal<IntakeFolders | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly output = signal('');

  constructor() {
    void this.open(this.data.folder);
  }

  protected async open(folder: string): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    try {
      this.listing.set(
        await this.api.invoke(listerDossiersSourceFactures, {
          uo: this.data.unit,
          type: 'sftp',
          connexion: this.data.profile,
          chemin: folder,
        }),
      );
    } catch (error) {
      this.error.set(
        error instanceof HttpErrorResponse && typeof error.error?.detail === 'string'
          ? error.error.detail
          : 'Impossible de consulter ce dossier.',
      );
    } finally {
      this.busy.set(false);
    }
  }

  protected parent(): void {
    const current = this.listing()?.dossier;
    if (current) void this.open(current.split('/').slice(0, -1).join('/'));
  }

  protected execute(event: SubmitEvent, field: HTMLInputElement): void {
    event.preventDefault();
    const [command, rest] = field.value.trim().split(/\s+/, 2);
    const argument = rest ? field.value.trim().slice(command.length).trim() : '';
    const current = this.listing();
    if (!current || !command) return;
    field.value = '';
    if (command === 'pwd' && !argument) {
      this.output.set(current.chemin);
      return;
    }
    if (command === 'ls' && !argument) {
      this.output.set('');
      void this.open(current.dossier);
      return;
    }
    if (command === 'cd' && argument) {
      this.changeFolder(current, argument);
      return;
    }
    this.output.set('Commandes de navigation disponibles : ls, pwd, cd <dossier>.');
  }

  private changeFolder(current: IntakeFolders, argument: string): void {
    const root = current.dossier
      ? current.chemin.slice(0, -current.dossier.length - 1)
      : current.chemin.replace(/\/$/, '');
    const absolute = argument.startsWith('/');
    if (absolute && argument !== '/' && argument !== root && !argument.startsWith(root + '/')) {
      this.output.set('Ce chemin se trouve en dehors de la racine autorisée.');
      return;
    }
    const relative = absolute ? argument.slice(root.length) : argument;
    const parts = absolute ? [] : current.dossier.split('/').filter(Boolean);
    for (const part of relative.split('/').filter(Boolean)) {
      if (part === '..') parts.pop();
      else if (part !== '.') parts.push(part);
    }
    this.output.set('');
    void this.open(parts.join('/'));
  }
}

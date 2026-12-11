import { Component, TemplateRef, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';

import { UI_MODAL_OPTIONS, UiModal } from '../ui/modal/ui-modal';

const prompts = {
  information: {
    title: 'Détails du contrôle',
    message: 'La référence FAC-0142 et le montant de la facture ont été vérifiés.',
    action: '',
  },
  confirmation: {
    title: 'Valider le contrôle ?',
    message: 'Le dossier sera marqué comme prêt pour la revue.',
    action: 'Valider',
    done: 'Contrôle validé.',
  },
  destructive: {
    title: 'Supprimer le brouillon ?',
    message: 'Le brouillon et les notes qu’il contient seront supprimés définitivement.',
    action: 'Supprimer',
    done: 'Brouillon de démonstration supprimé.',
  },
};

@Component({
  selector: 'app-modal-showcase',
  imports: [MatButtonModule, MatDialogModule, MatFormFieldModule, MatInputModule, UiModal],
  templateUrl: './modal-showcase.html',
  styleUrl: './modal-showcase.scss',
})
export class ModalShowcase {
  private readonly dialog = inject(MatDialog);
  protected readonly feedback = signal('');
  protected readonly draft = signal('');

  protected openPrompt(template: TemplateRef<unknown>, variant: keyof typeof prompts): void {
    this.feedback.set('');
    const data = prompts[variant];
    this.dialog
      .open<unknown, typeof data & { destructive: boolean }, boolean>(template, {
        ...UI_MODAL_OPTIONS,
        data: { ...data, destructive: variant === 'destructive' },
        role: variant === 'destructive' ? 'alertdialog' : 'dialog',
      })
      .afterClosed()
      .subscribe((confirmed) => {
        if (confirmed && 'done' in data) this.feedback.set(data.done);
      });
  }

  protected openForm(template: TemplateRef<unknown>): void {
    this.feedback.set('');
    this.draft.set('');
    this.dialog
      .open<unknown, unknown, string>(template, { ...UI_MODAL_OPTIONS, autoFocus: 'input' })
      .afterClosed()
      .subscribe((name) => {
        if (name) this.feedback.set(`Dossier renommé « ${name} ».`);
      });
  }
}

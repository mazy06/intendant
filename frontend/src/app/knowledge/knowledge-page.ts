import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';

import { Api } from '../api/api';
import { noterReponseConnaissances } from '../api/fn/connaissances/noter-reponse-connaissances';
import { repondreConnaissances } from '../api/fn/connaissances/repondre-connaissances';
import { KnowledgeReply } from '../api/models/knowledge-reply';
import { UiViewState } from '../ui/view-state/view-state';
import { WorkspaceSectors } from '../workspace/workspace-sectors';

@Component({
  selector: 'app-knowledge-page',
  imports: [
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    UiViewState,
  ],
  templateUrl: './knowledge-page.html',
  styleUrl: './knowledge-page.scss',
})
export class KnowledgePage {
  private readonly api = inject(Api);
  private readonly sectors = inject(WorkspaceSectors, { optional: true });
  protected question = '';
  protected language: 'fr' | 'de' = 'fr';
  protected readonly reply = signal<KnowledgeReply | null>(null);
  protected readonly loading = signal(false);
  protected readonly error = signal('');
  protected readonly feedback = signal<'idle' | 'pending' | 'saved' | 'error'>('idle');
  protected readonly examples = {
    fr: [
      'Comment remplacer un badge perdu ?',
      'Comment réserver le poste de test en atelier ?',
      'Comment réserver une place au parking du siège ?',
    ],
    de: [
      'Wann muss ich den Urlaubsantrag stellen?',
      'Was muss ich tun, wenn mein Werksausweis verloren geht?',
      'Ist das Werk an einem bestimmten Freitag im Mai geschlossen?',
    ],
  };

  protected suggest(question: string, field: HTMLTextAreaElement): void {
    this.question = question;
    field.focus();
  }

  protected async ask(): Promise<void> {
    const question = this.question.trim();
    if (!question || question.length > 420 || this.loading()) return;
    this.loading.set(true);
    this.reply.set(null);
    this.error.set('');
    this.feedback.set('idle');
    try {
      const unit = this.sectors?.active();
      this.reply.set(
        await this.api.invoke(repondreConnaissances, {
          body: { question, langue: this.language, ...(unit && { uo: unit.uo }) },
        }),
      );
    } catch {
      this.error.set('L’assistant est momentanément indisponible pour ce compte.');
    } finally {
      this.loading.set(false);
    }
  }

  protected async rate(reply: KnowledgeReply, useful: boolean): Promise<void> {
    this.feedback.set('pending');
    try {
      await this.api.invoke(noterReponseConnaissances, {
        body: { reponse_id: reply.reponse_id, utile: useful },
      });
      if (this.reply() === reply) this.feedback.set('saved');
    } catch {
      if (this.reply() === reply) this.feedback.set('error');
    }
  }
}

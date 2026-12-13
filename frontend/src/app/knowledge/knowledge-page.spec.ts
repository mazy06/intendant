import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { Api } from '../api/api';
import { noterReponseConnaissances } from '../api/fn/connaissances/noter-reponse-connaissances';
import { repondreConnaissances } from '../api/fn/connaissances/repondre-connaissances';
import { KnowledgePage } from './knowledge-page';

describe('KnowledgePage', () => {
  it('préremplit une question exemple et rend le focus au champ sans lancer la recherche', async () => {
    const invoke = vi.fn();
    TestBed.configureTestingModule({ providers: [{ provide: Api, useValue: { invoke } }] });
    const fixture = TestBed.createComponent(KnowledgePage);
    await fixture.whenStable();
    const root: HTMLElement = fixture.nativeElement;
    root.querySelector<HTMLButtonElement>('.example')!.click();
    await fixture.whenStable();
    const field = root.querySelector('textarea')!;
    expect(field.value).toBe('Comment remplacer un badge perdu ?');
    expect(root.ownerDocument.activeElement).toBe(field);
    expect(invoke).not.toHaveBeenCalled();
  });

  it('affiche le passage cité et enregistre le retour', async () => {
    const invoke = vi
      .fn()
      .mockResolvedValueOnce({
        reponse_id: 'a'.repeat(32),
        reponse: {
          text: 'Contactez le bureau central.',
          language: 'fr',
          citations: [
            {
              document: 'guide',
              title: 'Guide des badges',
              language: 'fr',
              start: 5,
              excerpt: 'Contactez le bureau central.',
            },
          ],
        },
      })
      .mockResolvedValueOnce(undefined);
    await TestBed.configureTestingModule({
      imports: [KnowledgePage],
      providers: [{ provide: Api, useValue: { invoke } }],
    }).compileComponents();
    const fixture = TestBed.createComponent(KnowledgePage);
    fixture.detectChanges();
    await fixture.whenStable();
    const root: HTMLElement = fixture.nativeElement;
    const field = root.querySelector('textarea')!;
    field.value = 'Comment obtenir un badge ?';
    field.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    root.querySelector('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(invoke).toHaveBeenNthCalledWith(1, repondreConnaissances, {
      body: { question: field.value, langue: 'fr' },
    });
    expect(root.querySelector('summary')?.textContent).toContain('Guide des badges');
    root.querySelector('summary')?.click();
    expect(root.querySelector('details')?.open).toBe(true);
    expect(root.querySelector('mark')?.textContent).toBe('Contactez le bureau central.');
    [...root.querySelectorAll('button')]
      .find((button) => button.textContent?.trim() === 'Utile')
      ?.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(invoke).toHaveBeenNthCalledWith(2, noterReponseConnaissances, {
      body: { reponse_id: 'a'.repeat(32), utile: true },
    });
    expect(root.textContent).toContain('Retour enregistré');
  });
});

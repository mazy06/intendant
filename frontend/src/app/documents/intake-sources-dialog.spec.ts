import { TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';

import { Api } from '../api/api';
import { importerPieceLocale } from '../api/fn/documents/importer-piece-locale';
import { IntakeSourcesDialog } from './intake-sources-dialog';

describe('Sources de synchronisation', () => {
  const unit = 'exemple-france/bu-services';
  const refresh = vi.fn();
  const invoke = vi.fn();

  beforeEach(() => {
    refresh.mockReset();
    invoke.mockReset().mockResolvedValueOnce({
      unites: [unit],
      uo: unit,
      modifiable: true,
      source: { type: 'dossier', cible: '', dossier: null },
      profils: [],
    });
    TestBed.configureTestingModule({
      imports: [IntakeSourcesDialog],
      providers: [
        { provide: Api, useValue: { invoke } },
        { provide: MAT_DIALOG_DATA, useValue: { unit, onSync: refresh } },
        { provide: MatDialogRef, useValue: {} },
      ],
    });
  });

  afterEach(() => vi.unstubAllGlobals());

  it('ouvre le sélecteur système au clic et importe les pièces sélectionnées', async () => {
    const file = new File(['<Invoice/>'], 'facture.xml');
    const picker = vi.fn().mockResolvedValue({
      name: 'Dépôt factures',
      async *values() {
        yield { name: file.name, kind: 'file', getFile: async () => file };
      },
    });
    vi.stubGlobal('showDirectoryPicker', picker);
    invoke.mockResolvedValueOnce({ bilan: { admis: 1 } });

    const fixture = TestBed.createComponent(IntakeSourcesDialog);
    await fixture.whenStable();
    const view: HTMLElement = fixture.nativeElement;
    const local = view.querySelector<HTMLButtonElement>('.provider')!;
    expect(local.getAttribute('aria-pressed')).toBe('false');
    expect(view.textContent).not.toContain('Choisir un dossier');

    local.click();
    expect(picker).toHaveBeenCalledExactlyOnceWith({ mode: 'read' });
    await fixture.whenStable();
    expect(local.getAttribute('aria-pressed')).toBe('true');
    expect(view.querySelector('code')?.textContent).toBe('Dépôt factures');
    expect(invoke).toHaveBeenCalledTimes(1);

    const importButton = Array.from(view.querySelectorAll('button')).find(
      (button) => button.textContent?.trim() === 'Importer les pièces',
    )!;
    importButton.click();
    await fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(importerPieceLocale, {
      uo: unit,
      nom: file.name,
      body: expect.any(Blob),
    });
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it('ne sélectionne aucune source quand le sélecteur est annulé', async () => {
    vi.stubGlobal(
      'showDirectoryPicker',
      vi.fn().mockRejectedValue(new DOMException('', 'AbortError')),
    );
    const fixture = TestBed.createComponent(IntakeSourcesDialog);
    await fixture.whenStable();
    const view: HTMLElement = fixture.nativeElement;
    const local = view.querySelector<HTMLButtonElement>('.provider')!;
    local.click();
    await fixture.whenStable();
    expect(local.getAttribute('aria-pressed')).toBe('false');
    expect(view.querySelector('code')).toBeNull();
  });
});

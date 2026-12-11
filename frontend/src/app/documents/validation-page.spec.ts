import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { Api } from '../api/api';
import { deciderValidation } from '../api/fn/validations/decider-validation';
import { lireValidation } from '../api/fn/validations/lire-validation';
import { listerValidations } from '../api/fn/validations/lister-validations';
import { ValidationPage } from './validation-page';

const pdfMock = vi.hoisted(() => ({ getDocument: vi.fn(), GlobalWorkerOptions: {} }));
vi.mock('pdfjs-dist', () => pdfMock);

describe('Validations', () => {
  afterEach(() => vi.restoreAllMocks());

  it('ouvre une pièce et soumet la correction motivée avec la version affichée', async () => {
    const fillRect = vi.fn();
    const context = { save: vi.fn(), restore: vi.fn(), fillRect, strokeRect: vi.fn() };
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(
      context as unknown as CanvasRenderingContext2D,
    );
    const getPage = vi.fn().mockResolvedValue({
      getViewport: () => ({ width: 600, height: 800 }),
      render: () => ({ promise: Promise.resolve(), cancel: vi.fn() }),
    });
    pdfMock.getDocument.mockReturnValue({
      promise: Promise.resolve({ numPages: 2, getPage }),
      destroy: vi.fn().mockResolvedValue(undefined),
    });
    const piece = {
      id: 'document_recu-1',
      reference: 'FAC-0142',
      uo: 'exemple-france',
      type_document: 'facture',
      version: 1,
      motifs: ['confiance_insuffisante'],
      confiance: 0.9,
    };
    const invoke = vi.fn().mockImplementation((operation) => {
      if (operation === listerValidations) {
        return Promise.resolve({
          pieces: invoke.mock.calls.some(([op]) => op === deciderValidation) ? [] : [piece],
          page_suivante: false,
        });
      }
      if (operation === lireValidation) {
        return Promise.resolve({
          ...piece,
          type_mime: 'application/pdf',
          seuil: 0.95,
          champs: { numero: piece.reference },
          champs_modifiables: ['numero'],
          preuves: { numero: { confiance: 0.9, zones: [{ page: 2, boite: [30, 40, 100, 54] }] } },
        });
      }
      if (operation === deciderValidation) {
        return Promise.resolve({ version: 2, statut: 'corrigee' });
      }
      return Promise.resolve(new Blob(['%PDF-1.7'], { type: 'application/pdf' }));
    });
    TestBed.configureTestingModule({
      providers: [
        { provide: Api, useValue: { invoke } },
        provideRouter([
          { path: 'validations', component: ValidationPage },
          { path: 'validations/:id', component: ValidationPage },
        ]),
      ],
    });
    const harness = await RouterTestingHarness.create('/validations');
    await harness.fixture.whenStable();
    const view = harness.routeNativeElement!;
    expect(view.textContent).toContain(piece.reference);

    view.querySelector('a')!.click();
    await harness.fixture.whenStable();
    const detail = harness.routeNativeElement!;
    expect(detail.textContent).toContain('Champs à vérifier');
    expect(detail.textContent).toContain('Confiance insuffisante');
    detail.querySelector<HTMLButtonElement>('.validation-label button')!.click();
    await vi.waitFor(() => {
      harness.detectChanges();
      expect(getPage).toHaveBeenCalledWith(2);
      expect(fillRect).toHaveBeenCalledWith(30, 40, 70, 14);
    });
    const edit = (selector: string, value: string) => {
      const input = detail.querySelector<HTMLTextAreaElement>(selector)!;
      input.value = value;
      input.dispatchEvent(new Event('input'));
      harness.detectChanges();
    };
    const submit = () =>
      detail.querySelector<HTMLButtonElement>('.validation-actions button:last-child')!.click();
    edit('#validation-numero', 'FAC-0142-C');
    submit();
    harness.detectChanges();
    expect(detail.textContent).toContain('Indiquez le motif');
    expect(invoke.mock.calls.some(([op]) => op === deciderValidation)).toBe(false);

    edit('#motif-validation', 'Référence relue sur la facture');
    submit();
    await harness.fixture.whenStable();
    expect(invoke).toHaveBeenCalledWith(deciderValidation, {
      piece_id: piece.id,
      body: {
        version: 1,
        decision: 'valider',
        corrections: { numero: 'FAC-0142-C' },
        motif: 'Référence relue sur la facture',
      },
    });
    expect(harness.routeNativeElement?.textContent).toContain('Aucune pièce à valider');
  });
});

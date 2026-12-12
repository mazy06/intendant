import { signal } from '@angular/core';
import { TestbedHarnessEnvironment } from '@angular/cdk/testing/testbed';
import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import { TestBed } from '@angular/core/testing';
import { MatSelectHarness } from '@angular/material/select/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { Api } from '../api/api';
import { listerPiecesRecues } from '../api/fn/documents/lister-pieces-recues';
import { deciderValidation } from '../api/fn/validations/decider-validation';
import { lireValidation } from '../api/fn/validations/lire-validation';
import { listerValidations } from '../api/fn/validations/lister-validations';
import { WorkspaceSectors } from '../workspace/workspace-sectors';
import { ReceivedPiecesPage } from './received-pieces-page';
import { ValidationPage } from './validation-page';

const pdfMock = vi.hoisted(() => ({ getDocument: vi.fn(), GlobalWorkerOptions: {} }));
vi.mock('pdfjs-dist', () => pdfMock);

describe('Validations', () => {
  afterEach(() => vi.restoreAllMocks());

  it('limite la file à l’unité choisie dans la barre latérale et recharge ses filtres', async () => {
    const active = signal<{ uo: string } | undefined>({ uo: 'exemple-france' });
    const invoke = vi.fn().mockImplementation((_operation, params) =>
      Promise.resolve({
        pieces: [],
        page_suivante: false,
        total_pieces: 0,
        total_pages: 0,
        filtres: params.inclure_filtres ? { unites: [params.perimetre], motifs: [] } : null,
      }),
    );
    TestBed.configureTestingModule({
      providers: [
        { provide: Api, useValue: { invoke } },
        { provide: WorkspaceSectors, useValue: { active } },
        provideRouter([{ path: 'pieces-recues/validations', component: ValidationPage }]),
      ],
    });
    const harness = await RouterTestingHarness.create('/pieces-recues/validations');
    await harness.fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(listerValidations, {
      page: 1,
      perimetre: 'exemple-france',
      inclure_filtres: true,
    });

    active.set({ uo: 'exemple-deutschland' });
    await harness.fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(listerValidations, {
      page: 1,
      perimetre: 'exemple-deutschland',
      inclure_filtres: true,
    });
  });

  it.each(['lien', 'historique', 'décision'])(
    'restaure la vue du tableau au retour par %s',
    async (mode) => {
      const piece = {
        id: 'pièce-2',
        reference: 'FAC-0143',
        uo: 'exemple-france',
        type_document: 'facture',
        type_mime: 'application/octet-stream',
        version: 1,
        motifs: ['changement_iban'],
        champs: {},
        champs_modifiables: [],
        preuves: {},
      };
      let completed = false;
      const invoke = vi.fn().mockImplementation((operation, params) => {
        if (operation === listerValidations) {
          return Promise.resolve({
            pieces:
              params.page === 1
                ? [{ ...piece, id: 'pièce-1', reference: 'FAC-0142' }]
                : completed
                  ? []
                  : [piece],
            page_suivante: params.page === 1 && !completed,
            total_pieces: completed ? 1 : 2,
            total_pages: completed ? 1 : 2,
          });
        }
        if (operation === deciderValidation) {
          completed = true;
          return Promise.resolve({ statut: 'validee', version: 2 });
        }
        return Promise.resolve(piece);
      });
      TestBed.configureTestingModule({
        providers: [
          { provide: Api, useValue: { invoke } },
          provideLocationMocks(),
          provideRouter([
            { path: 'pieces-recues/validations', component: ValidationPage },
            { path: 'pieces-recues/validations/:id', component: ValidationPage },
          ]),
        ],
      });
      const harness = await RouterTestingHarness.create();
      const workspace = harness.fixture.nativeElement as HTMLElement;
      workspace.classList.add('workspace-scroll');
      TestBed.inject(Router).setUpLocationChangeListener();
      await harness.navigateByUrl('/pieces-recues/validations', ValidationPage);
      await harness.fixture.whenStable();
      const view = harness.routeNativeElement!;
      const search = view.querySelector<HTMLInputElement>('input[type=search]')!;
      search.value = 'FAC-01';
      search.dispatchEvent(new Event('input'));
      await vi.waitFor(() => {
        harness.detectChanges();
        expect(view.querySelector('nav button:last-child')).not.toBeNull();
      });
      view.querySelector<HTMLButtonElement>('nav button:last-child')!.click();
      await harness.fixture.whenStable();
      const region = view.querySelector<HTMLElement>('.ui-table-scroll')!;
      region.scrollTop = 470;
      region.scrollLeft = 120;
      region.dispatchEvent(new Event('scroll'));
      harness.detectChanges();
      view.querySelector<HTMLAnchorElement>('.validation-document')!.click();
      await harness.fixture.whenStable();

      const detail = harness.routeNativeElement!;
      workspace.scrollTop = 0;
      if (mode === 'historique') {
        TestBed.inject(Location).back();
        await vi.waitFor(() =>
          expect(harness.routeNativeElement?.querySelector('table')).not.toBeNull(),
        );
      } else {
        const action =
          mode === 'lien' ? '.validation-back' : '.validation-actions button:last-child';
        detail.querySelector<HTMLElement>(action)!.click();
        await harness.fixture.whenStable();
      }

      const returned = harness.routeNativeElement!;
      expect(returned.querySelector<HTMLInputElement>('input[type=search]')?.value).toBe('FAC-01');
      expect(workspace.scrollTop).toBe(0);
      expect(returned.querySelector<HTMLElement>('.ui-table-scroll')?.scrollTop).toBe(470);
      expect(returned.querySelector<HTMLElement>('.ui-table-scroll')?.scrollLeft).toBe(120);
      expect(invoke).toHaveBeenLastCalledWith(
        listerValidations,
        expect.objectContaining({ page: mode === 'décision' ? 1 : 2, reference: 'FAC-01' }),
      );
      if (mode !== 'décision') {
        expect(returned.textContent).toContain('Page 2 sur 2');
        expect(document.activeElement?.textContent).toContain(piece.reference);
      }
    },
  );

  it('combine la référence, l’unité et le motif puis réinitialise la recherche', async () => {
    const piece = {
      id: 'document_recu-1',
      reference: 'FAC-0142',
      uo: 'exemple-france',
      type_document: 'facture',
      motifs: ['changement_iban'],
    };
    const invoke = vi.fn().mockImplementation((_operation, params) =>
      Promise.resolve({
        pieces: params.reference && params.reference !== 'fac-01' ? [] : [piece],
        page_suivante: !params.reference && params.page === 1,
        total_pieces: !params.reference ? 31 : params.reference === 'fac-01' ? 1 : 0,
        total_pages: !params.reference ? 2 : params.reference === 'fac-01' ? 1 : 0,
        filtres: params.inclure_filtres ? { unites: [piece.uo], motifs: piece.motifs } : null,
      }),
    );
    TestBed.configureTestingModule({
      providers: [
        { provide: Api, useValue: { invoke } },
        provideRouter([{ path: 'pieces-recues/validations', component: ValidationPage }]),
      ],
    });
    const harness = await RouterTestingHarness.create('/pieces-recues/validations');
    const loader = TestbedHarnessEnvironment.loader(harness.fixture);
    await harness.fixture.whenStable();
    const view = harness.routeNativeElement!;
    expect(view.textContent).toContain('31 pièces au total');
    expect(view.textContent).toContain('Page 1 sur 2');
    const next = view.querySelector<HTMLButtonElement>('nav button:last-child')!;
    next.click();
    await harness.fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(
      listerValidations,
      expect.objectContaining({ page: 2 }),
    );

    const search = view.querySelector<HTMLInputElement>('input[type=search]')!;
    search.focus();
    search.value = 'fac-01';
    search.dispatchEvent(new Event('input'));
    await vi.waitFor(() =>
      expect(invoke).toHaveBeenLastCalledWith(
        listerValidations,
        expect.objectContaining({ page: 1, reference: 'fac-01' }),
      ),
    );
    expect(document.activeElement).toBe(search);

    const [unit, reason] = await loader.getAllHarnesses(MatSelectHarness);
    await unit.clickOptions({ text: piece.uo });
    await reason.clickOptions({ text: 'IBAN modifié' });
    expect(invoke).toHaveBeenLastCalledWith(listerValidations, {
      page: 1,
      reference: 'fac-01',
      uo: piece.uo,
      motif: 'changement_iban',
      inclure_filtres: undefined,
    });
    expect(view.querySelector('.validation-document')?.getAttribute('href')).toContain(
      'reference=fac-01',
    );

    search.value = 'absente';
    search.dispatchEvent(new Event('input'));
    await vi.waitFor(() => {
      harness.detectChanges();
      expect(view.textContent).toContain('Aucune pièce ne correspond à ces filtres');
    });
    expect(view.querySelector('.validation-table-fill')?.getAttribute('aria-hidden')).toBe('true');
    expect(view.querySelectorAll('tbody tr')).toHaveLength(0);
    expect(view.textContent).toContain('0 pièce au total');
    expect(view.textContent).toContain('0 page');
    const reset = view.querySelector<HTMLButtonElement>(
      '.ui-page-actions [aria-label="Réinitialiser les filtres"]',
    )!;
    expect(reset.closest('app-ui-reset-filters')?.previousElementSibling?.textContent).toContain(
      'Voir les pièces reçues',
    );
    reset.click();
    await harness.fixture.whenStable();
    expect(search.value).toBe('');
    expect(await unit.getValueText()).toBe('Toutes les unités');
    expect(await reason.getValueText()).toBe('Tous les motifs');
    expect(reset.disabled).toBe(true);
  });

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
        const total = invoke.mock.calls.some(([op]) => op === deciderValidation) ? 0 : 1;
        return Promise.resolve({
          pieces: total ? [piece] : [],
          page_suivante: false,
          total_pieces: total,
          total_pages: total,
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
          { path: 'pieces-recues/validations', component: ValidationPage },
          { path: 'pieces-recues/validations/:id', component: ValidationPage },
        ]),
      ],
    });
    const harness = await RouterTestingHarness.create('/pieces-recues/validations');
    await harness.fixture.whenStable();
    const view = harness.routeNativeElement!;
    expect(view.textContent).toContain(piece.reference);

    expect(Array.from(view.querySelectorAll('th'), (cell) => cell.textContent?.trim())).toEqual([
      'Pièce',
      'Unité organisationnelle',
      'Motifs de revue',
    ]);
    view.querySelector<HTMLAnchorElement>('.validation-document')!.click();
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

  it('ouvre la validation et revient sur la pièce traitée même hors de la première page', async () => {
    const piece = {
      id: 'document_recu-1--partie-2',
      reference: 'FAC-0143',
      uo: 'exemple-france',
      type_document: 'facture',
      type_mime: 'application/octet-stream',
    };
    let completed = false;
    const invoke = vi.fn().mockImplementation((operation, params) => {
      if (operation === listerPiecesRecues) {
        return Promise.resolve({
          pieces:
            params.piece_id === piece.id
              ? [
                  {
                    ...piece,
                    source: 'email',
                    validation: completed ? 'validee' : 'en_attente',
                    validation_accessible: !completed,
                    statut: completed ? 'termine' : 'attente_validation',
                    etapes: [
                      { code: 'decision_document', libelle: 'Validation', statut: 'en_attente' },
                    ],
                  },
                ]
              : [],
          page_suivante: false,
        });
      }
      if (operation === lireValidation) {
        return Promise.resolve({
          ...piece,
          version: 1,
          motifs: ['confiance_insuffisante'],
          champs: {},
          champs_modifiables: [],
          preuves: {},
        });
      }
      if (operation === deciderValidation) {
        completed = true;
        return Promise.resolve({ version: 2, statut: 'validee' });
      }
      throw new Error('Opération inattendue');
    });
    TestBed.configureTestingModule({
      providers: [
        { provide: Api, useValue: { invoke } },
        provideRouter([
          { path: 'pieces-recues', component: ReceivedPiecesPage },
          { path: 'pieces-recues/validations/:id', component: ValidationPage },
        ]),
      ],
    });
    const harness = await RouterTestingHarness.create(`/pieces-recues?piece=${piece.id}`);
    await harness.fixture.whenStable();
    const reviewLink = harness.routeNativeElement!.querySelector<HTMLAnchorElement>(
      'a[href*="/validations/"]',
    )!;
    expect(reviewLink.textContent).toContain('Ouvrir la validation');
    reviewLink.click();
    await harness.fixture.whenStable();
    const detail = harness.routeNativeElement!;
    expect(detail.querySelector('a[href*="piece="]')?.getAttribute('href')).toBe(
      `/pieces-recues?piece=${piece.id}`,
    );
    detail.querySelector<HTMLButtonElement>('.validation-actions button:last-child')!.click();
    await harness.fixture.whenStable();
    expect(harness.routeNativeElement?.querySelector('.record-summary')?.textContent).toContain(
      'Validée',
    );
    expect(harness.routeNativeElement?.querySelector('a[href*="/validations/"]')).toBeNull();
    expect(invoke).toHaveBeenCalledWith(listerPiecesRecues, { piece_id: piece.id });
  });

  it('restaure les filtres, les pages et le défilement de Pièces reçues au retour', async () => {
    const piece = {
      id: 'pièce-2',
      reference: 'FAC-0143',
      uo: 'exemple-france',
      source: 'email',
      type_document: 'facture',
      type_mime: 'application/octet-stream',
      statut: 'attente_validation',
      validation_accessible: true,
      etapes: [{ code: 'decision_document', libelle: 'Validation', statut: 'en_attente' }],
    };
    const invoke = vi.fn().mockImplementation((operation, params) => {
      if (operation === listerPiecesRecues) {
        return Promise.resolve({
          pieces: [params.page === 1 ? { ...piece, id: 'pièce-1', reference: 'FAC-0142' } : piece],
          page_suivante: params.page === 1,
          unites: [piece.uo],
        });
      }
      return Promise.resolve({
        ...piece,
        motifs: [],
        champs: {},
        champs_modifiables: [],
        preuves: {},
      });
    });
    TestBed.configureTestingModule({
      providers: [
        { provide: Api, useValue: { invoke } },
        provideRouter([
          { path: 'pieces-recues', component: ReceivedPiecesPage },
          { path: 'pieces-recues/validations/:id', component: ValidationPage },
        ]),
      ],
    });
    const harness = await RouterTestingHarness.create('/pieces-recues');
    await harness.fixture.whenStable();
    const view = harness.routeNativeElement!;
    const search = view.querySelector<HTMLInputElement>('input[type=search]')!;
    search.value = 'FAC-01';
    search.dispatchEvent(new Event('input'));
    await vi.waitFor(() =>
      expect(invoke).toHaveBeenLastCalledWith(
        listerPiecesRecues,
        expect.objectContaining({ reference: 'FAC-01' }),
      ),
    );
    const loader = TestbedHarnessEnvironment.loader(harness.fixture);
    const [unit, status] = await loader.getAllHarnesses(MatSelectHarness);
    await unit.clickOptions({ text: piece.uo });
    await status.clickOptions({ text: 'En attente de validation' });
    view.querySelector<HTMLButtonElement>('.pagination button')!.click();
    await harness.fixture.whenStable();
    view.querySelectorAll<HTMLButtonElement>('.source-row')[1].click();
    const list = view.querySelector<HTMLElement>('.records-scroll')!;
    list.scrollTop = 470;
    list.dispatchEvent(new Event('scroll'));
    harness.detectChanges();
    view.querySelector<HTMLAnchorElement>('a[href*="/validations/"]')!.click();
    await harness.fixture.whenStable();
    harness.routeNativeElement!.querySelector<HTMLAnchorElement>('a[href*="piece="]')!.click();
    await harness.fixture.whenStable();
    const returned = harness.routeNativeElement!;
    expect(returned.querySelector<HTMLInputElement>('input[type=search]')?.value).toBe('FAC-01');
    expect(invoke).toHaveBeenCalledWith(listerPiecesRecues, {
      page: 2,
      reference: 'FAC-01',
      uo: piece.uo,
      statut: 'attente_validation',
    });
    expect(returned.querySelectorAll('.source-row')).toHaveLength(2);
    expect(returned.querySelector<HTMLElement>('.records-scroll')?.scrollTop).toBe(470);
    expect(returned.querySelectorAll('.source-row')[1].getAttribute('aria-pressed')).toBe('true');
    expect(returned.querySelector('.records h3')).toBeNull();
  });
});

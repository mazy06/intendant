import { signal } from '@angular/core';
import { TestbedHarnessEnvironment } from '@angular/cdk/testing/testbed';
import { TestBed } from '@angular/core/testing';
import { MatSelectHarness } from '@angular/material/select/testing';
import { provideRouter } from '@angular/router';

import { Api } from '../api/api';
import { deciderDemandeBrouillon } from '../api/fn/documents/decider-demande-brouillon';
import { lireContexteFournisseur } from '../api/fn/documents/lire-contexte-fournisseur';
import { lirePieceOriginale } from '../api/fn/documents/lire-piece-originale';
import { listerPiecesRecues } from '../api/fn/documents/lister-pieces-recues';
import { WorkspaceSectors } from '../workspace/workspace-sectors';
import { ReceivedPiecesPage } from './received-pieces-page';

const pdfMock = vi.hoisted(() => ({ getDocument: vi.fn(), GlobalWorkerOptions: {} }));
vi.mock('pdfjs-dist', () => pdfMock);

describe('Pièces reçues', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('limite les pièces à l’unité choisie dans la barre latérale et repart à son changement', async () => {
    const active = signal<{ uo: string } | undefined>({ uo: 'exemple-france' });
    const invoke = vi.fn().mockResolvedValue({ pieces: [], page_suivante: false, unites: [] });
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: Api, useValue: { invoke } },
        { provide: WorkspaceSectors, useValue: { active } },
      ],
    });
    const fixture = TestBed.createComponent(ReceivedPiecesPage);
    await fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(listerPiecesRecues, {
      page: 1,
      perimetre: 'exemple-france',
    });

    fixture.componentInstance['selectUnit']('exemple-france/bu-services');
    await fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(listerPiecesRecues, {
      page: 1,
      perimetre: 'exemple-france',
      uo: 'exemple-france/bu-services',
    });

    active.set({ uo: 'exemple-deutschland' });
    await fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(listerPiecesRecues, {
      page: 1,
      perimetre: 'exemple-deutschland',
    });
  });

  it('retrouve les factures hors de la liste et pagine dans l’étape de validation', async () => {
    const first = {
      id: 'document_recu-1',
      reference: 'FAC-1',
      uo: 'exemple-france',
      source: 'depot',
      type_mime: 'image/png',
      type_document: 'facture',
      statut: 'termine',
      validation: 'automatique',
      etapes: [{ code: 'decision_document', libelle: 'Validation', statut: 'terminee' }],
    };
    const second = { ...first, id: 'document_recu-2', reference: 'FAC-2', uo: 'exemple-sud' };
    const third = { ...first, id: 'document_recu-3', reference: 'FAC-3' };
    const tva = 'FR17655830420';
    const observation = (piece: typeof first, nom: string) => ({
      nom,
      tva,
      source: { piece_id: piece.id, reference: piece.reference, uo: piece.uo },
    });
    const initial = {
      tva,
      a_verifier: false,
      lu_le: '2026-12-12T12:00:00Z',
      observations: [observation(first, 'Atelier Nord')],
      page_suivante: false,
    };
    const invoke = vi
      .fn()
      .mockResolvedValueOnce({ pieces: [first], page_suivante: false })
      .mockResolvedValueOnce({
        ...initial,
        a_verifier: true,
        observations: [...initial.observations, observation(second, 'Atelier du Canal')],
        page_suivante: true,
      })
      .mockResolvedValueOnce({
        ...initial,
        observations: [...initial.observations, observation(third, 'Atelier Nord')],
      });
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: Api, useValue: { invoke } }],
    });
    const fixture = TestBed.createComponent(ReceivedPiecesPage);
    await fixture.whenStable();
    const view = fixture.nativeElement as HTMLElement;
    view.querySelector<HTMLButtonElement>('.source-row')!.click();
    fixture.detectChanges();

    expect(invoke).toHaveBeenCalledTimes(1);
    const step = view.querySelector('[data-step="decision_document"] details')!;
    step.querySelector('summary')!.click();
    const button = (label: string) =>
      [...step.querySelectorAll('button')].find(
        (element) => element.textContent?.trim() === label,
      )!;
    button('Consulter le contexte fournisseur').click();
    await fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(lireContexteFournisseur, {
      piece_id: first.id,
      page: 1,
    });
    expect(step.textContent).toContain('Les noms affichés diffèrent');
    expect(step.querySelector('a[href*="document_recu-2"]')?.textContent?.trim()).toBe('FAC-2');
    expect(view.querySelectorAll('.source-row')).toHaveLength(1);
    expect(button('Précédente').getAttribute('aria-disabled')).toBe('true');

    button('Suivante').click();
    await fixture.whenStable();
    expect(invoke).toHaveBeenLastCalledWith(lireContexteFournisseur, {
      piece_id: first.id,
      page: 2,
    });
    expect(step.textContent).toContain('Page 2');
    expect(step.textContent).not.toContain('FAC-2');
    expect(step.querySelector('a[href*="document_recu-3"]')?.textContent?.trim()).toBe('FAC-3');
    expect(button('Suivante').getAttribute('aria-disabled')).toBe('true');
  });

  it('décide une demande de brouillon dans sa propre étape et répercute le résultat', async () => {
    const piece = {
      id: 'pièce-brouillon',
      reference: 'FAC-BROUILLON',
      uo: 'exemple-france',
      source: 'depot',
      type_mime: 'image/png',
      type_document: 'facture',
      statut: 'termine',
      etapes: [{ code: 'decision_document', libelle: 'Validation', statut: 'terminee' }],
      demande_brouillon: { uo: 'exemple-france', version: 2, statut: 'en_attente_validation' },
      motif: null,
    };
    const invoke = vi
      .fn()
      .mockResolvedValueOnce({ pieces: [piece], page_suivante: false })
      .mockResolvedValueOnce({ ...piece.demande_brouillon, statut: 'brouillon_cree' });
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: Api, useValue: { invoke } }],
    });
    const fixture = TestBed.createComponent(ReceivedPiecesPage);
    await fixture.whenStable();
    fixture.detectChanges();

    const view = fixture.nativeElement as HTMLElement;
    view.querySelector<HTMLButtonElement>('.source-row')!.click();
    fixture.detectChanges();
    const step = view.querySelector('[data-step="demande_brouillon"]')!;
    expect(step.querySelector('details')?.open).toBe(true);
    step.querySelector('button')!.click();
    expect(invoke).toHaveBeenLastCalledWith(deciderDemandeBrouillon, {
      piece_id: piece.id,
      body: { version: 2, decision: 'approuver' },
    });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(step.textContent).toContain('Brouillon créé');
    expect(step.querySelector('button')).toBeNull();
  });

  it('repart de la première page et ignore une page tardive après un changement de filtres', async () => {
    const piece = {
      id: 'pièce-1',
      reference: 'FAC-0142',
      uo: 'exemple-france',
      source: 'depot',
      type_mime: 'image/png',
      type_document: 'facture',
      statut: 'termine',
      etapes: [],
      motif: null,
    };
    const response = (pieces = [piece], page_suivante = true) => ({
      pieces,
      page_suivante,
      unites: [piece.uo],
    });
    let resolveStale!: (data: ReturnType<typeof response>) => void;
    const stale = new Promise<ReturnType<typeof response>>((resolve) => {
      resolveStale = resolve;
    });
    const invoke = vi.fn().mockImplementation((_operation, { reference, statut, page }) => {
      if (page === 2 && !reference) return stale;
      if (page === 2) {
        return Promise.resolve(
          response([{ ...piece, id: 'pièce-2', reference: 'FAC-0143' }], false),
        );
      }
      return Promise.resolve(response(statut === 'arrete' ? [] : [piece]));
    });
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: Api, useValue: { invoke } }],
    });
    const fixture = TestBed.createComponent(ReceivedPiecesPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const loader = TestbedHarnessEnvironment.loader(fixture);
    const view = fixture.nativeElement as HTMLElement;
    view.querySelector<HTMLButtonElement>('.pagination button')!.click();
    expect(invoke).toHaveBeenLastCalledWith(
      listerPiecesRecues,
      expect.objectContaining({ page: 2 }),
    );

    const input = view.querySelector<HTMLInputElement>('input[type=search]')!;
    input.focus();
    input.value = 'fac-01';
    input.dispatchEvent(new Event('input'));
    await vi.waitFor(() =>
      expect(invoke).toHaveBeenLastCalledWith(
        listerPiecesRecues,
        expect.objectContaining({ page: 1, reference: 'fac-01' }),
      ),
    );
    expect(document.activeElement).toBe(input);
    resolveStale(response([{ ...piece, id: 'obsolète', reference: 'ANCIENNE' }], false));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(view.textContent).not.toContain('ANCIENNE');

    const [unit, status] = await loader.getAllHarnesses(MatSelectHarness);
    await unit.clickOptions({ text: piece.uo });
    await status.clickOptions({ text: 'Traitement terminé' });
    expect(invoke).toHaveBeenLastCalledWith(listerPiecesRecues, {
      page: 1,
      reference: 'fac-01',
      uo: piece.uo,
      statut: 'termine',
    });
    fixture.detectChanges();
    view.querySelector<HTMLButtonElement>('.pagination button')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(invoke).toHaveBeenLastCalledWith(listerPiecesRecues, {
      page: 2,
      reference: 'fac-01',
      uo: piece.uo,
      statut: 'termine',
    });
    expect(view.querySelectorAll('.source-row')).toHaveLength(2);
    await status.clickOptions({ text: 'Traitement arrêté' });
    fixture.detectChanges();
    expect(view.textContent).toContain('Aucune pièce ne correspond à ces filtres');
    view.querySelector<HTMLButtonElement>('[aria-label="Réinitialiser les filtres"]')!.click();
    await fixture.whenStable();
    expect(input.value).toBe('');
    expect(await unit.getValueText()).toBe('Toutes les unités');
    expect(await status.getValueText()).toBe('Tous les statuts');
  });

  it.each([
    ['odoo', '1', 'http://localhost:8069/odoo/account.move/1', 'Odoo'],
    [
      'erpnext',
      'ACC-PINV-2026-00001',
      'http://localhost:8090/desk/purchase-invoice/ACC-PINV-2026-00001',
      'ERPNext',
    ],
  ])(
    'affiche le brouillon et le lien %s dans la pièce sélectionnée',
    async (erp, reference, url, label) => {
      const piece = {
        id: 'pièce-erp',
        reference: 'FAC-0142',
        uo: 'exemple-france',
        source: 'depot',
        type_mime: 'image/png',
        type_document: 'facture',
        statut: 'termine',
        etapes: [{ code: 'action_erp', libelle: 'Brouillon ERP', statut: 'terminee' }],
        motif: null,
        action_erp: { statut: 'brouillon_cree', destination: erp, reference, lien: url },
      };
      const invoke = vi.fn().mockResolvedValue({
        pieces: [
          piece,
          {
            ...piece,
            id: 'pièce-à-reprendre',
            validation: 'automatique',
            etapes: [{ ...piece.etapes[0], statut: 'bloquee' }],
            action_erp: { statut: 'a_reprendre' },
          },
        ],
        page_suivante: false,
      });
      TestBed.configureTestingModule({
        providers: [provideRouter([]), { provide: Api, useValue: { invoke } }],
      });
      const fixture = TestBed.createComponent(ReceivedPiecesPage);
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();

      const view = fixture.nativeElement as HTMLElement;
      const [ready, failed] = view.querySelectorAll<HTMLButtonElement>('.source-row');
      expect(ready.querySelector('.verified')).not.toBeNull();
      expect(failed.querySelector('.verified')).toBeNull();
      expect(failed.querySelector('.pending')).not.toBeNull();
      expect(failed.querySelector('.source-state')?.textContent).toBe('Envoi à reprendre');
      ready.click();
      fixture.detectChanges();
      const heading = view.querySelector('.decision-heading')!;
      expect(heading.querySelector('h3')?.textContent).toBe('Détail de la pièce');
      expect(heading.querySelector('h4')?.textContent).toBe('facture');
      expect(heading.querySelector('p')?.textContent).toContain(
        'FAC-0142 · Traitement terminé · Source depot · exemple-france',
      );
      expect(view.querySelector('.decision-body')?.textContent).not.toContain('FAC-0142');
      const erpStep = view.querySelector('[data-step="action_erp"]')!;
      expect(erpStep.querySelector('details')?.open).toBe(false);
      erpStep.querySelector('summary')!.click();
      expect(erpStep.querySelector('details')?.open).toBe(true);
      const result = erpStep.querySelector('.draft-result')!;
      const link = result.querySelector('a')!;
      expect(result.textContent).toContain('Brouillon créé');
      expect(result.textContent).toContain(reference);
      expect(link.textContent).toContain(`Ouvrir dans ${label}`);
      expect(link.getAttribute('href')).toBe(url);
      expect(link.target).toBe('_blank');

      failed.click();
      fixture.detectChanges();
      expect(heading.querySelector('p')?.textContent).toContain('FAC-0142 · Envoi à reprendre');
      expect(view.querySelector('[data-step="action_erp"] details')?.hasAttribute('open')).toBe(
        true,
      );
      expect(view.querySelector('.draft-result')?.textContent).toContain('Envoi à reprendre');
      expect(view.querySelector('.draft-result a')).toBeNull();
    },
  );

  it('ajoute les pages au défilement, conserve la sélection et permet de réessayer', async () => {
    let reachEnd: (visible: boolean) => void = () => undefined;
    const observed = vi.fn();
    const disconnected = vi.fn();
    vi.stubGlobal(
      'IntersectionObserver',
      class {
        constructor(callback: IntersectionObserverCallback, options: IntersectionObserverInit) {
          expect(options.root).toBe(view.querySelector('.records-scroll'));
          reachEnd = (visible) =>
            callback(
              [{ isIntersecting: visible } as IntersectionObserverEntry],
              this as unknown as IntersectionObserver,
            );
        }
        observe = observed;
        disconnect = disconnected;
      },
    );
    const first = {
      id: 'pièce-1',
      reference: 'FAC-0142',
      uo: 'exemple-france',
      source: 'depot',
      type_mime: 'image/png',
      type_document: 'facture',
      statut: 'termine',
      etapes: [],
      motif: null,
    };
    const invoke = vi
      .fn()
      .mockResolvedValueOnce({ pieces: [first], page_suivante: true })
      .mockRejectedValueOnce(new Error('Erreur réseau'))
      .mockResolvedValueOnce({
        pieces: [first, { ...first, id: 'pièce-2', reference: 'FAC-0143' }],
        page_suivante: false,
      });
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: Api, useValue: { invoke } }],
    });
    const fixture = TestBed.createComponent(ReceivedPiecesPage);
    const view = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(observed).toHaveBeenCalledWith(view.querySelector('.records-sentinel'));

    const selected = view.querySelector<HTMLButtonElement>('.source-row')!;
    selected.click();
    reachEnd(false);
    expect(invoke).toHaveBeenCalledTimes(1);
    reachEnd(true);
    reachEnd(true);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(invoke.mock.calls.map((call) => call[1].page)).toEqual([1, 2]);
    expect(view.querySelector('.pagination')?.textContent).toContain('Réessayer');
    expect(view.querySelector('.record-summary')?.textContent).toContain('FAC-0142');

    view.querySelector<HTMLButtonElement>('.pagination button')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(invoke.mock.calls.map((call) => call[1].page)).toEqual([1, 2, 2]);
    expect(view.querySelectorAll('.source-row')).toHaveLength(2);
    expect(view.querySelector('.source-row')).toBe(selected);
    expect(selected.getAttribute('aria-pressed')).toBe('true');
    expect(view.querySelector('.records-sentinel')).toBeNull();
    expect(disconnected).toHaveBeenCalled();
  });

  it('affiche la référence et l’état fournis par l’API dans les pièces liées', async () => {
    const render = vi.fn().mockReturnValue({ promise: Promise.resolve(), cancel: vi.fn() });
    const getPage = vi
      .fn()
      .mockResolvedValue({ getViewport: () => ({ width: 600, height: 800 }), render });
    const destroy = vi.fn().mockResolvedValue(undefined);
    pdfMock.getDocument.mockReturnValue({
      promise: Promise.resolve({ numPages: 2, getPage }),
      destroy,
    });
    const invoke = vi
      .fn()
      .mockResolvedValueOnce({
        pieces: [
          {
            id: 'document_recu-1',
            uo: 'exemple-france',
            source: 'depot',
            reference: 'FAC-0142',
            type_mime: 'application/pdf',
            type_document: 'facture',
            statut: 'a_revoir',
            memoire_fournisseur: true,
            validation_accessible: true,
            controles: [
              {
                code: 'doublon',
                statut: 'anomalie',
                motif: 'Une pièce de ce fournisseur a une référence et un montant similaires.',
              },
              { code: 'totaux_coherents', statut: 'conforme' },
              { code: 'format_siren', statut: 'non_applicable' },
            ],
            etapes: [
              { code: 'enregistrement', libelle: 'Enregistrement de la pièce', statut: 'terminee' },
              { code: 'extraction_pdf', libelle: 'Extraction des données', statut: 'terminee' },
              { code: 'controles_deterministes', libelle: 'Contrôles métier', statut: 'bloquee' },
              { code: 'decision_document', libelle: 'Validation', statut: 'en_attente' },
            ],
            motif: 'Une pièce de ce fournisseur a une référence et un montant similaires.',
          },
          {
            id: 'document_recu-2',
            uo: 'exemple-france',
            source: 'depot',
            reference: 'xml-refuse',
            type_mime: 'application/xml',
            type_document: null,
            statut: 'arrete',
            etapes: [{ code: 'lecture', libelle: 'Lecture électronique', statut: 'bloquee' }],
            motif: 'Le XML a été refusé à la lecture par les règles de sécurité.',
          },
        ],
        page_suivante: false,
      })
      .mockResolvedValueOnce(new Blob(['%PDF-1.7'], { type: 'application/pdf' }))
      .mockResolvedValueOnce(new Blob(['<r><x n="2">texte</x></r>'], { type: 'text/plain' }));
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: Api, useValue: { invoke } }],
    });
    const fixture = TestBed.createComponent(ReceivedPiecesPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const view = fixture.nativeElement as HTMLElement;
    const piece = view.querySelector<HTMLButtonElement>('.source-row')!;
    expect(invoke).toHaveBeenCalledWith(listerPiecesRecues, { page: 1 });
    expect(piece.textContent).toContain('FAC-0142');
    expect(piece.textContent).toContain('Contrôles à revoir');

    piece.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(view.querySelector('.record-summary')?.textContent).toContain('Source depot');
    expect(view.querySelector('.processing-checklist')?.textContent).toContain('En attente');
    expect(
      Array.from(view.querySelectorAll('.processing-progress span'), (segment) =>
        segment.getAttribute('data-state'),
      ),
    ).toEqual(['terminee', 'terminee', 'bloquee', 'en_attente']);
    const extraction = view.querySelector<HTMLDetailsElement>(
      '[data-step="extraction_pdf"] details',
    )!;
    expect(extraction.open).toBe(false);
    expect(extraction.textContent).toContain('Mémoire fournisseur consultée');
    const controls = view.querySelector<HTMLDetailsElement>(
      '[data-step="controles_deterministes"] details',
    )!;
    expect(controls.open).toBe(true);
    expect(controls.querySelector('summary')?.textContent).toContain(
      '1 anomalie · 1 conforme · 1 non applicable',
    );
    expect(controls.querySelector('summary')?.textContent).toContain('À vérifier');
    expect(controls.querySelector('.control-results')?.textContent).toContain(
      'Recherche de doublons',
    );
    expect(controls.querySelectorAll('small').length).toBe(2);
    const others = controls.querySelector<HTMLDetailsElement>('.other-controls')!;
    expect(others.open).toBe(false);
    expect(others.textContent).toContain('Cohérence des totaux');
    const validation = view.querySelector<HTMLDetailsElement>(
      '[data-step="decision_document"] details',
    )!;
    expect(validation.open).toBe(true);
    expect(validation.querySelector('a')?.textContent).toContain('Ouvrir la validation');
    expect(view.querySelector('.checklist-heading button')?.textContent?.trim()).toBe(
      'Voir la pièce',
    );
    expect(invoke).toHaveBeenLastCalledWith(lirePieceOriginale, { piece_id: 'document_recu-1' });
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(render).toHaveBeenCalled();
      expect(view.querySelector('canvas')?.width).toBe(600);
    });
    const zoomIn = view.querySelector<HTMLButtonElement>('[aria-label="Agrandir le PDF"]')!;
    zoomIn.click();
    fixture.detectChanges();
    expect(view.querySelector('canvas')?.style.inlineSize).toBe('125%');
    expect(view.querySelector('.pdf-zoom')?.textContent).toContain('125 %');
    const resetZoom = view.querySelector<HTMLButtonElement>('[title="Ajuster à la largeur"]')!;
    resetZoom.click();
    fixture.detectChanges();
    expect(view.querySelector('canvas')?.style.inlineSize).toBe('100%');
    view.querySelector<HTMLButtonElement>('.pdf-navigation button:last-child')!.click();
    fixture.detectChanges();
    await vi.waitFor(() => expect(getPage).toHaveBeenCalledWith(2));

    view.querySelectorAll<HTMLButtonElement>('.source-row')[1].click();
    fixture.detectChanges();
    expect(view.querySelector('.processing-checklist')?.textContent).toContain('Bloquée');
    expect(view.querySelector('[data-step="lecture"] .processing-reason')?.textContent).toContain(
      'Le XML a été refusé',
    );
    expect(view.querySelector('.processing-checklist')?.textContent).not.toContain(
      'Contrôles métier',
    );
    expect(view.querySelector('canvas')).toBeNull();
    expect(destroy).toHaveBeenCalled();
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(view.querySelector('.xml-source code')?.textContent?.trim()).toBe(
        '<r>\n  <x n="2">texte</x>\n</r>',
      );
      expect(view.querySelector('.xml-source .attribute')?.textContent).toBe('n');
      expect(view.querySelector('.xml-source .value')?.textContent).toBe('"2"');
    });
  });

  it('ouvre le PDF à la première page de la pièce et borne la navigation à sa plage', async () => {
    const render = vi.fn().mockReturnValue({ promise: Promise.resolve(), cancel: vi.fn() });
    const getPage = vi.fn().mockResolvedValue({
      getViewport: () => ({ width: 600, height: 800 }),
      render,
    });
    pdfMock.getDocument.mockReturnValue({
      promise: Promise.resolve({ numPages: 5, getPage }),
      destroy: vi.fn().mockResolvedValue(undefined),
    });
    const invoke = vi
      .fn()
      .mockResolvedValueOnce({
        pieces: [
          {
            id: 'pièce-du-lot',
            uo: 'exemple-france',
            source: 'depot',
            reference: 'FAC-0143',
            type_mime: 'application/pdf',
            type_document: 'facture',
            statut: 'attente_controles',
            etapes: [
              { code: 'attente_controles', libelle: 'Contrôles métier', statut: 'en_attente' },
            ],
            motif: null,
            plage_pdf: { debut: 3, fin: 4 },
          },
        ],
        page_suivante: false,
      })
      .mockResolvedValueOnce(new Blob(['%PDF-1.7'], { type: 'application/pdf' }));
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: Api, useValue: { invoke } }],
    });
    const fixture = TestBed.createComponent(ReceivedPiecesPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const view = fixture.nativeElement as HTMLElement;
    const row = view.querySelector<HTMLButtonElement>('.source-row')!;
    expect(row.textContent).toContain('Pages 3 à 4');
    row.click();
    fixture.detectChanges();
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(getPage).toHaveBeenLastCalledWith(3);
    });
    const [previous, next] = view.querySelectorAll<HTMLButtonElement>('.pdf-navigation button');
    expect(previous.disabled).toBe(true);
    next.click();
    fixture.detectChanges();
    expect(next.disabled).toBe(true);
    await vi.waitFor(() => expect(getPage).toHaveBeenLastCalledWith(4));
  });
});

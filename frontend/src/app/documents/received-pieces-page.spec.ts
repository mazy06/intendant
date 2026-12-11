import { TestBed } from '@angular/core/testing';

import { Api } from '../api/api';
import { lirePieceOriginale } from '../api/fn/documents/lire-piece-originale';
import { listerPiecesRecues } from '../api/fn/documents/lister-pieces-recues';
import { ReceivedPiecesPage } from './received-pieces-page';

const pdfMock = vi.hoisted(() => ({ getDocument: vi.fn(), GlobalWorkerOptions: {} }));
vi.mock('pdfjs-dist', () => pdfMock);

describe('Pièces reçues', () => {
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
            controles: [
              {
                code: 'doublon',
                statut: 'anomalie',
                motif: 'Une pièce de ce fournisseur a une référence et un montant similaires.',
              },
            ],
            etapes: [
              { code: 'enregistrement', libelle: 'Enregistrement de la pièce', statut: 'terminee' },
              { code: 'controles_deterministes', libelle: 'Contrôles métier', statut: 'bloquee' },
              { code: 'decision_document', libelle: 'Validation', statut: 'en_attente' },
            ],
            motif: null,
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
    TestBed.configureTestingModule({ providers: [{ provide: Api, useValue: { invoke } }] });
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
    expect(view.querySelector('.decision-body')?.textContent).toContain('Source depot');
    expect(view.querySelector('.processing-checklist')?.textContent).toContain('En attente');
    expect(
      Array.from(view.querySelectorAll('.processing-progress span'), (segment) =>
        segment.getAttribute('data-state'),
      ),
    ).toEqual(['terminee', 'bloquee', 'en_attente']);
    const controls = view.querySelector<HTMLDetailsElement>('.processing-controls')!;
    expect(controls.open).toBe(false);
    expect(controls.textContent).toContain('Recherche de doublons');
    expect(controls.textContent).toContain('Anomalie');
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
    expect(view.querySelector('.processing-reason')?.textContent).toContain('Le XML a été refusé');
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
    TestBed.configureTestingModule({ providers: [{ provide: Api, useValue: { invoke } }] });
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

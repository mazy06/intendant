import { TestbedHarnessEnvironment } from '@angular/cdk/testing/testbed';
import { TestBed } from '@angular/core/testing';
import { MatRadioButtonHarness } from '@angular/material/radio/testing';
import { provideRouter } from '@angular/router';

import { Api } from '../api/api';
import { deciderNomFournisseur } from '../api/fn/documents/decider-nom-fournisseur';
import { lireRevueNomFournisseur } from '../api/fn/documents/lire-revue-nom-fournisseur';
import { ReceivedSupplierContext } from './received-supplier-context';

it('retient un nom avec un motif et affiche la décision sans changer les noms des factures', async () => {
  const sources = [
    {
      nom: 'Atelier Nord',
      tva: 'FR17655830420',
      source: { piece_id: 'p1', reference: 'FAC-1', uo: 'fr' },
    },
    {
      nom: 'Atelier du Canal',
      tva: 'FR17655830420',
      source: { piece_id: 'p2', reference: 'FAC-2', uo: 'fr/sud' },
    },
  ];
  const comparison = { version: 'v1', source_piece_id: 'p2', decision: null };
  const page = {
    tva: sources[0].tva,
    observations: sources,
    a_verifier: true,
    page_suivante: false,
    revues: [comparison],
  };
  const decision = {
    version: 'v1',
    nom_retenu: 'Atelier du Canal',
    motif: 'Nom confirmé.',
    decide_le: '2026-12-12T12:00:00Z',
  };
  const invoke = vi
    .fn()
    .mockResolvedValueOnce(page)
    .mockResolvedValueOnce({ version: 'v1', sources, modifiable: true, decision: null })
    .mockResolvedValueOnce(decision)
    .mockResolvedValueOnce({ ...page, a_verifier: false, revues: [{ ...comparison, decision }] });
  TestBed.configureTestingModule({
    providers: [provideRouter([]), { provide: Api, useValue: { invoke } }],
  });
  const fixture = TestBed.createComponent(ReceivedSupplierContext);
  fixture.componentRef.setInput('pieceId', 'p1');
  await fixture.whenStable();
  const view = fixture.nativeElement as HTMLElement;
  const button = (label: string) =>
    [...view.querySelectorAll('button')].find((element) => element.textContent?.trim() === label)!;
  button('Consulter le contexte fournisseur').click();
  await fixture.whenStable();
  button('Examiner la divergence').click();
  await fixture.whenStable();
  expect(invoke).toHaveBeenLastCalledWith(lireRevueNomFournisseur, {
    piece_id: 'p1',
    source_id: 'p2',
  });

  const loader = TestbedHarnessEnvironment.loader(fixture);
  await (
    await loader.getHarness(MatRadioButtonHarness.with({ label: /Atelier du Canal/ }))
  ).check();
  expect(button('Valider le nom').disabled).toBe(true);
  const reason = view.querySelector('textarea')!;
  reason.value = '  Nom confirmé. ';
  reason.dispatchEvent(new Event('input'));
  await fixture.whenStable();
  button('Valider le nom').click();
  await fixture.whenStable();
  expect(invoke).toHaveBeenNthCalledWith(3, deciderNomFournisseur, {
    piece_id: 'p1',
    source_id: 'p2',
    body: { version: 'v1', piece_retenue: 'p2', motif: 'Nom confirmé.' },
  });
  expect(view.textContent).toContain('Divergence validée');
  expect(view.textContent).toContain('Atelier Nord');
  expect(view.textContent).toContain('FAC-2');
  expect(view.textContent).toContain('Nom confirmé.');
});

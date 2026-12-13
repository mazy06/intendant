import { Type } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { UiCertificateCheck } from './certificate-check';
import { UiClaimSettlement } from './claim-settlement';
import { UiPolicyAmendment } from './policy-amendment';
import { UiQuoteComparison } from './quote-comparison';
import { UiSubmissionTriage } from './submission-triage';

function render<T>(component: Type<T>, inputs: Record<string, unknown>) {
  const fixture = TestBed.createComponent(component);
  for (const [name, value] of Object.entries(inputs)) fixture.componentRef.setInput(name, value);
  fixture.detectChanges();
  return { fixture, view: fixture.nativeElement as HTMLElement };
}

const text = (element: Element | null) => element?.textContent?.replace(/\s+/g, ' ').trim();

describe('Composants métier · Assurance', () => {
  it('calcule l’indemnité de chaque garantie : franchise déduite, plafond appliqué', () => {
    const { view } = render(UiClaimSettlement, {
      reference: 'SIN-2026-0412',
      peril: 'Dégât des eaux',
      coverages: [
        {
          id: 'batiment',
          label: 'Bâtiment',
          claimedCents: 1_250_000,
          deductibleCents: 50_000,
          ceilingCents: 1_000_000,
        },
        {
          id: 'mobilier',
          label: 'Mobilier',
          claimedCents: 320_000,
          deductibleCents: 50_000,
          ceilingCents: 500_000,
        },
        {
          id: 'perte',
          label: 'Perte d’exploitation',
          claimedCents: 30_000,
          deductibleCents: 50_000,
          ceilingCents: 200_000,
        },
      ],
    });
    const rows = Array.from(view.querySelectorAll('tbody tr'), (row) =>
      Array.from(row.querySelectorAll('td'), (cell) => text(cell)).at(-1),
    );
    expect(rows).toEqual(['10 000,00 € Plafond atteint', '2 700,00 €', '0,00 € Sous la franchise']);
    expect(text(view.querySelector('tfoot'))).toContain('12 700,00 €');
  });

  it('compare les devis, signale le moins cher et les garanties manquantes', () => {
    const { fixture, view } = render(UiQuoteComparison, {
      coverages: ['Incendie', 'Vol', 'Bris de machine'],
      quotes: [
        {
          id: 'a',
          insurer: 'Assureur A',
          premiumCents: 420_000,
          deductibleCents: 100_000,
          covered: ['Incendie', 'Vol', 'Bris de machine'],
        },
        {
          id: 'b',
          insurer: 'Assureur B',
          premiumCents: 365_000,
          deductibleCents: 150_000,
          covered: ['Incendie', 'Vol'],
        },
      ],
    });
    const headers = Array.from(view.querySelectorAll('thead th'), (cell) => text(cell));
    expect(headers).toEqual(['Garantie', 'Assureur A', 'Assureur B Moins cher']);
    expect(
      Array.from(view.querySelectorAll('tbody tr:last-child > *'), (cell) => text(cell)),
    ).toEqual(['Bris de machine', 'Couvert', 'Non couvert']);

    const selected = vi.fn();
    fixture.componentInstance.selected.subscribe(selected);
    view.querySelector<HTMLButtonElement>('button[aria-label="Retenir Assureur A"]')!.click();
    fixture.detectChanges();
    expect(selected).toHaveBeenCalledWith('a');
    expect(view.querySelector('th[aria-current="true"]')?.textContent).toContain('Assureur A');
  });

  it('isole ce que change un avenant et son effet sur la prime', () => {
    const { view } = render(UiPolicyAmendment, {
      policy: 'POL-RC-2291',
      premiumBeforeCents: 480_000,
      premiumAfterCents: 515_000,
      clauses: [
        { label: 'Sites assurés', before: 'Lyon', after: 'Lyon, Grenoble' },
        { label: 'Franchise', before: '1 500 €', after: '1 500 €' },
        { label: 'Garantie pollution', before: null, after: 'Plafond 300 000 €' },
        { label: 'Exclusion amiante', before: 'Incluse', after: null },
      ],
    });
    const changes = Array.from(view.querySelectorAll('li .ui-status'), (badge) => text(badge));
    expect(changes).toEqual(['Modifiée', 'Ajoutée', 'Retirée']);
    expect(text(view.querySelector('.amendment-premium'))).toContain('+350,00 €');
  });

  it('confronte une attestation à la police avant de la délivrer', () => {
    const { view } = render(UiCertificateCheck, {
      reference: 'ATT-0915',
      checks: [
        { label: 'Assuré', certificate: 'Atelier Méridien', policy: 'Atelier Méridien' },
        { label: 'Validité', certificate: 'Jusqu’au 31/12/2027', policy: 'Jusqu’au 31/12/2026' },
      ],
    });
    expect(text(view.querySelector('[role="status"]'))).toBe('À corriger · 1 écart');
    expect(Array.from(view.querySelectorAll('li .ui-status'), (badge) => text(badge))).toEqual([
      'Conforme',
      'Écart',
    ]);
  });

  it('qualifie les demandes entrantes et filtre par canal', () => {
    const { fixture, view } = render(UiSubmissionTriage, {
      submissions: [
        {
          id: '1',
          client: 'Boulangerie Lenoir',
          risk: 'Multirisque commerce',
          channel: 'formulaire',
          missing: [],
        },
        {
          id: '2',
          client: 'Transports Morel',
          risk: 'Flotte automobile',
          channel: 'courtier',
          missing: ['Relevé de sinistralité'],
        },
        {
          id: '3',
          client: 'Cabinet Aubry',
          risk: 'RC professionnelle',
          channel: 'email',
          missing: ['Chiffre d’affaires', 'Effectif'],
        },
      ],
    });
    expect(Array.from(view.querySelectorAll('li .ui-status'), (badge) => text(badge))).toEqual([
      'Prête à tarifer',
      '1 pièce manquante',
      '2 pièces manquantes',
    ]);
    view.querySelector<HTMLButtonElement>('button[aria-pressed][data-channel="courtier"]')!.click();
    fixture.detectChanges();
    expect(Array.from(view.querySelectorAll('li strong'), (name) => text(name))).toEqual([
      'Transports Morel',
    ]);
  });
});

import { TestBed } from '@angular/core/testing';

import { UiEvidenceProgress } from './evidence-progress';

describe('Liste de vérification des justificatifs', () => {
  it('affiche les statuts enregistrés en lecture seule et omet une échéance absente', () => {
    const fixture = TestBed.createComponent(UiEvidenceProgress);
    fixture.componentRef.setInput('readOnly', true);
    fixture.componentRef.setInput('items', [
      { id: '1', label: 'Facture', detail: 'Dépôt fournisseurs', state: 'collected' },
      { id: '2', label: 'Bon de réception', detail: 'Réception enregistrée', state: 'verified' },
    ]);
    fixture.detectChanges();

    const view = fixture.nativeElement as HTMLElement;
    expect(view.querySelector('[role="status"]')?.textContent?.trim()).toBe('1 sur 2 vérifiés');
    expect(view.querySelector('input[type="checkbox"]')).toBeNull();
    expect(view.querySelector('time')).toBeNull();
  });
});

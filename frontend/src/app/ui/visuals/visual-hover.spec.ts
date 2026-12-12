import { TestBed } from '@angular/core/testing';

import { UiEvidenceCard } from './evidence-card';
import { UiProcessTimeline } from './process-timeline';

describe('Rejeu des cartes animées', () => {
  function verifyReplay(surface: HTMLElement): void {
    expect(surface.querySelector('.ui-motion-card')).not.toBeNull();
    const animation = { animationName: 'ui-card-lift', currentTime: 360, play: vi.fn() };
    Object.defineProperty(surface, 'getAnimations', { value: vi.fn(() => [animation]) });

    surface.dispatchEvent(new PointerEvent('pointerenter', { pointerType: 'mouse' }));

    expect(surface.getAnimations).toHaveBeenCalledWith({ subtree: true });
    expect(animation.currentTime).toBe(0);
    expect(animation.play).toHaveBeenCalledOnce();
  }

  it('rejoue la carte de la frise sans changer l’étape active', () => {
    const fixture = TestBed.createComponent(UiProcessTimeline);
    fixture.componentRef.setInput('steps', [
      { id: 'order', title: 'Commande', state: 'Validée', detail: '24 caisses', trace: 'Achats' },
    ]);
    fixture.detectChanges();

    const view = fixture.nativeElement as HTMLElement;
    verifyReplay(view.querySelector('[aria-live]')!);
    expect(view.querySelector('[aria-current="step"]')?.textContent?.trim()).toBe('Commande');
  });

  it('rejoue la carte de justificatifs sans changer la pièce sélectionnée', () => {
    const fixture = TestBed.createComponent(UiEvidenceCard);
    fixture.componentRef.setInput('decision', {
      reference: 'CT-4128',
      status: 'À vérifier',
      approved: false,
      rationale: 'La validation attend la confirmation du lot.',
      sourceIds: ['BC-4128'],
    });
    fixture.componentRef.setInput('sources', [
      {
        id: 'BC-4128',
        title: 'Bon de commande',
        origin: 'ERP',
        state: 'Vérifié',
        detail: '24 caisses',
        verified: true,
      },
    ]);
    fixture.detectChanges();

    const view = fixture.nativeElement as HTMLElement;
    expect(view.querySelector('.decision-body p')?.textContent).toContain('confirmation du lot');
    view.querySelector<HTMLButtonElement>('.source-row')!.click();
    fixture.detectChanges();
    expect(view.querySelector('.decision-body p')?.textContent).toBe('24 caisses');
    expect(view.querySelector('.decision-id')?.textContent).toBe('CT-4128');
    verifyReplay(view.querySelector('.inspector')!);
    expect(view.querySelector('[aria-pressed="true"] .source-title')?.textContent?.trim()).toBe(
      'Bon de commande',
    );
  });
});

it('permet de consulter une pièce liée sans décision enregistrée', () => {
  const fixture = TestBed.createComponent(UiEvidenceCard);
  fixture.componentRef.setInput('sources', [
    {
      id: 'FAC-0142',
      title: 'Facture',
      origin: 'Dépôt fournisseurs',
      state: 'En attente de contrôle',
      detail: 'Facture électronique reçue.',
      verified: false,
    },
  ]);
  fixture.detectChanges();

  const view = fixture.nativeElement as HTMLElement;
  expect(view.querySelector('.decision-id')).toBeNull();
  expect(view.querySelector('.decision-body p')?.textContent).toContain('Sélectionnez une pièce');

  view.querySelector<HTMLButtonElement>('.source-row')!.click();
  fixture.detectChanges();
  expect(view.querySelector('.record-summary p')?.textContent).toContain(
    'Facture électronique reçue.',
  );
});

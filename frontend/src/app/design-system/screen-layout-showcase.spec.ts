import { TestbedHarnessEnvironment } from '@angular/cdk/testing/testbed';
import { TestBed } from '@angular/core/testing';
import { MatRadioButtonHarness } from '@angular/material/radio/testing';

import { ScreenLayoutShowcase } from './screen-layout-showcase';

describe('Gabarit d’écran', () => {
  it('conserve la liste filtrée et la pièce modifiée lors du passage en vue étroite', async () => {
    const fixture = TestBed.createComponent(ScreenLayoutShowcase);
    const view = fixture.nativeElement as HTMLElement;
    const loader = TestbedHarnessEnvironment.loader(fixture);
    const clickButton = (label: string) => {
      const button = [...view.querySelectorAll('button')].find((item) =>
        item.textContent?.includes(label),
      );
      expect(button).toBeDefined();
      button!.click();
      fixture.detectChanges();
    };

    fixture.detectChanges();
    clickButton('Filtrer');
    const search = view.querySelector<HTMLInputElement>('input[type=search]')!;
    search.value = 'attestation';
    search.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(view.querySelectorAll('.preview-document')).toHaveLength(1);

    clickButton('Attestation fiscale');
    await fixture.whenStable();
    expect(view.querySelector('h3')?.textContent).toBe('Attestation fiscale');
    expect(document.activeElement).toBe(view.querySelector('h3'));

    await (await loader.getHarness(MatRadioButtonHarness.with({ label: 'Étroit' }))).check();
    expect(view.querySelector('.layout-narrow')).not.toBeNull();
    expect(view.querySelector('h3')?.textContent).toBe('Attestation fiscale');
    clickButton('Marquer comme vérifiée');
    expect(view.querySelector('.preview-piece-heading [role="status"]')?.textContent?.trim()).toBe(
      'Vérifiée',
    );

    clickButton('Voir l’activité');
    await fixture.whenStable();
    expect(view.querySelector('[aria-label="Activité de la pièce"]')?.textContent).toContain(
      'Pièce vérifiée.',
    );

    clickButton('Retour aux pièces');
    await fixture.whenStable();
    expect(view.querySelector<HTMLInputElement>('input[type=search]')?.value).toBe('attestation');
    expect(view.querySelectorAll('.preview-document')).toHaveLength(1);
    expect(view.querySelector('.preview-document')?.textContent).toContain('Vérifiée');
    expect(document.activeElement).toBe(view.querySelector('.preview-document'));
  });
});

import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ROUTER_OUTLET_DATA } from '@angular/router';

import { Api } from '../../api/api';
import { modifierNomProfil } from '../../api/fn/profil/modifier-nom-profil';
import { retirerPhotoProfil } from '../../api/fn/profil/retirer-photo-profil';
import { ProfileName } from './profile-name';
import { ProfilePage } from './profile-page';
import { ProfilePhoto } from './profile-photo';

describe('ProfilePage', () => {
  function render(invoke: ReturnType<typeof vi.fn>) {
    TestBed.configureTestingModule({
      imports: [ProfilePage],
      providers: [
        ProfilePhoto,
        ProfileName,
        { provide: Api, useValue: { invoke } },
        {
          provide: ROUTER_OUTLET_DATA,
          useValue: signal({
            name: 'Admin Local',
            photo: '/photo.png',
            email: 'admin@intendant.test',
            givenName: 'Admin',
            familyName: 'Local',
          }),
        },
      ],
    });

    const fixture = TestBed.createComponent(ProfilePage);
    fixture.detectChanges();
    return fixture;
  }

  it('prévisualise le retrait puis affiche la silhouette après enregistrement', async () => {
    const invoke = vi.fn(async () => undefined);
    const fixture = render(invoke);
    const page = fixture.nativeElement as HTMLElement;
    const button = (label: string) =>
      Array.from(page.querySelectorAll('button')).find((b) => b.textContent.trim() === label)!;
    expect(page.querySelector('app-avatar img')).not.toBeNull();

    button('Retirer la photo').click();
    fixture.detectChanges();
    expect(page.querySelector('app-avatar svg')).not.toBeNull();
    expect(invoke).not.toHaveBeenCalled();

    button('Annuler').click();
    fixture.detectChanges();
    expect(page.querySelector('app-avatar img')).not.toBeNull();

    button('Retirer la photo').click();
    fixture.detectChanges();
    button('Enregistrer').click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(invoke).toHaveBeenCalledOnce();
    expect(invoke).toHaveBeenCalledWith(retirerPhotoProfil, {});
    expect(TestBed.inject(ProfilePhoto).photo()).toBe('');
    expect(page.querySelector('[role="status"]')?.textContent).toBe('Photo retirée.');
  });

  it('affiche l’adresse du compte et enregistre uniquement le prénom et le nom', async () => {
    const name = { given_name: 'Aïcha', family_name: 'Ben Ali' };
    const invoke = vi.fn(async () => name);
    const fixture = render(invoke);
    const page = fixture.nativeElement as HTMLElement;
    const form = page.querySelector('form')!;
    const [givenName, familyName] = Array.from(form.querySelectorAll('input'));
    expect(page.querySelector('.profile-email dd')?.textContent).toBe('admin@intendant.test');
    expect(givenName.value).toBe('Admin');
    expect(familyName.value).toBe('Local');

    givenName.value = ' Aïcha ';
    givenName.dispatchEvent(new Event('input'));
    familyName.value = 'Ben Ali';
    familyName.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    form.dispatchEvent(new Event('submit', { cancelable: true }));
    await fixture.whenStable();
    fixture.detectChanges();

    expect(invoke).toHaveBeenCalledWith(modifierNomProfil, { body: name });
    expect(TestBed.inject(ProfileName).displayName()).toBe('Aïcha Ben Ali');
    expect(page.querySelector('.profile-email dd')?.textContent).toBe('admin@intendant.test');
  });
});

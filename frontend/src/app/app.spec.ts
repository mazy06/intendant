import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { OAuthService } from 'angular-oauth2-oidc';

import { App } from './app';

describe('App', () => {
  const oauth = {
    getIdentityClaims: vi.fn(() => ({ email: 'clara.weber@exemple-industries.test' })),
    logOut: vi.fn(),
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter([]), { provide: OAuthService, useValue: oauth }],
    });
  });

  it("affiche l'utilisateur connecté et le déconnecte", () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;

    expect(element.textContent).toContain('clara.weber@exemple-industries.test');
    element.querySelector('button')?.click();
    expect(oauth.logOut).toHaveBeenCalled();
  });
});

import { Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { OAuthService } from 'angular-oauth2-oidc';

import { BrandLogo } from './ui/brand-logo/brand-logo';
import { Workspace } from './workspace/workspace';

interface IdentityClaims {
  email?: string;
  name?: string;
  given_name?: string;
  family_name?: string;
  preferred_username?: string;
  picture?: string;
}

@Component({
  imports: [Workspace, MatButtonModule, BrandLogo],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App {
  private readonly oauth = inject(OAuthService);
  protected readonly connecting = signal(false);
  protected readonly signInError = signal('');

  protected get connected(): boolean {
    return this.oauth.hasValidAccessToken();
  }

  private get identity(): IdentityClaims | null {
    return this.oauth.getIdentityClaims() as IdentityClaims | null;
  }

  protected get userName(): string {
    const claims = this.identity;
    const fullName = [claims?.given_name, claims?.family_name].filter(Boolean).join(' ').trim();
    const username = claims?.preferred_username?.trim();
    return (
      claims?.name?.trim() || fullName || (username?.includes('@') ? '' : username) || 'Utilisateur'
    );
  }

  protected get userPhoto(): string {
    return this.identity?.picture?.trim() ?? '';
  }

  protected get userEmail(): string {
    return this.identity?.email?.trim() ?? '';
  }

  protected get userGivenName(): string {
    return this.identity?.given_name?.trim() ?? '';
  }

  protected get userFamilyName(): string {
    return this.identity?.family_name?.trim() ?? '';
  }

  protected async signIn(): Promise<void> {
    this.connecting.set(true);
    this.signInError.set('');
    try {
      if (!this.oauth.loginUrl) {
        await this.oauth.loadDiscoveryDocument();
      }
      this.oauth.initCodeFlow();
    } catch {
      this.signInError.set('Connexion indisponible. Réessayez dans un instant.');
      this.connecting.set(false);
    }
  }

  protected logout(): void {
    this.oauth.logOut();
  }
}

import { Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatToolbarModule } from '@angular/material/toolbar';
import { RouterOutlet } from '@angular/router';
import { OAuthService } from 'angular-oauth2-oidc';

@Component({
  imports: [RouterOutlet, MatToolbarModule, MatButtonModule],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App {
  private readonly oauth = inject(OAuthService);

  protected get user(): string {
    const claims = this.oauth.getIdentityClaims() as { email?: string } | null;
    return claims?.email ?? '';
  }

  protected logout(): void {
    this.oauth.logOut();
  }
}

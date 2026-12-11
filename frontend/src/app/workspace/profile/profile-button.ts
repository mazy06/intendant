import { Component, input } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';

import { Avatar } from '../../ui/avatar/avatar';

@Component({
  selector: 'app-profile-button',
  imports: [Avatar, RouterLink, RouterLinkActive],
  template: `
    <a
      routerLink="/profil"
      routerLinkActive="current"
      ariaCurrentWhenActive="page"
      class="profile-button"
      [class.icon-only]="iconOnly()"
      [attr.aria-label]="'Ouvrir le profil de ' + userName()"
      title="Ouvrir le profil"
    >
      <app-avatar class="session-avatar" [photo]="userPhoto()" aria-hidden="true" />
      @if (!iconOnly()) {
        <span class="session-name" [title]="userName()">{{ userName() }}</span>
      }
    </a>
  `,
  styleUrl: './profile-button.scss',
})
export class ProfileButton {
  readonly userName = input.required<string>();
  readonly userPhoto = input('');
  readonly iconOnly = input(false);
}

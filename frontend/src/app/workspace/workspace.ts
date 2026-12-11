import { BreakpointObserver } from '@angular/cdk/layout';
import {
  Component,
  DOCUMENT,
  OnInit,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatSidenavModule } from '@angular/material/sidenav';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { map } from 'rxjs';

import { BrandLogo } from '../ui/brand-logo/brand-logo';
import { ProfileButton } from './profile/profile-button';
import { ProfileName } from './profile/profile-name';
import { ProfilePhoto } from './profile/profile-photo';

const COMPACT_WORKSPACE = '(max-width: 760px)';
const SIDEBAR_PREFERENCE = 'intendant.sidebar';

@Component({
  selector: 'app-workspace',
  imports: [
    ProfileButton,
    BrandLogo,
    MatButtonModule,
    MatSidenavModule,
    RouterLink,
    RouterLinkActive,
    RouterOutlet,
  ],
  templateUrl: './workspace.html',
  styleUrl: './workspace.scss',
  providers: [ProfileName, ProfilePhoto],
})
export class Workspace implements OnInit {
  private readonly breakpoints = inject(BreakpointObserver);
  private readonly browser = inject(DOCUMENT).defaultView;
  private readonly preferRail = signal(this.readSidebarPreference());

  readonly userName = input.required<string>();
  readonly userPhoto = input('');
  readonly userEmail = input('');
  readonly userGivenName = input('');
  readonly userFamilyName = input('');
  readonly signOut = output<void>();

  protected readonly compact = toSignal(
    this.breakpoints.observe(COMPACT_WORKSPACE).pipe(map((viewport) => viewport.matches)),
    { initialValue: this.breakpoints.isMatched(COMPACT_WORKSPACE) },
  );
  protected readonly navigationOpen = signal(false);
  protected readonly profilePhoto = inject(ProfilePhoto);
  protected readonly profileName = inject(ProfileName);
  protected readonly displayName = computed(
    () => this.profileName.displayName() || this.userName(),
  );
  protected readonly sidebarRail = computed(() => !this.compact() && this.preferRail());
  protected readonly sidebarToggleLabel = computed(() =>
    this.sidebarRail() ? 'Développer la barre latérale' : 'Réduire la barre latérale aux icônes',
  );

  ngOnInit(): void {
    void this.profileName.load();
    void this.profilePhoto.load();
  }

  protected toggleSidebar(): void {
    this.preferRail.update((rail) => !rail);
    try {
      this.browser?.localStorage.setItem(
        SIDEBAR_PREFERENCE,
        this.preferRail() ? 'rail' : 'expanded',
      );
    } catch {
      // La préférence reste disponible pour la session quand le stockage est désactivé.
    }
  }

  private readSidebarPreference(): boolean {
    try {
      return this.browser?.localStorage.getItem(SIDEBAR_PREFERENCE) === 'rail';
    } catch {
      return false;
    }
  }
}

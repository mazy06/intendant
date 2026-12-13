import { BreakpointObserver } from '@angular/cdk/layout';
import {
  Component,
  DOCUMENT,
  OnInit,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatMenuModule } from '@angular/material/menu';
import { MatSidenavModule } from '@angular/material/sidenav';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter, map } from 'rxjs';

import { BrandLogo } from '../ui/brand-logo/brand-logo';
import { ProfileButton } from './profile/profile-button';
import { ProfileName } from './profile/profile-name';
import { ProfilePhoto } from './profile/profile-photo';
import { navigationIcon } from './navigation-icons';
import { WorkspaceSectors } from './workspace-sectors';

const COMPACT_WORKSPACE = '(max-width: 760px)';
const SIDEBAR_PREFERENCE = 'intendant.sidebar';

@Component({
  selector: 'app-workspace',
  imports: [
    ProfileButton,
    BrandLogo,
    MatButtonModule,
    MatMenuModule,
    MatSidenavModule,
    RouterLink,
    RouterLinkActive,
    RouterOutlet,
  ],
  templateUrl: './workspace.html',
  styleUrl: './workspace.scss',
  providers: [ProfileName, ProfilePhoto, WorkspaceSectors],
})
export class Workspace implements OnInit {
  private readonly breakpoints = inject(BreakpointObserver);
  private readonly browser = inject(DOCUMENT).defaultView;
  private readonly preferRail = signal(this.readSidebarPreference());
  private readonly router = inject(Router);
  private readonly location = toSignal(
    this.router.events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map((event) => event.urlAfterRedirects),
    ),
    { initialValue: this.router.url },
  );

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
  protected readonly navigationIcon = navigationIcon;
  protected readonly profilePhoto = inject(ProfilePhoto);
  protected readonly profileName = inject(ProfileName);
  protected readonly sectors = inject(WorkspaceSectors);
  protected readonly activeUnitLabel = computed(() => {
    const path = this.sectors.active()?.uo;
    return path?.split('/').at(-1) || 'Groupe';
  });
  protected readonly displayName = computed(
    () => this.profileName.displayName() || this.userName(),
  );
  protected readonly sidebarRail = computed(() => !this.compact() && this.preferRail());
  protected readonly sidebarToggleLabel = computed(() =>
    this.sidebarRail() ? 'Développer la barre latérale' : 'Réduire la barre latérale aux icônes',
  );

  constructor() {
    effect(() => {
      const path = this.location().split(/[?#]/, 1)[0];
      const unavailable =
        (/^\/(pieces-recues|validations)(?:\/|$)/.test(path) &&
          !this.sectors.enabled('factures')) ||
        (path === '/connaissances' && !this.sectors.enabled('connaissances'));
      if (unavailable) void this.router.navigate(['/secteurs'], { replaceUrl: true });
    });
  }

  ngOnInit(): void {
    void this.profileName.load();
    void this.profilePhoto.load();
    void this.sectors.load();
  }

  protected changeUnit(unit: string): void {
    if (unit === this.sectors.active()?.uo) return;
    this.sectors.select(unit);
    const path = this.location().split(/[?#]/, 1)[0];
    const [, section, module] = path.split('/');
    if (section !== 'activite' || this.sectors.registerFor(module)) return;
    const first = this.sectors.registers()[0];
    void this.router.navigate(first ? ['/activite', first.id] : ['/secteurs'], {
      replaceUrl: true,
    });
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

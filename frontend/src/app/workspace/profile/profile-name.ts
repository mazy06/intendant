import { Injectable, computed, inject, signal } from '@angular/core';

import { Api } from '../../api/api';
import { lireNomProfil } from '../../api/fn/profil/lire-nom-profil';
import { modifierNomProfil } from '../../api/fn/profil/modifier-nom-profil';
import { ProfileName as Name } from '../../api/models/profile-name';

@Injectable()
export class ProfileName {
  private readonly api = inject(Api);
  private readonly stored = signal<Name | null>(null);
  readonly name = this.stored.asReadonly();
  readonly displayName = computed(() => {
    const name = this.name();
    return name ? [name.given_name, name.family_name].filter(Boolean).join(' ') : '';
  });

  async load(): Promise<void> {
    try {
      const name = await this.api.invoke(lireNomProfil, {});
      if (!this.stored()) this.stored.set(name);
    } catch {
      // Le nom du fournisseur d’identité reste disponible.
    }
  }

  async save(name: Name): Promise<void> {
    const saved = await this.api.invoke(modifierNomProfil, { body: name });
    this.stored.set(saved);
  }
}

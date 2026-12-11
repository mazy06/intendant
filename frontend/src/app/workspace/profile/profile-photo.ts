import { Injectable, inject, signal } from '@angular/core';

import { Api } from '../../api/api';
import { lirePhotoProfil } from '../../api/fn/profil/lire-photo-profil';
import { modifierPhotoProfil } from '../../api/fn/profil/modifier-photo-profil';
import { retirerPhotoProfil } from '../../api/fn/profil/retirer-photo-profil';

export const JPEG_PREFIX = 'data:image/jpeg;base64,';

@Injectable()
export class ProfilePhoto {
  private readonly api = inject(Api);
  // null : photo du fournisseur d’identité. Chaîne vide : avatar standard demandé.
  private readonly source = signal<string | null>(null);
  private changed = false;
  readonly photo = this.source.asReadonly();

  async load(): Promise<void> {
    try {
      const { jpeg, default_avatar } = await this.api.invoke(lirePhotoProfil, {});
      if (!this.changed) {
        this.source.set(jpeg ? JPEG_PREFIX + jpeg : default_avatar ? '' : null);
      }
    } catch {
      // La photo du fournisseur ou l’avatar standard restent disponibles.
    }
  }

  async save(photo: string): Promise<void> {
    if (photo) {
      await this.api.invoke(modifierPhotoProfil, {
        body: { jpeg: photo.slice(JPEG_PREFIX.length) },
      });
    } else {
      await this.api.invoke(retirerPhotoProfil, {});
    }
    this.changed = true;
    this.source.set(photo);
  }
}

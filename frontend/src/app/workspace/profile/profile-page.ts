import { Component, Signal, computed, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { ROUTER_OUTLET_DATA } from '@angular/router';

import { UiAlert } from '../../ui/alert/alert';
import { Avatar } from '../../ui/avatar/avatar';
import { ProfileName } from './profile-name';
import { ProfilePhoto } from './profile-photo';

const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const PHOTO_LIMIT = 10 * 1024 * 1024;
const AVATAR_SIZE = 256;

@Component({
  selector: 'app-profile-page',
  imports: [Avatar, MatButtonModule, MatFormFieldModule, MatInputModule, UiAlert],
  templateUrl: './profile-page.html',
  styleUrl: './profile-page.scss',
})
export class ProfilePage {
  private readonly photos = inject(ProfilePhoto);
  private readonly names = inject(ProfileName);
  protected readonly profile = inject(ROUTER_OUTLET_DATA) as Signal<{
    name: string;
    photo: string;
    email: string;
    givenName: string;
    familyName: string;
  }>;
  private readonly savedGivenName = computed(
    () => this.names.name()?.given_name ?? this.profile().givenName,
  );
  private readonly savedFamilyName = computed(
    () => this.names.name()?.family_name ?? this.profile().familyName,
  );
  protected readonly givenNameDraft = signal<string | null>(null);
  protected readonly familyNameDraft = signal<string | null>(null);
  protected readonly givenName = computed(() => this.givenNameDraft() ?? this.savedGivenName());
  protected readonly familyName = computed(() => this.familyNameDraft() ?? this.savedFamilyName());
  protected readonly nameChanged = computed(
    () =>
      this.givenName().trim() !== this.savedGivenName() ||
      this.familyName().trim() !== this.savedFamilyName(),
  );
  protected readonly nameValid = computed(
    () =>
      Boolean(this.givenName().trim() || this.familyName().trim()) &&
      this.givenName().length <= 100 &&
      this.familyName().length <= 100,
  );
  protected readonly nameSaving = signal(false);
  protected readonly nameFeedback = signal('');
  protected readonly nameError = signal('');
  protected readonly current = computed(() => this.photos.photo() ?? this.profile().photo);
  protected readonly preview = signal<string | null>(null);
  protected readonly feedback = signal('');
  protected readonly error = signal('');
  protected readonly preparing = signal(false);
  protected readonly saving = signal(false);

  protected cancelName(): void {
    this.givenNameDraft.set(null);
    this.familyNameDraft.set(null);
    this.nameError.set('');
    this.nameFeedback.set('');
  }

  protected async saveName(): Promise<void> {
    if (!this.nameValid() || !this.nameChanged() || this.nameSaving()) return;

    this.nameSaving.set(true);
    this.nameError.set('');
    this.nameFeedback.set('');
    try {
      await this.names.save({
        given_name: this.givenName().trim(),
        family_name: this.familyName().trim(),
      });
      this.cancelName();
      this.nameFeedback.set('Nom affiché enregistré.');
    } catch {
      this.nameError.set('Impossible d’enregistrer le nom. Réessayez.');
    } finally {
      this.nameSaving.set(false);
    }
  }

  protected async choosePhoto(input: HTMLInputElement): Promise<void> {
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;

    this.error.set('');
    this.feedback.set('');
    if (!PHOTO_TYPES.includes(file.type) || file.size > PHOTO_LIMIT) {
      this.error.set('Choisissez une image JPEG, PNG ou WebP de 10 Mo maximum.');
      return;
    }

    this.preparing.set(true);
    try {
      const bitmap = await createImageBitmap(file);
      try {
        const canvas = input.ownerDocument.createElement('canvas');
        canvas.width = canvas.height = AVATAR_SIZE;
        const context = canvas.getContext('2d');
        if (!context) throw new Error('Canvas indisponible');

        const side = Math.min(bitmap.width, bitmap.height);
        context.fillStyle = '#fff';
        context.fillRect(0, 0, AVATAR_SIZE, AVATAR_SIZE);
        context.drawImage(
          bitmap,
          (bitmap.width - side) / 2,
          (bitmap.height - side) / 2,
          side,
          side,
          0,
          0,
          AVATAR_SIZE,
          AVATAR_SIZE,
        );
        this.preview.set(canvas.toDataURL('image/jpeg', 0.85));
      } finally {
        bitmap.close();
      }
    } catch {
      this.error.set('Cette image est illisible. Choisissez un autre fichier.');
    } finally {
      this.preparing.set(false);
    }
  }

  protected removePhoto(): void {
    this.preview.set('');
    this.error.set('');
    this.feedback.set('');
  }

  protected cancel(): void {
    this.preview.set(null);
    this.error.set('');
  }

  protected async save(): Promise<void> {
    const photo = this.preview();
    if (photo === null || this.preparing() || this.saving()) return;

    this.saving.set(true);
    this.error.set('');
    try {
      await this.photos.save(photo);
      this.preview.set(null);
      this.feedback.set(photo ? 'Photo enregistrée.' : 'Photo retirée.');
    } catch {
      this.error.set('Impossible d’enregistrer la photo. Réessayez.');
    } finally {
      this.saving.set(false);
    }
  }
}

import { Component, input, signal } from '@angular/core';

@Component({
  selector: 'app-avatar',
  template: `
    @let source = photo();
    @if (source && failedPhoto() !== source) {
      <img [src]="source" alt="" referrerpolicy="no-referrer" (error)="failedPhoto.set(source)" />
    } @else {
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        aria-hidden="true"
      >
        <circle cx="12" cy="8" r="3" />
        <path d="M5.5 19v-1a4 4 0 0 1 4-4h5a4 4 0 0 1 4 4v1" stroke-linecap="round" />
      </svg>
    }
  `,
  styleUrl: './avatar.scss',
})
export class Avatar {
  readonly photo = input('');
  protected readonly failedPhoto = signal('');
}

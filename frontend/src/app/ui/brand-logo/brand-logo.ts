import { Component, input } from '@angular/core';

import { ReplayOnHover } from '../motion/replay-on-hover';

@Component({
  selector: 'app-brand-logo',
  template: `
    <svg
      [attr.viewBox]="symbolOnly() ? '109 50 186 186' : '110 54 534 176'"
      role="img"
      aria-label="Intendant"
    >
      <use href="brand/intendant-logo-anime.svg#core" />
      <use href="brand/intendant-logo-anime.svg#part-left" class="module left" />
      <use href="brand/intendant-logo-anime.svg#part-right" class="module right" />
      <use href="brand/intendant-logo-anime.svg#part-top" class="module top" />
      @if (!symbolOnly()) {
        <use href="brand/intendant-logo-anime.svg#wordmark" />
      }
    </svg>
  `,
  styleUrl: './brand-logo.scss',
  hostDirectives: [ReplayOnHover],
  host: {
    '[class.symbol-only]': 'symbolOnly()',
  },
})
export class BrandLogo {
  readonly symbolOnly = input(false);
}

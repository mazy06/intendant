import { Component, effect, inject, input, signal } from '@angular/core';

import { Api } from '../api/api';
import { lirePieceOriginale } from '../api/fn/documents/lire-piece-originale';
import { UiViewState } from '../ui/view-state/view-state';
import { XmlToken, decodeXml, previewXml } from './xml-preview-format';

const PREVIEW_LIMIT = 128 * 1024;

@Component({
  selector: 'app-received-xml-preview',
  imports: [UiViewState],
  template: `
    <section class="ui-panel" aria-label="Aperçu du XML original">
      <h4>Contenu XML</h4>
      @if (preview(); as document) {
        @if (document === 'loading') {
          <app-ui-view-state
            kind="loading"
            message="Chargement de l’aperçu XML…"
            [embedded]="true"
          />
        } @else if (document === 'unavailable') {
          <app-ui-view-state
            kind="error"
            message="L’aperçu du XML est indisponible."
            [embedded]="true"
          />
        } @else {
          @if (document.truncated) {
            <p>
              Aperçu limité aux premiers 128 Kio. Le bouton « Voir la pièce » ouvre le XML complet.
            </p>
          }
          <div class="xml-source" role="region" aria-label="Code XML" tabindex="0">
            <code>
              @for (token of document.tokens; track $index) {
                <span [class]="token.tone">{{ token.text }}</span>
              }
            </code>
          </div>
        }
      }
    </section>
  `,
  styles: `
    :host {
      display: block;
      min-inline-size: 0;
    }

    section {
      overflow: hidden;
    }

    h4,
    p {
      margin: 0;
      padding: 0.6rem 0.75rem;
      color: var(--muted);
      font-size: var(--text-label);
    }

    h4 {
      border-block-end: var(--border-subtle);
    }

    .xml-source {
      max-block-size: clamp(24rem, 68dvh, 58rem);
      overflow: auto;
      padding: 0.65rem 0.75rem;
      white-space: pre;
      font-size: var(--text-label);
      line-height: 1.65;

      &:focus-visible {
        outline-offset: -3px;
      }
    }

    .tag {
      color: #155791;
    }
    .attribute {
      color: #694094;
    }
    .value {
      color: #246034;
    }
    .comment {
      color: var(--ink-subtle);
    }
    .entity {
      color: #8d4a0f;
    }
  `,
})
export class ReceivedXmlPreview {
  private readonly api = inject(Api);

  readonly pieceId = input.required<string>();
  protected readonly preview = signal<
    { tokens: XmlToken[]; truncated: boolean } | 'loading' | 'unavailable'
  >('loading');

  constructor() {
    effect((onCleanup) => {
      const pieceId = this.pieceId();
      this.preview.set('loading');
      let active = true;
      onCleanup(() => {
        active = false;
      });

      const load = async (): Promise<void> => {
        const file = await this.api.invoke(lirePieceOriginale, { piece_id: pieceId });
        const bytes = await file.slice(0, PREVIEW_LIMIT).arrayBuffer();
        if (active)
          this.preview.set({
            tokens: previewXml(decodeXml(bytes)),
            truncated: file.size > PREVIEW_LIMIT,
          });
      };

      void load().catch(() => {
        if (active) this.preview.set('unavailable');
      });
    });
  }
}

import {
  Component,
  ElementRef,
  computed,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import type { PDFDocumentLoadingTask, PDFDocumentProxy, RenderTask } from 'pdfjs-dist';

import { Api } from '../api/api';
import { lirePieceOriginale } from '../api/fn/documents/lire-piece-originale';
import { PlagePdf } from '../api/models/plage-pdf';
import { ValidationZone } from '../api/models/validation-zone';
import { UiViewState } from '../ui/view-state/view-state';

const PDF_ASSETS = '/pdfjs/';
const FIT_ZOOM = 100;
const MAX_ZOOM = 200;
const ZOOM_STEP = 25;

@Component({
  selector: 'app-received-pdf-preview',
  imports: [MatButtonModule, UiViewState],
  template: `
    <section aria-label="Aperçu du PDF original" class="ui-panel">
      @if (pdf(); as document) {
        <div class="pdf-toolbar">
          @if (lastPage() > firstPage()) {
            <div class="pdf-navigation" role="group" aria-label="Pages du PDF">
              <button
                mat-button
                type="button"
                [disabled]="page() === firstPage()"
                (click)="page.set(page() - 1)"
              >
                Précédente
              </button>
              <span aria-live="polite">{{ page() }} / {{ document.numPages }}</span>
              <button
                mat-button
                type="button"
                [disabled]="page() === lastPage()"
                (click)="page.set(page() + 1)"
              >
                Suivante
              </button>
            </div>
          }
          <div class="pdf-zoom" role="group" aria-label="Zoom du PDF">
            <button
              mat-button
              type="button"
              aria-label="Réduire le PDF"
              [disabled]="zoom() === fitZoom"
              (click)="changeZoom(-1)"
            >
              −
            </button>
            <button
              mat-button
              type="button"
              [attr.aria-label]="'Zoom à ' + zoom() + ' %. Ajuster à la largeur'"
              title="Ajuster à la largeur"
              (click)="zoom.set(fitZoom)"
            >
              {{ zoom() }} %
            </button>
            <button
              mat-button
              type="button"
              aria-label="Agrandir le PDF"
              [disabled]="zoom() === maxZoom"
              (click)="changeZoom(1)"
            >
              +
            </button>
          </div>
        </div>
      }
      @if (failed()) {
        <app-ui-view-state
          kind="error"
          message="L’aperçu du PDF est indisponible."
          [embedded]="true"
        />
      } @else if (rendering() && !rendered()) {
        <app-ui-view-state kind="loading" message="Chargement de l’aperçu PDF…" [embedded]="true" />
      }
      <div
        class="pdf-sheet"
        role="region"
        aria-label="Page du PDF"
        tabindex="0"
        [hidden]="!rendered() || failed()"
      >
        <canvas
          #sheet
          role="img"
          [attr.aria-label]="'Page ' + page() + ' du PDF original'"
          [style.inline-size.%]="zoom()"
        ></canvas>
      </div>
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

    .pdf-toolbar,
    .pdf-navigation,
    .pdf-zoom {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: center;
      gap: 0.125rem;
      color: var(--muted);
      font-size: var(--text-label);
    }

    .pdf-toolbar {
      border-block-end: var(--border-subtle);
      padding: 0.125rem;
    }

    .pdf-zoom button {
      min-inline-size: var(--control-height);
      padding-inline: 0.45rem;
    }

    .pdf-sheet {
      max-block-size: clamp(24rem, 68dvh, 58rem);
      overflow: auto;

      &:focus-visible {
        outline-offset: -3px;
      }
    }

    canvas {
      display: block;
      inline-size: 100%;
      block-size: auto;
    }
  `,
})
export class ReceivedPdfPreview {
  private readonly api = inject(Api);
  private readonly sheet = viewChild<ElementRef<HTMLCanvasElement>>('sheet');

  readonly pieceId = input.required<string>();
  readonly range = input<PlagePdf | null>(null);
  readonly highlights = input<readonly ValidationZone[]>([]);
  readonly focusPage = input<{ page: number } | null>(null);
  protected readonly pdf = signal<PDFDocumentProxy | null>(null);
  protected readonly firstPage = computed(() => this.range()?.debut ?? 1);
  protected readonly lastPage = computed(() => this.range()?.fin ?? this.pdf()?.numPages ?? 1);
  protected readonly page = signal(1);
  protected readonly zoom = signal(FIT_ZOOM);
  protected readonly fitZoom = FIT_ZOOM;
  protected readonly maxZoom = MAX_ZOOM;
  protected readonly rendering = signal(true);
  protected readonly rendered = signal(false);
  protected readonly failed = signal(false);

  constructor() {
    effect((onCleanup) => {
      const pieceId = this.pieceId();
      const firstPage = this.firstPage();
      const lastPage = this.range()?.fin;
      let active = true;
      let loading: PDFDocumentLoadingTask | undefined;
      this.pdf.set(null);
      this.page.set(firstPage);
      this.zoom.set(FIT_ZOOM);
      this.rendering.set(true);
      this.rendered.set(false);
      this.failed.set(false);

      onCleanup(() => {
        active = false;
        void loading?.destroy().catch(() => undefined);
      });

      const load = async (): Promise<void> => {
        const [file, pdfjs] = await Promise.all([
          this.api.invoke(lirePieceOriginale, { piece_id: pieceId }),
          import('pdfjs-dist'),
        ]);
        if (file.type !== 'application/pdf') throw new Error('Type de PDF inattendu');
        const data = await file.arrayBuffer();
        if (!active) return;
        pdfjs.GlobalWorkerOptions.workerSrc = `${PDF_ASSETS}pdf.worker.min.mjs`;
        loading = pdfjs.getDocument({
          data,
          cMapUrl: `${PDF_ASSETS}cmaps/`,
          iccUrl: `${PDF_ASSETS}iccs/`,
          standardFontDataUrl: `${PDF_ASSETS}standard_fonts/`,
          wasmUrl: `${PDF_ASSETS}wasm/`,
          useWasm: false,
        });
        const document = await loading.promise;
        if (lastPage !== undefined && lastPage > document.numPages) {
          throw new Error('Plage PDF indisponible');
        }
        if (active) this.pdf.set(document);
      };

      void load().catch(() => {
        if (active) this.failed.set(true);
      });
    });

    effect(() => {
      const target = this.focusPage()?.page;
      if (target !== undefined && target >= this.firstPage() && target <= this.lastPage()) {
        this.page.set(target);
      }
    });

    effect((onCleanup) => {
      const document = this.pdf();
      const canvas = this.sheet()?.nativeElement;
      const number = this.page();
      const zoom = this.zoom() / FIT_ZOOM;
      const highlights = this.highlights().filter(
        (zone) => zone.page === number && zone.unite !== 'px',
      );
      if (!document || !canvas) return;

      let active = true;
      let render: RenderTask | undefined;
      this.rendering.set(true);
      this.failed.set(false);
      onCleanup(() => {
        active = false;
        render?.cancel();
      });

      const draw = async (): Promise<void> => {
        const page = await document.getPage(number);
        if (!active) return;
        const natural = page.getViewport({ scale: 1 });
        const viewport = page.getViewport({
          scale: Math.min(1.75 * zoom, 3072 / Math.max(natural.width, natural.height)),
        });
        canvas.width = Math.ceil(viewport.width);
        canvas.height = Math.ceil(viewport.height);
        render = page.render({ canvas, viewport });
        await render.promise;
        if (active) {
          if (highlights.length)
            paintHighlights(canvas, highlights, viewport.width / natural.width);
          this.rendered.set(true);
          this.rendering.set(false);
        }
      };

      void draw().catch(() => {
        if (active) this.failed.set(true);
      });
    });
  }

  protected changeZoom(direction: -1 | 1): void {
    this.zoom.update((zoom) =>
      Math.min(MAX_ZOOM, Math.max(FIT_ZOOM, zoom + direction * ZOOM_STEP)),
    );
  }
}

function paintHighlights(
  canvas: HTMLCanvasElement,
  highlights: readonly ValidationZone[],
  scale: number,
): void {
  const context = canvas.getContext('2d');
  if (!context) return;
  context.save();
  context.fillStyle = 'oklch(90% .14 90 / .45)';
  context.strokeStyle = 'oklch(56% .14 72)';
  for (const {
    boite: [left, top, right, bottom],
  } of highlights) {
    const box: [number, number, number, number] = [
      left * scale,
      top * scale,
      (right - left) * scale,
      (bottom - top) * scale,
    ];
    context.fillRect(...box);
    context.strokeRect(...box);
  }
  context.restore();
}

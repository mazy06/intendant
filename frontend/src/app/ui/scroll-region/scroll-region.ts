import { DestroyRef, Directive, ElementRef, afterNextRender, inject, signal } from '@angular/core';

@Directive({
  selector: '[appScrollRegion]',
  host: { '[attr.tabindex]': 'scrollable() ? 0 : null' },
})
export class UiScrollRegion {
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly destroyRef = inject(DestroyRef);
  protected readonly scrollable = signal(false);

  constructor() {
    afterNextRender(() => {
      if (typeof ResizeObserver === 'undefined') return;

      const measure = () =>
        this.scrollable.set(
          this.element.scrollHeight > this.element.clientHeight ||
            this.element.scrollWidth > this.element.clientWidth,
        );
      const resize = new ResizeObserver(measure);
      const observeContent = () => {
        resize.disconnect();
        resize.observe(this.element);
        for (const child of this.element.children) resize.observe(child);
        measure();
      };
      const content = new MutationObserver(observeContent);
      content.observe(this.element, { childList: true, subtree: true });
      observeContent();
      this.destroyRef.onDestroy(() => {
        resize.disconnect();
        content.disconnect();
      });
    });
  }
}

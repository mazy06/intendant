import { Directive, ElementRef, inject } from '@angular/core';

@Directive({
  selector: '[appReplayOnHover]',
  host: { '(pointerenter)': 'replay($event)' },
})
export class ReplayOnHover {
  private readonly element = inject<ElementRef<Element>>(ElementRef);

  protected replay(event: PointerEvent): void {
    if (event.pointerType === 'touch') return;

    for (const animation of this.element.nativeElement.getAnimations({ subtree: true })) {
      // CSS transitions for hover and focus belong to the controls themselves.
      if (!('animationName' in animation)) continue;
      animation.currentTime = 0;
      animation.play();
    }
  }
}

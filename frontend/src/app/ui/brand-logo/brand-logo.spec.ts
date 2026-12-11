import { TestBed } from '@angular/core/testing';

import { BrandLogo } from './brand-logo';

describe('BrandLogo', () => {
  it('rejoue les animations du symbole à chaque survol, même après leur fin', () => {
    const fixture = TestBed.createComponent(BrandLogo);
    fixture.componentRef.setInput('symbolOnly', true);
    fixture.detectChanges();

    const logo = fixture.nativeElement as HTMLElement;
    const animation = { animationName: 'dock', currentTime: 850, play: vi.fn() };
    const transition = { transitionProperty: 'width', currentTime: 60, play: vi.fn() };
    Object.defineProperty(logo, 'getAnimations', { value: () => [animation, transition] });

    for (let hover = 0; hover < 2; hover++) {
      animation.currentTime = 850;
      logo.dispatchEvent(new PointerEvent('pointerenter', { pointerType: 'mouse' }));
      expect(animation.currentTime).toBe(0);
    }

    logo.dispatchEvent(new PointerEvent('pointerenter', { pointerType: 'touch' }));
    expect(animation.play).toHaveBeenCalledTimes(2);
    expect(transition.play).not.toHaveBeenCalled();
  });
});

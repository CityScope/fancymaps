//__PART 0
/* Phones: FancyMaps.phone. Safe to load twice. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  if (F.phone) return;
  /** Whether the page is on a phone, upright or on its side. */
  const is = () => root.matchMedia('(max-width: 760px)').matches ||
    (root.navigator.maxTouchPoints > 0 && Math.min(root.screen.width, root.screen.height) < 820 && /Android|iPhone|iPad|iPod|Mobile/i.test(root.navigator.userAgent));
  /**
   * Calls `move(up)` when a handle is dragged up (true) or down (false) and `move()` when it is tapped.
   * @param {HTMLElement} handle
   * @param {function(boolean=)} move
   */
  const drag = (handle, move) => {
    let y0 = null;
    handle.addEventListener('click', () => move());
    handle.addEventListener('touchstart', (e) => { y0 = e.touches[0].clientY; }, { passive: true });
    handle.addEventListener('touchend', (e) => {
      const d = y0 === null ? 0 : e.changedTouches[0].clientY - y0;
      y0 = null;
      if (Math.abs(d) > 25) move(d < 0);
    });
  };
  F.phone = { is, drag };
})(window);

(function () {
  // Motion layer (GSAP + ScrollTrigger + SplitText, loaded from the CDN by build.py).
  // Decorative only: every element is fully visible before this runs, and nothing
  // here touches checkout, attribution or tracking. If GSAP didn't load, or the
  // visitor prefers reduced motion, the page simply stays static.
  var root = document.querySelector('.sut.sut-fx');
  var g = window.gsap;
  if (!root || !g) return;
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var ST = window.ScrollTrigger, Split = window.SplitText;
  if (ST) g.registerPlugin(ST);
  if (Split) g.registerPlugin(Split);

  function lines(el) {
    // Split a headline into masked lines so each slides up from behind its own edge.
    if (!Split) return [el];
    try { return new Split(el, { type: 'lines', mask: 'lines', linesClass: 'sut-line' }).lines; } catch (e) { return [el]; }
  }

  function run() {
    // Hero: headline rises line by line, then the copy, then Jack and the Risk Card.
    var hero = root.querySelector('.sut-hero, .sut-calc-hero, .sut-welcome');
    if (hero) {
      var h1 = hero.querySelector('h1');
      var tl = g.timeline({ defaults: { ease: 'power3.out' } });
      if (h1) tl.from(lines(h1), { yPercent: 105, duration: 0.9, stagger: 0.08 });
      var rest = hero.querySelectorAll('.sut-eyebrow, .sut-lead, .sut-cta-row, .sut-assure, .sut-hero-community');
      if (rest.length) tl.from(rest, { autoAlpha: 0, y: 14, duration: 0.6, stagger: 0.06 }, '-=0.55');
      var jack = hero.querySelector('.sut-hero-jack');
      if (jack) tl.from(jack, { autoAlpha: 0, y: 36, duration: 1 }, 0.15);
      var card = hero.querySelector('.sut-riskcard');
      if (card) tl.from(card, { autoAlpha: 0, x: -24, duration: 0.7 }, '-=0.5');
      // Jack drifts slightly slower than the page as you scroll past the hero.
      if (ST && jack) {
        g.to(jack, { yPercent: -5, ease: 'none',
          scrollTrigger: { trigger: hero, start: 'top top', end: 'bottom top', scrub: true } });
      }
    }

    if (!ST) return;
    // Section headlines: the same line-by-line rise, once, as they come into view.
    root.querySelectorAll('.sut-display').forEach(function (h) {
      if (hero && hero.contains(h)) return;
      g.from(lines(h), { yPercent: 105, duration: 0.85, stagger: 0.08, ease: 'power3.out',
        scrollTrigger: { trigger: h, start: 'top 88%', once: true } });
    });
    // Credentials count in as they appear: the years and labels are real text,
    // only their entrance moves.
    root.querySelectorAll('.sut-cred-list > div').forEach(function (d, i) {
      g.from(d, { autoAlpha: 0, y: 18, duration: 0.6, delay: i * 0.06, ease: 'power2.out',
        scrollTrigger: { trigger: d, start: 'top 92%', once: true } });
    });
  }

  // Split only after the fonts are in, so lines break where they will finally sit.
  var fontsReady = document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve();
  fontsReady.then(run, run);
})();

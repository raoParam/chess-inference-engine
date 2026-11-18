// benchmark/run_scenario5.js
// Scenario 5: Desktop and mobile touch interactions

async (page) => {
  const scenarioReport = {
    scenario: 'Scenario 5: Desktop and mobile touch interactions',
    desktopTrials: [],
    mobileTrials: []
  };

  // Setup mobile viewport (iPhone 14 standard: 390 x 844)
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('http://localhost:3000/analyse');
  await page.waitForTimeout(600);

  // Setup benchmark harness
  await page.evaluate(() => {
    window.__bench = {
      frames: [],
      longTasks: [],
      mutations: [],
      active: false,
      rafId: null,
      lastFrame: performance.now(),
      observer: null,
      mutationObserver: null,

      start() {
        this.frames = [];
        this.longTasks = [];
        this.mutations = [];
        this.active = true;
        this.lastFrame = performance.now();

        const onFrame = (now) => {
          if (!this.active) return;
          const delta = now - this.lastFrame;
          this.frames.push(delta);
          this.lastFrame = now;
          this.rafId = requestAnimationFrame(onFrame);
        };
        this.rafId = requestAnimationFrame(onFrame);

        if (typeof PerformanceObserver !== 'undefined') {
          try {
            this.observer = new PerformanceObserver((list) => {
              for (const entry of list.getEntries()) {
                this.longTasks.push({
                  name: entry.name,
                  duration: entry.duration,
                  startTime: entry.startTime,
                });
              }
            });
            this.observer.observe({ entryTypes: ['longtask'] });
          } catch (e) {}
        }

        const board = document.querySelector('[data-boardid]') || document.getElementById('analysis-board');
        if (board) {
          this.mutationObserver = new MutationObserver((mutations) => {
            for (const m of mutations) {
              const target = m.target;
              const isSq = target.getAttribute && target.getAttribute('data-square');
              const isPc = target.getAttribute && target.getAttribute('data-piece');
              this.mutations.push({
                type: m.type,
                isSquare: !!isSq,
                isPiece: !!isPc,
                attributeName: m.attributeName,
              });
            }
          });
          this.mutationObserver.observe(board, {
            attributes: true,
            childList: true,
            subtree: true,
            attributeFilter: ['style', 'class'],
          });
        }
      },

      stop() {
        this.active = false;
        if (this.rafId) cancelAnimationFrame(this.rafId);
        if (this.observer) this.observer.disconnect();
        if (this.mutationObserver) this.mutationObserver.disconnect();

        const sorted = [...this.frames].sort((a, b) => a - b);
        const n = sorted.length;
        const median = n ? sorted[Math.floor(n * 0.5)] : 0;
        const p95 = n ? sorted[Math.floor(n * 0.95)] : 0;
        const p99 = n ? sorted[Math.floor(n * 0.99)] : 0;
        const max = n ? sorted[n - 1] : 0;
        const avg = n ? sorted.reduce((a, b) => a + b, 0) / n : 0;

        const droppedOver25ms = this.frames.filter((f) => f > 25).length;
        const droppedOver33ms = this.frames.filter((f) => f > 33.3).length;
        const droppedOver50ms = this.frames.filter((f) => f > 50).length;

        const squareMutations = this.mutations.filter((m) => m.isSquare).length;
        const pieceMutations = this.mutations.filter((m) => m.isPiece).length;

        return {
          totalFrames: n,
          frameTimeMedian: parseFloat(median.toFixed(2)),
          frameTimeP95: parseFloat(p95.toFixed(2)),
          frameTimeP99: parseFloat(p99.toFixed(2)),
          frameTimeMax: parseFloat(max.toFixed(2)),
          frameTimeAvg: parseFloat(avg.toFixed(2)),
          droppedOver25ms,
          droppedOver33ms,
          droppedOver50ms,
          longTasksCount: this.longTasks.length,
          longTasks: this.longTasks,
          maxLongTaskMs: this.longTasks.length ? Math.max(...this.longTasks.map((t) => t.duration)) : 0,
          totalMutations: this.mutations.length,
          squareMutations,
          pieceMutations,
        };
      },
    };
  });

  async function getSquareCenter(sq) {
    return await page.evaluate((square) => {
      const el = document.querySelector(`[data-square="${square}"]`);
      if (!el) return null;
      const rect = el.getBoundingClientRect();
      return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
    }, sq);
  }

  // Simulate TouchBackend touch drag
  async function performTouchDrag(fromSq, toSq, steps = 25) {
    const from = await getSquareCenter(fromSq);
    const to = await getSquareCenter(toSq);
    if (!from || !to) throw new Error(`Missing ${fromSq} or ${toSq}`);

    const tDown = await page.evaluate(() => performance.now());

    // Dispatch touchstart
    await page.evaluate(({ from, fromSq }) => {
      const target = document.querySelector(`[data-square="${fromSq}"] [data-piece]`) || document.querySelector(`[data-square="${fromSq}"]`);
      const touch = new Touch({
        identifier: 1,
        target: target,
        clientX: from.x,
        clientY: from.y,
        pageX: from.x,
        pageY: from.y,
      });
      const event = new TouchEvent('touchstart', {
        touches: [touch],
        targetTouches: [touch],
        changedTouches: [touch],
        bubbles: true,
        cancelable: true,
      });
      target.dispatchEvent(event);
    }, { from, fromSq });

    // Initial motion past touchSlop: 3
    const tFirst = await page.evaluate(() => performance.now());
    const dx = (to.x - from.x) / steps;
    const dy = (to.y - from.y) / steps;

    for (let s = 1; s <= steps; s++) {
      const curX = from.x + dx * s;
      const curY = from.y + dy * s;
      await page.evaluate(({ curX, curY, fromSq }) => {
        const target = document.querySelector(`[data-square="${fromSq}"] [data-piece]`) || document.body;
        const touch = new Touch({
          identifier: 1,
          target: target,
          clientX: curX,
          clientY: curY,
          pageX: curX,
          pageY: curY,
        });
        const event = new TouchEvent('touchmove', {
          touches: [touch],
          targetTouches: [touch],
          changedTouches: [touch],
          bubbles: true,
          cancelable: true,
        });
        target.dispatchEvent(event);
      }, { curX, curY, fromSq });
      await page.waitForTimeout(16); // 60Hz pacing
    }

    // Dispatch touchend at target
    const tUp = await page.evaluate(() => performance.now());
    await page.evaluate(({ to, toSq }) => {
      const target = document.querySelector(`[data-square="${toSq}"]`) || document.body;
      const touch = new Touch({
        identifier: 1,
        target: target,
        clientX: to.x,
        clientY: to.y,
        pageX: to.x,
        pageY: to.y,
      });
      const event = new TouchEvent('touchend', {
        touches: [],
        targetTouches: [],
        changedTouches: [touch],
        bubbles: true,
        cancelable: true,
      });
      target.dispatchEvent(event);
    }, { to, toSq });

    await page.waitForTimeout(200);
    const tSettled = await page.evaluate(() => performance.now());

    return {
      dragStartLatency: parseFloat((tFirst - tDown).toFixed(2)),
      dragDropLatency: parseFloat((tSettled - tUp).toFixed(2)),
    };
  }

  const testMoves = [
    { from: 'e2', to: 'e4' },
    { from: 'd2', to: 'd4' },
    { from: 'g1', to: 'f3' },
    { from: 'b1', to: 'c3' },
    { from: 'c2', to: 'c4' },
    { from: 'f2', to: 'f4' },
  ];

  for (let i = 0; i < testMoves.length; i++) {
    const m = testMoves[i];
    await page.evaluate(() => window.__bench.start());
    const lat = await performTouchDrag(m.from, m.to, 25);
    const metrics = await page.evaluate(() => window.__bench.stop());

    scenarioReport.mobileTrials.push({
      iteration: i + 1,
      move: `${m.from}-${m.to}`,
      ...lat,
      ...metrics,
    });

    // Reset board
    await page.evaluate(() => {
      const resetBtn = Array.from(document.querySelectorAll('button')).find((b) => b.textContent?.includes('Reset'));
      if (resetBtn) resetBtn.click();
    });
    await page.waitForTimeout(150);
  }

  // Restore desktop viewport
  await page.setViewportSize({ width: 1440, height: 900 });

  return scenarioReport;
}
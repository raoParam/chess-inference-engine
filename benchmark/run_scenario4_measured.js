// benchmark/run_scenario4_measured.js
// Scenario 4: Click-to-move and legal-move highlighting analysis

async (page) => {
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

  // Test click-to-move responsiveness
  await page.evaluate(() => window.__bench.start());
  const t0 = await page.evaluate(() => performance.now());

  // Click e2
  const e2Center = await page.evaluate(() => {
    const r = document.querySelector('[data-square="e2"]').getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });
  await page.mouse.click(e2Center.x, e2Center.y);
  const t1 = await page.evaluate(() => performance.now());

  // Click e4
  const e4Center = await page.evaluate(() => {
    const r = document.querySelector('[data-square="e4"]').getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });
  await page.mouse.click(e4Center.x, e4Center.y);
  const t2 = await page.evaluate(() => performance.now());

  const metrics = await page.evaluate(() => window.__bench.stop());

  return {
    scenario: 'Scenario 4: Click-to-move and legal-move highlighting',
    tClickSourceMs: parseFloat((t1 - t0).toFixed(2)),
    tClickTargetMs: parseFloat((t2 - t1).toFixed(2)),
    metrics,
  };
}
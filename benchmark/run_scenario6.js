// benchmark/run_scenario6.js
// Scenario 6: Board resizing and orientation changes

async (page) => {
  await page.setViewportSize({ width: 1440, height: 900 });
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

    // Store element reference to test identity retention
    window.__initialBoardEl = document.querySelector('[data-boardid]') || document.getElementById('analysis-board');
  });

  const resizingResults = [];
  const breakpoints = [
    { name: 'Desktop (1440x900)', width: 1440, height: 900 },
    { name: 'Standard (1024x768)', width: 1024, height: 768 },
    { name: 'Tablet (768x1024)', width: 768, height: 1024 },
    { name: 'Mobile (390x844)', width: 390, height: 844 },
    { name: 'Desktop Restored (1440x900)', width: 1440, height: 900 },
  ];

  for (let i = 0; i < breakpoints.length; i++) {
    const bp = breakpoints[i];
    await page.evaluate(() => window.__bench.start());
    const t0 = await page.evaluate(() => performance.now());
    await page.setViewportSize({ width: bp.width, height: bp.height });
    await page.waitForTimeout(100);
    const t1 = await page.evaluate(() => performance.now());
    const metrics = await page.evaluate(() => window.__bench.stop());

    const boardCheck = await page.evaluate(() => {
      const cur = document.querySelector('[data-boardid]') || document.getElementById('analysis-board');
      const rect = cur ? cur.getBoundingClientRect() : { width: 0, height: 0 };
      const isSameInstance = cur === window.__initialBoardEl;
      const aspectDiff = Math.abs(rect.width - rect.height);
      return {
        width: Math.round(rect.width),
        height: Math.round(rect.height),
        isStrict1to1: aspectDiff < 2,
        isSameMountedInstance: isSameInstance,
      };
    });

    resizingResults.push({
      breakpoint: bp.name,
      resizeLatencyMs: parseFloat((t1 - t0).toFixed(2)),
      boardCheck,
      ...metrics,
    });
  }

  // Part 2: Orientation Flipping (10 iterations)
  const orientationResults = [];
  for (let i = 0; i < 10; i++) {
    await page.evaluate(() => window.__bench.start());
    const t0 = await page.evaluate(() => performance.now());

    // Press 'f' to toggle orientation
    await page.keyboard.press('f');
    await page.waitForTimeout(60);
    const t1 = await page.evaluate(() => performance.now());
    const metrics = await page.evaluate(() => window.__bench.stop());

    // Check square arrangement
    const orientCheck = await page.evaluate(() => {
      const a1 = document.querySelector('[data-square="a1"]')?.getBoundingClientRect();
      const a8 = document.querySelector('[data-square="a8"]')?.getBoundingClientRect();
      const isWhiteBottom = a1 && a8 ? a1.y > a8.y : null;
      return {
        orientation: isWhiteBottom ? 'white' : 'black',
        a1Y: a1 ? Math.round(a1.y) : null,
        a8Y: a8 ? Math.round(a8.y) : null,
      };
    });

    orientationResults.push({
      iteration: i + 1,
      toggleDurationMs: parseFloat((t1 - t0).toFixed(2)),
      orientCheck,
      ...metrics,
    });
  }

  return {
    scenario: 'Scenario 6: Board resizing and orientation changes',
    resizingResults,
    orientationResults,
  };
}
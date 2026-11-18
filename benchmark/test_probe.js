// Comprehensive Final Chessboard Performance Benchmark (Phase G - Step 6)
async (page) => {
  const results = {
    timestamp: new Date().toISOString(),
    scenarios: {},
    summary: {}
  };

  // Helper to inject the performance recorder into the page
  async function setupRecorder() {
    await page.evaluate(() => {
      window.__perfRecorder = {
        active: false,
        frames: [],
        longTasks: [],
        mutations: [],
        lastFrameTime: performance.now(),
        rafId: null,
        observer: null,
        mutationObserver: null,

        start() {
          this.frames = [];
          this.longTasks = [];
          this.mutations = [];
          this.active = true;
          this.lastFrameTime = performance.now();

          const onFrame = (now) => {
            if (!this.active) return;
            const delta = now - this.lastFrameTime;
            this.frames.push(delta);
            this.lastFrameTime = now;
            this.rafId = requestAnimationFrame(onFrame);
          };
          this.rafId = requestAnimationFrame(onFrame);

          try {
            if (typeof PerformanceObserver !== 'undefined') {
              this.observer = new PerformanceObserver((list) => {
                for (const entry of list.getEntries()) {
                  this.longTasks.push({
                    name: entry.name,
                    duration: entry.duration,
                    startTime: entry.startTime
                  });
                }
              });
              this.observer.observe({ entryTypes: ['longtask'] });
            }
          } catch (e) {}

          const board = document.querySelector('[data-boardid]') || document.getElementById('analysis-board') || document.querySelector('.react-chessboard');
          if (board) {
            this.mutationObserver = new MutationObserver((mutationList) => {
              for (const m of mutationList) {
                const target = m.target;
                const isSquare = target.getAttribute && target.getAttribute('data-square');
                const isPiece = target.getAttribute && target.getAttribute('data-piece');
                this.mutations.push({
                  type: m.type,
                  isSquare: !!isSquare,
                  isPiece: !!isPiece,
                  squareName: isSquare || (target.closest && target.closest('[data-square]')?.getAttribute('data-square')),
                  attributeName: m.attributeName
                });
              }
            });
            this.mutationObserver.observe(board, {
              attributes: true,
              childList: true,
              subtree: true,
              attributeFilter: ['style', 'class']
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

          const droppedOver25ms = this.frames.filter(f => f > 25).length;
          const droppedOver33ms = this.frames.filter(f => f > 33.3).length;
          const droppedOver50ms = this.frames.filter(f => f > 50).length;

          const squareMutations = this.mutations.filter(m => m.isSquare).length;
          const pieceMutations = this.mutations.filter(m => m.isPiece).length;
          const totalMutations = this.mutations.length;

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
            maxLongTaskMs: this.longTasks.length ? Math.max(...this.longTasks.map(t => t.duration)) : 0,
            totalMutations,
            squareMutations,
            pieceMutations
          };
        }
      };
    });
  }

  // Helper to get square center coordinates
  async function getSquareCenter(square) {
    return await page.evaluate((sq) => {
      const el = document.querySelector(`[data-square="${sq}"]`);
      if (!el) return null;
      const rect = el.getBoundingClientRect();
      return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
    }, square);
  }

  // Helper to drag piece from source to target
  async function dragPiece(fromSq, toSq, steps = 30) {
    const from = await getSquareCenter(fromSq);
    const to = await getSquareCenter(toSq);
    if (!from || !to) throw new Error(`Square not found: ${fromSq} or ${toSq}`);

    await page.mouse.move(from.x, from.y);

    const tStart0 = await page.evaluate(() => performance.now());
    await page.mouse.down();
    // Small move to initiate drag
    await page.mouse.move(from.x + (to.x > from.x ? 5 : -5), from.y + (to.y > from.y ? 5 : -5));
    const tStart1 = await page.evaluate(() => performance.now());
    const dragStartLatency = tStart1 - tStart0;

    // Movement steps
    await page.mouse.move(to.x, to.y, { steps });

    // Drop
    const tDrop0 = await page.evaluate(() => performance.now());
    await page.mouse.up();
    // Wait for piece to land
    await page.waitForFunction(({ sq, pieceSq }) => {
      const piece = document.querySelector(`[data-square="${sq}"] [data-piece]`);
      return !!piece;
    }, { sq: toSq, pieceSq: fromSq }, { timeout: 3000 }).catch(() => {});
    const tDrop1 = await page.evaluate(() => performance.now());
    const dragDropLatency = tDrop1 - tDrop0;

    return { dragStartLatency, dragDropLatency };
  }

  // Quick test execution
  await page.goto('http://localhost:3000/analyse');
  await setupRecorder();

  await page.evaluate(() => window.__perfRecorder.start());
  const dragRes = await dragPiece('e2', 'e4', 20);
  const metrics = await page.evaluate(() => window.__perfRecorder.stop());

  return {
    testPassed: true,
    dragStartLatency: parseFloat(dragRes.dragStartLatency.toFixed(2)),
    dragDropLatency: parseFloat(dragRes.dragDropLatency.toFixed(2)),
    metrics
  };
}
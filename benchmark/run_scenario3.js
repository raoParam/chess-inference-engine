// benchmark/run_scenario3.js
// Scenario 3: Rapid consecutive moves and drag operations

async (page) => {
  await page.goto('http://localhost:3000/analyse');
  await page.evaluate(() => {
    localStorage.setItem('mw_engine_settings', JSON.stringify({ multipv: 3, analysisOn: true, movetimeMs: 3000 }));
  });
  await page.reload();
  await page.waitForTimeout(1000);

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

  async function rapidDrag(fromSq, toSq, steps = 15) {
    const from = await getSquareCenter(fromSq);
    const to = await getSquareCenter(toSq);
    if (!from || !to) throw new Error(`Missing ${fromSq} or ${toSq}`);

    await page.mouse.move(from.x, from.y);
    const tDown = await page.evaluate(() => performance.now());
    await page.mouse.down();
    await page.mouse.move(to.x, to.y, { steps });
    const tUp = await page.evaluate(() => performance.now());
    await page.mouse.up();
    await page.waitForTimeout(60); // fast blitz pacing

    return {
      dragDuration: tUp - tDown,
    };
  }

  // Reset board
  await page.evaluate(() => {
    const resetBtn = Array.from(document.querySelectorAll('button')).find((b) => b.textContent?.includes('Reset'));
    if (resetBtn) resetBtn.click();
  });
  await page.waitForTimeout(500);

  // Rapid 10-move sequence (Giuoco Piano opening)
  const rapidMoves = [
    { from: 'e2', to: 'e4', san: 'e4' },
    { from: 'e7', to: 'e5', san: 'e5' },
    { from: 'g1', to: 'f3', san: 'Nf3' },
    { from: 'b8', to: 'c6', san: 'Nc6' },
    { from: 'f1', to: 'c4', san: 'Bc4' },
    { from: 'f8', to: 'c5', san: 'Bc5' },
    { from: 'c2', to: 'c3', san: 'c3' },
    { from: 'g8', to: 'f6', san: 'Nf6' },
    { from: 'd2', to: 'd4', san: 'd4' },
    { from: 'e5', to: 'd4', san: 'exd4' },
  ];

  // Start continuous frame recording across the entire blitz session
  await page.evaluate(() => window.__bench.start());
  const startTime = Date.now();

  const moveLatencies = [];
  for (let i = 0; i < rapidMoves.length; i++) {
    const m = rapidMoves[i];
    const lat = await rapidDrag(m.from, m.to, 12);
    moveLatencies.push({ moveIndex: i + 1, move: `${m.from}-${m.to}`, ...lat });
  }

  const sessionDurationMs = Date.now() - startTime;
  const metrics = await page.evaluate(() => window.__bench.stop());

  // Verify board state
  const finalState = await page.evaluate(() => {
    const text = document.body.innerText;
    const movesRecorded = document.querySelectorAll('[class*="move"], [role="button"]').length;
    const piecesRemaining = document.querySelectorAll('[data-piece]').length;
    return {
      piecesRemaining,
      hasText: text.includes('10 half-moves') || text.includes('d4') || text.includes('c3'),
    };
  });

  return {
    scenario: 'Scenario 3: Rapid consecutive moves and drag operations',
    movesCount: rapidMoves.length,
    sessionDurationMs,
    avgMovePacingMs: parseFloat((sessionDurationMs / rapidMoves.length).toFixed(1)),
    moveLatencies,
    finalState,
    metrics,
  };
}
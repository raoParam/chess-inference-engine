// benchmark/run_scenario4.js
// Scenario 4: Click-to-move and legal-move highlighting

async (page) => {
  await page.goto('http://localhost:3000/analyse');
  await page.evaluate(() => {
    localStorage.setItem('mw_engine_settings', JSON.stringify({ multipv: 3, analysisOn: false }));
  });
  await page.reload();
  await page.waitForTimeout(800);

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

  // Pieces to test click-to-move
  const clickMoves = [
    { piece: 'Pawn (e2-e4)', from: 'e2', to: 'e4', expectedIndicatorCount: 2 }, // e3, e4
    { piece: 'Knight (g1-f3)', from: 'g1', to: 'f3', expectedIndicatorCount: 2 }, // f3, h3
    { piece: 'Pawn (d2-d4)', from: 'd2', to: 'd4', expectedIndicatorCount: 2 }, // d3, d4
    { piece: 'Bishop (c1-g5)', from: 'c1', to: 'g5', setup: ['d2-d4'], expectedIndicatorCount: 5 },
    { piece: 'Pawn (c2-c4)', from: 'c2', to: 'c4', expectedIndicatorCount: 2 },
    { piece: 'Knight (b1-c3)', from: 'b1', to: 'c3', expectedIndicatorCount: 2 },
    { piece: 'Pawn (b2-b3)', from: 'b2', to: 'b3', expectedIndicatorCount: 2 },
    { piece: 'Pawn (g2-g3)', from: 'g2', to: 'g3', expectedIndicatorCount: 2 },
  ];

  const clickTrials = [];

  for (let i = 0; i < clickMoves.length; i++) {
    const item = clickMoves[i];

    // Reset board
    await page.evaluate(() => {
      const resetBtn = Array.from(document.querySelectorAll('button')).find((b) => b.textContent?.includes('Reset'));
      if (resetBtn) resetBtn.click();
    });
    await page.waitForTimeout(100);

    // Setup prerequisites if any (e.g. open diagonal for bishop)
    if (item.setup) {
      for (const m of item.setup) {
        const [sf, st] = m.split('-');
        const c1 = await getSquareCenter(sf);
        const c2 = await getSquareCenter(st);
        await page.mouse.click(c1.x, c1.y);
        await page.waitForTimeout(50);
        await page.mouse.click(c2.x, c2.y);
        await page.waitForTimeout(100);
      }
    }

    const fromCenter = await getSquareCenter(item.from);
    const toCenter = await getSquareCenter(item.to);

    await page.evaluate(() => window.__bench.start());

    // 1. Click source square and measure highlight appearance latency
    const tClick0 = await page.evaluate(() => performance.now());
    await page.mouse.click(fromCenter.x, fromCenter.y);

    // Wait for legal move indicator (radial dot or style) to appear
    const highlightCheck = await page.waitForFunction((sq) => {
      const targetSq = document.querySelector(`[data-square="${sq}"]`);
      if (!targetSq) return false;
      const bg = targetSq.getAttribute('style') || '';
      return bg.includes('radial-gradient') || bg.includes('rgba');
    }, item.to, { timeout: 1500 }).catch(() => null);

    const tHighlight = await page.evaluate(() => performance.now());
    const highlightLatencyMs = parseFloat((tHighlight - tClick0).toFixed(2));

    // Count how many squares have legal move indicators
    const indicatorCount = await page.evaluate(() => {
      const squares = document.querySelectorAll('[data-square]');
      let count = 0;
      for (const s of squares) {
        const st = s.getAttribute('style') || '';
        if (st.includes('radial-gradient')) count++;
      }
      return count;
    });

    // 2. Click target destination square and measure move completion latency
    const tTargetClick0 = await page.evaluate(() => performance.now());
    await page.mouse.click(toCenter.x, toCenter.y);

    // Wait for piece to arrive in destination square
    await page.waitForFunction((targetSq) => {
      const piece = document.querySelector(`[data-square="${targetSq}"] [data-piece]`);
      return !!piece;
    }, item.to, { timeout: 1500 }).catch(() => null);

    const tMoveSettled = await page.evaluate(() => performance.now());
    const moveLatencyMs = parseFloat((tMoveSettled - tTargetClick0).toFixed(2));

    const metrics = await page.evaluate(() => window.__bench.stop());

    clickTrials.push({
      iteration: i + 1,
      pieceTest: item.piece,
      highlightLatencyMs,
      indicatorCount,
      moveLatencyMs,
      ...metrics,
    });
  }

  return {
    scenario: 'Scenario 4: Click-to-move and legal-move highlighting',
    iterations: clickTrials.length,
    trials: clickTrials,
  };
}
// benchmark/run_scenario2.js
// Scenario 2: Dragging pieces during active Stockfish analysis (MultiPV 3)

async (page) => {
  const scenarioReport = {
    scenario: 'Scenario 2: Dragging pieces during active Stockfish analysis (MultiPV 3)',
    iterations: 0,
    trials: []
  };

  async function injectBenchmarkHarness() {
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
        dragEvents: {
          downTime: 0,
          firstMoveTime: 0,
          upTime: 0,
          settledTime: 0,
          dragMutations: 0,
          squareMutations: 0,
          pieceMutations: 0,
          isDragging: false,
        },

        start() {
          this.frames = [];
          this.longTasks = [];
          this.mutations = [];
          this.active = true;
          this.lastFrame = performance.now();
          this.dragEvents = {
            downTime: 0,
            firstMoveTime: 0,
            upTime: 0,
            settledTime: 0,
            dragMutations: 0,
            squareMutations: 0,
            pieceMutations: 0,
            isDragging: false,
          };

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
                if (this.dragEvents.isDragging) {
                  this.dragEvents.dragMutations++;
                  if (isSq) this.dragEvents.squareMutations++;
                  if (isPc) this.dragEvents.pieceMutations++;
                }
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
            dragEvents: this.dragEvents,
          };
        },
      };

      window.addEventListener('mousedown', () => {
        if (window.__bench && window.__bench.active) {
          window.__bench.dragEvents.downTime = performance.now();
          window.__bench.dragEvents.isDragging = true;
        }
      }, true);

      window.addEventListener('mousemove', (e) => {
        if (window.__bench && window.__bench.active && window.__bench.dragEvents.isDragging && e.buttons === 1) {
          if (!window.__bench.dragEvents.firstMoveTime) {
            window.__bench.dragEvents.firstMoveTime = performance.now();
          }
        }
      }, true);

      window.addEventListener('mouseup', () => {
        if (window.__bench && window.__bench.active) {
          window.__bench.dragEvents.upTime = performance.now();
          window.__bench.dragEvents.isDragging = false;
        }
      }, true);
    });
  }

  async function getSquareCenter(sq) {
    return await page.evaluate((square) => {
      const el = document.querySelector(`[data-square="${square}"]`);
      if (!el) return null;
      const rect = el.getBoundingClientRect();
      return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
    }, sq);
  }

  async function performDrag(fromSq, toSq, steps = 35) {
    const from = await getSquareCenter(fromSq);
    const to = await getSquareCenter(toSq);
    if (!from || !to) throw new Error(`Could not find square ${fromSq} or ${toSq}`);

    await page.mouse.move(from.x, from.y);
    const tDown = await page.evaluate(() => performance.now());
    await page.mouse.down();

    const dx = to.x > from.x ? 6 : -6;
    const dy = to.y > from.y ? 6 : -6;
    await page.mouse.move(from.x + dx, from.y + dy, { steps: 2 });
    const tFirstMove = await page.evaluate(() => performance.now());

    await page.mouse.move(to.x, to.y, { steps });

    const tUp = await page.evaluate(() => performance.now());
    await page.mouse.up();

    await page.waitForFunction((targetSq) => {
      const p = document.querySelector(`[data-square="${targetSq}"] [data-piece]`);
      return !!p;
    }, toSq, { timeout: 3000 }).catch(() => {});
    const tSettled = await page.evaluate(() => performance.now());

    return {
      dragStartLatency: parseFloat((tFirstMove - tDown).toFixed(2)),
      dragDropLatency: parseFloat((tSettled - tUp).toFixed(2)),
    };
  }

  // Setup page with Stockfish enabled MultiPV 3
  await page.goto('http://localhost:3000/analyse');
  await page.evaluate(() => {
    localStorage.setItem('mw_engine_settings', JSON.stringify({ multipv: 3, analysisOn: true, movetimeMs: 3000 }));
  });
  await page.reload();
  await page.waitForTimeout(1000);
  await injectBenchmarkHarness();

  // Reset board to starting position
  await page.evaluate(() => {
    const resetBtn = Array.from(document.querySelectorAll('button')).find((b) => b.textContent?.includes('Reset'));
    if (resetBtn) resetBtn.click();
  });
  await page.waitForTimeout(1500);

  const testMoves = [
    { from: 'e2', to: 'e4' },
    { from: 'd2', to: 'd4' },
    { from: 'g1', to: 'f3' },
    { from: 'b1', to: 'c3' },
    { from: 'c2', to: 'c4' },
    { from: 'f2', to: 'f4' },
    { from: 'b2', to: 'b3' },
    { from: 'g2', to: 'g3' },
    { from: 'a2', to: 'a4' },
    { from: 'h2', to: 'h4' },
  ];

  for (let i = 0; i < testMoves.length; i++) {
    const move = testMoves[i];

    // Read engine status before drag
    const engineDepthBefore = await page.evaluate(() => {
      const text = document.body.innerText;
      const m = text.match(/d(\d+)/);
      return m ? parseInt(m[1], 10) : 0;
    });

    await page.evaluate(() => window.__bench.start());
    const latencies = await performDrag(move.from, move.to, 35);
    const metrics = await page.evaluate(() => window.__bench.stop());

    // Wait for engine evaluation on the new position
    await page.waitForTimeout(500);
    const engineStateAfter = await page.evaluate(() => {
      const text = document.body.innerText;
      const m = text.match(/d(\d+)/);
      const evalMatch = text.match(/([+-]?\d+\.\d+)/);
      return {
        depth: m ? parseInt(m[1], 10) : 0,
        evalText: evalMatch ? evalMatch[1] : null,
      };
    });

    scenarioReport.trials.push({
      iteration: i + 1,
      move: `${move.from}-${move.to}`,
      engineDepthBefore,
      engineStateAfter,
      ...latencies,
      ...metrics,
    });

    // Reset board back to initial state
    await page.evaluate(() => {
      const resetBtn = Array.from(document.querySelectorAll('button')).find((b) => b.textContent?.includes('Reset'));
      if (resetBtn) resetBtn.click();
    });
    await page.waitForTimeout(400); // allow engine to restart analysis
  }

  scenarioReport.iterations = scenarioReport.trials.length;
  return scenarioReport;
}
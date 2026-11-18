async (page) => {
  await page.goto('http://localhost:3000/analyse');
  await page.waitForTimeout(500);

  // Setup precision measurement in browser
  await page.evaluate(() => {
    window.__dragStats = {
      dragStartLatencies: [],
      dragDropLatencies: [],
      dragPhaseMutations: { squares: 0, pieces: 0, others: 0 },
      dropPhaseMutations: { squares: 0, pieces: 0, others: 0 },
      isDragging: false,
      isDropping: false,
      tDown: 0,
      tUp: 0
    };

    window.addEventListener('mousedown', (e) => {
      window.__dragStats.tDown = performance.now();
      window.__dragStats.isDragging = true;
    }, true);

    window.addEventListener('mousemove', (e) => {
      if (window.__dragStats.isDragging && window.__dragStats.tDown > 0 && e.buttons === 1) {
        // Measure first move latency
        window.__dragStats.dragStartLatencies.push(performance.now() - window.__dragStats.tDown);
        window.__dragStats.tDown = 0; // only first move
      }
    }, true);

    window.addEventListener('mouseup', (e) => {
      window.__dragStats.tUp = performance.now();
      window.__dragStats.isDragging = false;
      window.__dragStats.isDropping = true;
    }, true);

    const board = document.querySelector('[data-boardid]') || document.getElementById('analysis-board');
    if (board) {
      const observer = new MutationObserver((mutations) => {
        for (const m of mutations) {
          const isSq = m.target.getAttribute && m.target.getAttribute('data-square');
          const isPc = m.target.getAttribute && m.target.getAttribute('data-piece');
          if (window.__dragStats.isDragging) {
            if (isSq) window.__dragStats.dragPhaseMutations.squares++;
            else if (isPc) window.__dragStats.dragPhaseMutations.pieces++;
            else window.__dragStats.dragPhaseMutations.others++;
          } else if (window.__dragStats.isDropping) {
            if (isSq) window.__dragStats.dropPhaseMutations.squares++;
            else if (isPc) window.__dragStats.dropPhaseMutations.pieces++;
            else window.__dragStats.dropPhaseMutations.others++;
          }
        }
      });
      observer.observe(board, { attributes: true, childList: true, subtree: true, attributeFilter: ['style', 'class'] });
    }
  });

  // Execute drag from e2 to e4
  const e2Center = await page.evaluate(() => {
    const r = document.querySelector('[data-square="e2"]').getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });
  const e4Center = await page.evaluate(() => {
    const r = document.querySelector('[data-square="e4"]').getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });

  await page.mouse.move(e2Center.x, e2Center.y);
  await page.mouse.down();
  await page.mouse.move(e2Center.x, e2Center.y - 10, { steps: 2 });
  await page.mouse.move(e4Center.x, e4Center.y, { steps: 20 });
  await page.mouse.up();
  await page.waitForTimeout(300);

  return await page.evaluate(() => {
    return {
      dragStartLatencyMs: window.__dragStats.dragStartLatencies[0] || null,
      dragPhaseMutations: window.__dragStats.dragPhaseMutations,
      dropPhaseMutations: window.__dragStats.dropPhaseMutations
    };
  });
}
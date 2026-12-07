const inset = 14;
const gap = 12;
const angleStep = Math.PI / 12;
const ringSteps = [0, ...Array.from({ length: 11 }, (_, index) => [index + 1, -index - 1]).flat(), 12];

function columnsFor(width) {
  if (width >= 960) return 4;
  if (width >= 630) return 3;
  return width >= 250 ? 2 : 1;
}

function paddingFor(width) {
  return Math.min(inset, width / 8);
}

export function diameterForContent(length, width) {
  const natural = 112 + 134 * (1 - Math.exp(-Math.max(0, length) / 120));
  const scale = Math.min(1, Math.max(0.68, width / 540));
  const columnLimit = width / columnsFor(width) - 2 * paddingFor(width);
  return Math.max(1, Math.min(natural * scale, columnLimit));
}

export function boardHeight(circles) {
  return Math.max(460, Math.ceil(Math.max(0, ...circles.map(({ y, radius }) => y + radius)) + 100));
}

function fitCenter(circle, point, width, height = Infinity) {
  const edge = circle.radius + paddingFor(width);
  return {
    ...circle,
    x: Math.min(Math.max(edge, width - edge), Math.max(edge, point.x)),
    y: Math.min(Math.max(edge, height - edge), Math.max(edge, point.y))
  };
}

function distanceSquared(a, b) {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

export function overlaps(a, b) {
  return distanceSquared(a, b) < (a.radius + b.radius + gap) ** 2 - 0.01;
}

function nearbySpace(circle, origin, occupied, width, heading = 0) {
  const fitted = fitCenter(circle, origin, width);
  const fits = (candidate) => occupied.every((other) => !overlaps(candidate, other));
  if (fits(fitted)) return fitted;

  // Search just outside each nearby circle. The closest legal center wins.
  let best = null;
  let bestDistance = Infinity;
  for (const neighbor of occupied) {
    const dx = fitted.x - neighbor.x;
    const dy = fitted.y - neighbor.y;
    const angle = Math.hypot(dx, dy) < 0.5 ? heading : Math.atan2(dy, dx);
    const reach = circle.radius + neighbor.radius + gap + 0.25;
    for (const step of ringSteps) {
      const direction = angle + step * angleStep;
      const candidate = fitCenter(circle, {
        x: neighbor.x + reach * Math.cos(direction),
        y: neighbor.y + reach * Math.sin(direction)
      }, width);
      const distance = distanceSquared(candidate, fitted);
      if (distance < bestDistance - 0.001 && fits(candidate)) {
        best = candidate;
        bestDistance = distance;
      }
    }
  }
  if (best) return best;

  const bottom = Math.max(...occupied.map(({ y, radius }) => y + radius));
  return fitCenter(circle, { x: fitted.x, y: bottom + circle.radius + gap }, width);
}

function restorePoint(saved, width) {
  if (!Array.isArray(saved) || saved.length !== 2) return null;
  const [x, y] = saved;
  if (!Number.isFinite(x) || !Number.isFinite(y) || x < 0 || x > 1 || y < 0 || y > 100) return null;
  return { x: x * width, y: y * width };
}

export function initialLayout(items, width, saved = {}) {
  const columns = columnsFor(width);
  const circles = items.map(({ id, length }) => ({ id, radius: diameterForContent(length, width) / 2 }));
  const defaults = [];
  let top = paddingFor(width) + 8;

  for (let index = 0; index < circles.length; index += columns) {
    const row = circles.slice(index, index + columns);
    const radius = Math.max(...row.map((circle) => circle.radius));
    row.forEach((circle, column) => {
      defaults.push({
        ...circle,
        x: (column + 0.5) * width / columns,
        y: top + radius
      });
    });
    top += 2 * radius + 22;
  }

  const positions = new Map();
  // Preserve user placements before filling in bubbles that have no saved center.
  for (const circle of defaults) {
    const point = restorePoint(saved[circle.id], width);
    if (point) positions.set(circle.id, nearbySpace(circle, point, [...positions.values()], width));
  }
  for (const circle of defaults) {
    if (!positions.has(circle.id)) {
      positions.set(circle.id, nearbySpace(circle, circle, [...positions.values()], width));
    }
  }
  return defaults.map(({ id }) => positions.get(id));
}

export function dropBubble(layout, id, point, width, height, heading = 0) {
  const bubble = layout.find((circle) => circle.id === id);
  if (!bubble) return layout;

  const dropped = fitCenter(bubble, point, width, height);
  const placed = [dropped];
  const displaced = [];
  for (const circle of layout) {
    if (circle.id === id) continue;
    (overlaps(circle, dropped) ? displaced : placed).push(circle);
  }
  displaced.sort((a, b) => distanceSquared(a, dropped) - distanceSquared(b, dropped));
  for (const circle of displaced) {
    placed.push(nearbySpace(circle, circle, placed, width, heading));
  }

  const positions = new Map(placed.map((circle) => [circle.id, circle]));
  return layout.map((circle) => positions.get(circle.id));
}

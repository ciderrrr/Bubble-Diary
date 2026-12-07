import { boardHeight, dropBubble, initialLayout } from "./bubble-layout.mjs";

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const dragThreshold = 6;
const burstDuration = 285;
const arrowMoves = {
  ArrowLeft: [-24, 0],
  ArrowRight: [24, 0],
  ArrowUp: [0, -24],
  ArrowDown: [0, 24]
};

function openBubble({ slot, orb, link }) {
  if (slot.classList.contains("is-popping")) return;
  if (reducedMotion.matches) {
    window.location.assign(link.href);
    return;
  }

  const spray = document.createElement("span");
  spray.className = "bubble-spray";
  spray.setAttribute("aria-hidden", "true");
  const radius = orb.offsetWidth / 2;
  for (let i = 0; i < 8; i += 1) {
    const drop = document.createElement("i");
    const angle = i * Math.PI / 4 + 0.12;
    const distance = radius * (1.13 + (i % 3) * 0.13);
    drop.style.setProperty("--drop-x", (Math.cos(angle) * distance).toFixed(1) + "px");
    drop.style.setProperty("--drop-y", (Math.sin(angle) * distance).toFixed(1) + "px");
    drop.style.setProperty("--drop-size", (4 + i % 3 * 2) + "px");
    spray.append(drop);
  }
  orb.append(spray);
  slot.classList.add("is-popping");
  window.setTimeout(() => window.location.assign(link.href), burstDuration);
}

function arrangeBubbles(board) {
  const bubbles = [...board.querySelectorAll("[data-bubble]")].map((slot) => ({
    slot,
    id: slot.dataset.bubbleId,
    length: Number(slot.dataset.contentLength),
    orb: slot.querySelector(".bubble-orb"),
    link: slot.querySelector(".bubble-open"),
    suppressClick: false
  }));
  const byId = new Map(bubbles.map((bubble) => [bubble.id, bubble]));
  const storageKey = "bubble-diary:positions:" + board.dataset.owner;
  let width = 0;
  let layout = [];
  let gesture = null;
  let frame = 0;

  function loadPositions() {
    try {
      const saved = JSON.parse(window.localStorage.getItem(storageKey));
      return saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {};
    } catch {
      return {};
    }
  }

  function commit(next, id) {
    const saved = loadPositions();
    for (const [index, circle] of next.entries()) {
      const previous = layout[index];
      if (circle.id === id || circle.x !== previous.x || circle.y !== previous.y) {
        saved[circle.id] = [circle.x / width, circle.y / width];
      }
    }
    layout = next;
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(saved));
    } catch {
      // Placement still works for the current page if storage is unavailable.
    }
  }

  function render(circles, height = boardHeight(circles)) {
    board.style.height = height + "px";
    for (const circle of circles) {
      const { style } = byId.get(circle.id).slot;
      style.setProperty("--diameter", 2 * circle.radius + "px");
      style.setProperty("--bubble-left", circle.x - circle.radius + "px");
      style.setProperty("--bubble-top", circle.y - circle.radius + "px");
    }
  }

  function stopGesture() {
    if (!gesture) return;
    const { bubble, pointer, dragging } = gesture;
    gesture = null;
    if (frame) {
      cancelAnimationFrame(frame);
      frame = 0;
    }
    bubble.suppressClick = dragging;
    bubble.slot.classList.remove("is-pressed", "is-dragging");
    bubble.slot.style.removeProperty("--stretch");
    bubble.slot.style.removeProperty("--squash");
    if (bubble.link.hasPointerCapture(pointer)) bubble.link.releasePointerCapture(pointer);
    render(layout);
  }

  function fitToWidth(force = false) {
    const available = board.clientWidth;
    if (!available || (!force && available === width)) return;
    delete board.dataset.animate;
    stopGesture();
    width = available;
    layout = initialLayout(bubbles, width, loadPositions());
    render(layout);
    board.dataset.enhanced = "";
    document.getElementById("bubble-board-help").hidden = false;
  }

  function showDrag(drag) {
    const bounds = board.getBoundingClientRect();
    const next = dropBubble(layout, drag.bubble.id, {
      x: drag.x - bounds.left - drag.offsetX,
      y: drag.y - bounds.top - drag.offsetY
    }, width, drag.height, drag.heading);
    render(next, Math.max(drag.height, boardHeight(next)));

    if (!reducedMotion.matches) {
      const distance = Math.hypot(drag.x - drag.startX, drag.y - drag.startY);
      const stretch = 1 + Math.min(0.24, 0.055 + distance / 560);
      const { style } = drag.bubble.slot;
      style.setProperty("--drag-angle", drag.heading + "rad");
      style.setProperty("--stretch", stretch.toFixed(3));
      style.setProperty("--squash", (1 / Math.sqrt(stretch)).toFixed(3));
    }
    return next;
  }

  function renderDragFrame() {
    frame = 0;
    if (!gesture?.dragging) return;
    const previousScroll = window.scrollY;
    const topSpace = gesture.y;
    const bottomSpace = window.innerHeight - gesture.y;
    if (topSpace < 70) window.scrollBy(0, -Math.min(18, (70 - topSpace) / 4));
    else if (bottomSpace < 70) window.scrollBy(0, Math.min(18, (70 - bottomSpace) / 4));
    showDrag(gesture);
    if (window.scrollY !== previousScroll) scheduleDragFrame();
  }

  function scheduleDragFrame() {
    if (gesture?.dragging && !frame) frame = requestAnimationFrame(renderDragFrame);
  }

  function updatePointer(drag, event) {
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    if (Math.hypot(dx, dy) > 0.5) drag.heading = Math.atan2(dy, dx);
    drag.x = event.clientX;
    drag.y = event.clientY;
  }

  for (const bubble of bubbles) {
    const { id, slot, link } = bubble;

    link.addEventListener("pointerdown", (event) => {
      if (!width || gesture || !event.isPrimary || event.button !== 0 ||
          event.ctrlKey || event.metaKey || event.shiftKey || event.altKey ||
          slot.classList.contains("is-popping")) return;

      const rect = slot.getBoundingClientRect();
      bubble.suppressClick = false;
      gesture = {
        bubble, pointer: event.pointerId, dragging: false, heading: 0,
        x: event.clientX, y: event.clientY, startX: event.clientX, startY: event.clientY,
        offsetX: event.clientX - rect.left - rect.width / 2,
        offsetY: event.clientY - rect.top - rect.height / 2,
        height: board.clientHeight, startedAt: performance.now()
      };
      link.setPointerCapture(event.pointerId);
      slot.classList.add("is-pressed");
    });

    link.addEventListener("pointermove", (event) => {
      if (gesture?.bubble !== bubble || gesture.pointer !== event.pointerId) return;
      updatePointer(gesture, event);
      const distance = Math.hypot(gesture.x - gesture.startX, gesture.y - gesture.startY);
      if (!gesture.dragging && distance >= dragThreshold) {
        gesture.dragging = true;
        board.dataset.animate = "";
        slot.classList.remove("is-pressed");
        slot.classList.add("is-dragging");
      }
      scheduleDragFrame();
    });

    const finish = (event) => {
      if (gesture?.bubble !== bubble || gesture.pointer !== event.pointerId) return;
      const released = event.type === "pointerup";
      const tapped = released && event.pointerType === "touch" && !gesture.dragging &&
        performance.now() - gesture.startedAt < 650;

      if (released && gesture.dragging) {
        updatePointer(gesture, event);
        commit(showDrag(gesture), id);
      }
      stopGesture();
      // Touch browsers do not always generate a click after a previous drag.
      if (tapped) {
        bubble.suppressClick = true;
        openBubble(bubble);
      }
    };
    link.addEventListener("pointerup", finish);
    link.addEventListener("pointercancel", finish);
    link.addEventListener("lostpointercapture", finish);

    link.addEventListener("click", (event) => {
      if (event.detail > 0 && bubble.suppressClick) {
        bubble.suppressClick = false;
        event.preventDefault();
        return;
      }
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || reducedMotion.matches) return;
      event.preventDefault();
      openBubble(bubble);
    });

    link.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && gesture) {
        event.preventDefault();
        stopGesture();
        return;
      }
      if (gesture || !event.shiftKey || event.ctrlKey || event.metaKey || event.altKey ||
          !Object.hasOwn(arrowMoves, event.key)) return;
      const circle = layout.find((item) => item.id === id);
      if (!circle) return;
      event.preventDefault();
      const [dx, dy] = arrowMoves[event.key];
      board.dataset.animate = "";
      commit(dropBubble(layout, id, { x: circle.x + dx, y: circle.y + dy }, width,
        boardHeight(layout), Math.atan2(dy, dx)), id);
      render(layout);
    });
  }

  fitToWidth();
  new ResizeObserver(() => fitToWidth()).observe(board);
  window.addEventListener("scroll", scheduleDragFrame, { passive: true });
  window.addEventListener("pageshow", (event) => {
    for (const { slot, orb } of bubbles) {
      slot.classList.remove("is-popping");
      orb.querySelector(".bubble-spray")?.remove();
    }
    if (event.persisted) fitToWidth(true);
  });
}

const board = document.querySelector("[data-bubble-board]");
if (board) arrangeBubbles(board);

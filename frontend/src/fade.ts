// Difumina lo más antiguo de un panel: cada mensaje, tarea o fila se desenfoca según lo cerca que
// está del borde por el que se va. Al desplazarse sale de esa zona y se lee nítido.

const MAX_BLUR_PX = 5;
const MAX_ZONE_PX = 340;
/** Distancia al final del panel en la que el efecto aparece poco a poco. */
const EASE_PX = 60;

export const zoneHeight = (boxHeight: number): number => Math.min(MAX_ZONE_PX, boxHeight * 0.55);

/** Desenfoque de un elemento. `distance`: del borde del panel a su lado más alejado de él. */
export function blurAt(distance: number, zone: number, strength: number): number {
  const depth = Math.min(Math.max(1 - distance / zone, 0), 1);
  return Math.round(MAX_BLUR_PX * depth ** 1.5 * strength * 10) / 10;
}

/** `edge`: por dónde quedan los datos antiguos. Si no hay nada más allá, todo se ve nítido. */
export function fadeOldest(box: HTMLElement, edge: "top" | "bottom") {
  box.classList.add("difumina");
  box.dataset.borde = edge;
  let frame = 0;
  const paint = () => {
    frame = 0;
    const hidden = edge === "top" ? box.scrollTop : box.scrollHeight - box.clientHeight - box.scrollTop;
    const strength = Math.min(Math.max(hidden / EASE_PX, 0), 1);
    const zone = zoneHeight(box.clientHeight);
    const area = box.getBoundingClientRect();
    const items = [...box.children] as HTMLElement[];
    const blurs = items.map((item) => {
      const r = item.getBoundingClientRect();
      return blurAt(edge === "top" ? r.bottom - area.top : area.bottom - r.top, zone, strength);
    });
    // Se mide todo antes de escribir, para no recalcular la página con cada elemento.
    items.forEach((item, i) => {
      const filter = blurs[i] ? `blur(${blurs[i]}px)` : "";
      if (item.style.filter !== filter) item.style.filter = filter;
    });
    box.style.setProperty("--zona", `${zone}px`);
    box.style.setProperty("--borde-visible", String(1 - 0.9 * strength));
  };
  const update = () => (frame ||= requestAnimationFrame(paint));
  box.addEventListener("scroll", update, { passive: true });
  new ResizeObserver(update).observe(box);
  new MutationObserver(update).observe(box, {
    childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["open"],
  });
  update();
}

// Modo claro y oscuro. El primer valor lo fija el script de index.html, antes de pintar.

export type Theme = "claro" | "oscuro";
const KEY = "tema";

/** La elección guardada manda; si no hay, la preferencia del sistema. */
export function resolveTheme(saved: string | null, prefersLight: boolean): Theme {
  if (saved === "claro" || saved === "oscuro") return saved;
  return prefersLight ? "claro" : "oscuro";
}

function savedTheme(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null; // almacenamiento bloqueado: se sigue al sistema
  }
}

export function initTheme(button: HTMLButtonElement) {
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: light)");

  const apply = (theme: Theme) => {
    root.dataset.tema = theme;
    const next = theme === "claro" ? "oscuro" : "claro";
    button.title = `Cambiar a modo ${next}`;
    button.setAttribute("aria-label", button.title);
    button.querySelector("use")!.setAttribute("href", `#i-${next}`);
  };

  button.addEventListener("click", () => {
    const next: Theme = root.dataset.tema === "claro" ? "oscuro" : "claro";
    try {
      localStorage.setItem(KEY, next);
    } catch {
      // sin almacenamiento, la elección dura hasta recargar
    }
    apply(next);
  });
  system.addEventListener("change", () => apply(resolveTheme(savedTheme(), system.matches)));
  apply(resolveTheme(savedTheme(), system.matches));
}

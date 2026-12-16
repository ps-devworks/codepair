import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { cx } from "./api";

/** Slides its children up the first time they scroll into view. */
export function Reveal({ children, delay = 0, className, as: Tag = "div" }: { children: any; delay?: number; className?: string; as?: any }) {
  const ref = useRef<HTMLElement>(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (!("IntersectionObserver" in window)) { setShown(true); return; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setShown(true); io.disconnect(); } }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return <Tag ref={ref} className={cx("reveal", shown && "in", className)} style={{ "--d": `${delay}ms` } as any}>{children}</Tag>;
}

/** Inline style for the i-th item of a list that slides in one after another. */
export const stagger = (i: number, step = 45, max = 12) => ({ "--d": `${Math.min(i, max) * step}ms` } as any);

/** Segmented control whose highlight slides to the selected option. */
export function Segmented({ options, value, onChange, size = "md" }: {
  options: [string, string][]; value: string; onChange: (v: string) => void; size?: "sm" | "md";
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const [pill, setPill] = useState<{ left: number; width: number } | null>(null);
  useLayoutEffect(() => {
    const measure = () => {
      const btn = wrap.current?.querySelector<HTMLElement>(`[data-v="${CSS.escape(value)}"]`);
      if (btn) setPill({ left: btn.offsetLeft, width: btn.offsetWidth });
    };
    measure();
    addEventListener("resize", measure);
    return () => removeEventListener("resize", measure);
  }, [value, options.length]);
  return (
    <div ref={wrap} className={cx("seg flex shrink-0 rounded-lg border border-white/10 bg-white/[0.02] p-0.5", size === "sm" ? "text-xs" : "text-sm")}>
      {pill && <span className="seg-pill" style={{ left: pill.left, width: pill.width }} />}
      {options.map(([k, label]) => (
        <button key={k} type="button" data-v={k} onClick={() => onChange(k)}
          className={cx("rounded-md transition-colors duration-300", size === "sm" ? "px-2 py-1" : "px-3 py-1.5", value === k ? "text-white" : "text-zinc-500 hover:text-zinc-200")}>{label}</button>
      ))}
    </div>
  );
}

/** Underline that slides under the active link of a nav bar. */
export function useSlidingBar(active: string) {
  const ref = useRef<HTMLDivElement>(null);
  const [bar, setBar] = useState<{ left: number; width: number; on: boolean }>({ left: 0, width: 0, on: false });
  useLayoutEffect(() => {
    const el = ref.current?.querySelector<HTMLElement>(`[data-nav="${active}"]`);
    setBar(el ? { left: el.offsetLeft + 8, width: el.offsetWidth - 16, on: true } : (b) => ({ ...b, on: false }));
  }, [active]);
  return { ref, bar: <span className="nav-bar" style={{ left: bar.left, width: bar.width, opacity: bar.on ? 1 : 0 }} /> };
}

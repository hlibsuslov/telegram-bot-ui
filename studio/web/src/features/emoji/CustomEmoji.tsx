// One custom emoji as Telegram would draw it: the pack's picture when the library has a preview,
// otherwise the fallback emoji with a violet dot ("custom emoji here, picture not available").
// Adaptive emoji (needs_repainting) take the text colour, like in Telegram: the picture is a mask.
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { useEmojiMaybe } from "./context";

// In message text Telegram draws a custom emoji taller than the line and centred on it (client code, Nov 2026:
// Desktop 1.1x the line, Android 1.2x, iOS about 1.06x), so two lines of emoji meet or overlap and a 2x2 icon made
// of four emoji reads as one picture. 1.52em on the preview's 1.38 line height overlaps the rows by about 8%, like
// Desktop: enough to cover the smoothed edges when the preview is scaled to fractional pixels (with less, a thin
// line shows between the rows that no client draws). The negative margins keep the line as tall as the text's.
export const TEXT_EMOJI = "tg-text-emoji size-[1.52em] -my-[0.26em] align-middle";
const SIZE_EM = 1.52;

export function CustomEmoji({ id, fallback, className, title }: { id: string; fallback?: string | null; className?: string; title?: string }) {
  const ctx = useEmojiMaybe();
  const entry = ctx?.index.get(id);
  const url = ctx?.src(id) ?? null;
  const fb = (fallback ?? entry?.fallback) || "⭐";
  const slot = ctx?.slotOf.get(id);
  const label = title ?? `Custom emoji ${id}${slot ? ` (${slot})` : ""}; without it users see ${fb}`;
  const box = cn("inline-block size-[1.2em] shrink-0 align-[-0.2em]", className);
  if (!url) {
    return (
      <span className="relative" title={`${label}. No picture in the library: import its pack on the Emoji page.`}>
        {fb}<span className="absolute -top-0.5 -right-1 size-1.5 rounded-full bg-violet-500" aria-hidden />
      </span>
    );
  }
  if (url.endsWith(".webm") || entry?.format === "video") {
    return <video src={url} className={cn(box, "object-contain")} autoPlay loop muted playsInline aria-label={fb} title={label} />;
  }
  if (entry?.adaptive) {
    return (
      <span role="img" aria-label={fb} title={label} className={box}
        style={{ backgroundColor: "currentColor", WebkitMaskImage: `url("${url}")`, maskImage: `url("${url}")`, WebkitMaskSize: "contain", maskSize: "contain", WebkitMaskRepeat: "no-repeat", maskRepeat: "no-repeat", WebkitMaskPosition: "center", maskPosition: "center" }} />
    );
  }
  return <img src={url} alt={fb} title={label} className={cn(box, "object-contain")} draggable={false} />;
}

export interface RunItem { id: string; fallback: string }

// Custom emoji side by side in text, the way a client draws them: edge to edge. The preview is scaled to
// fractional pixels, where two images that only touch let the bubble show through their smoothed edges (a thin
// line) and two that overlap double the alpha of a translucent piece (a dark tick in a progress track). So a run of
// emoji is one canvas at the device's resolution, every tile on whole canvas pixels: exact joins, no gap, no double
// alpha. Video tiles (a video mosaic, an animated icon) play hidden and are drawn into it every frame, all from one
// clock as Telegram starts them together. A run with a missing picture stays separate elements (index.css overlaps
// them a hair).
export function EmojiRun({ items }: { items: RunItem[] }): ReactNode {
  const ctx = useEmojiMaybe();
  const urls = items.map((it) => ctx?.src(it.id) ?? null);
  const entries = items.map((it) => ctx?.index.get(it.id));
  if (items.length < 2 || !urls.every(Boolean)) {
    return <>{items.map((it, i) => <CustomEmoji key={i} id={it.id} fallback={it.fallback} className={TEXT_EMOJI} />)}</>;
  }
  const video = urls.map((u, i) => (u as string).endsWith(".webm") || entries[i]?.format === "video");
  return <EmojiCanvas urls={urls as string[]} video={video} adaptive={entries.map((e) => Boolean(e?.adaptive))}
    label={items.map((it) => it.fallback).join("")} />;
}

type Source = HTMLImageElement | HTMLVideoElement;

const ready = (s: Source) =>
  s instanceof HTMLVideoElement ? s.readyState >= 2 && s.videoWidth > 0 : s.complete && s.naturalWidth > 0;

function EmojiCanvas({ urls, video, adaptive, label }: { urls: string[]; video: boolean[]; adaptive: boolean[]; label: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const images = useRef<Source[]>([]);
  const [loaded, setLoaded] = useState(0);
  const key = urls.join("|") + "#" + video.join(",");
  const moving = video.some(Boolean);

  useEffect(() => {
    const made: Source[] = urls.map((u, i) => {
      if (video[i]) {
        const v = document.createElement("video");
        v.muted = true;
        v.loop = true;
        v.playsInline = true;
        v.preload = "auto";
        v.onloadeddata = () => setLoaded((n) => n + 1);
        v.src = u;
        return v;
      }
      const im = new Image();
      im.onload = () => setLoaded((n) => n + 1);
      im.src = u;
      return im;
    });
    images.current = made;
    return () => {
      for (const s of made) {
        if (s instanceof HTMLVideoElement) { s.pause(); s.removeAttribute("src"); s.load(); }
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  // every video loaded: start them on one clock, so the tiles of a mosaic stay in step
  useEffect(() => {
    const vids = images.current.filter((s): s is HTMLVideoElement => s instanceof HTMLVideoElement);
    if (!vids.length || !vids.every(ready)) return;
    for (const v of vids) { v.currentTime = 0; void v.play().catch(() => undefined); }
  }, [loaded, key]);

  const draw = () => {
    const canvas = ref.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();          // includes any scale of the phone frame
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.round(rect.width * dpr));
    const h = Math.max(1, Math.round(rect.height * dpr));
    if (canvas.width !== w) canvas.width = w;
    if (canvas.height !== h) canvas.height = h;
    const g = canvas.getContext("2d");
    if (!g) return;
    g.clearRect(0, 0, w, h);
    g.imageSmoothingQuality = "high";
    const color = getComputedStyle(canvas).color;
    const n = images.current.length;
    images.current.forEach((im, i) => {
      if (!ready(im)) return;
      const x0 = Math.round((i * w) / n);
      const x1 = Math.round(((i + 1) * w) / n);
      if (!adaptive[i]) {
        g.drawImage(im, x0, 0, x1 - x0, h);
        return;
      }
      const tile = document.createElement("canvas");      // adaptive: the picture's alpha in the text colour
      tile.width = x1 - x0;
      tile.height = h;
      const t = tile.getContext("2d");
      if (!t) return;
      t.drawImage(im, 0, 0, tile.width, tile.height);
      t.globalCompositeOperation = "source-in";
      t.fillStyle = color;
      t.fillRect(0, 0, tile.width, tile.height);
      g.drawImage(tile, x0, 0);
    });
  };

  useLayoutEffect(draw);                                   // every render: a theme change recolours adaptive tiles

  useEffect(() => {                                        // video tiles: redraw every frame while they play
    if (!moving) return;
    let frame = 0;
    const tick = () => { draw(); frame = requestAnimationFrame(tick); };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [moving, key, loaded]);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => draw());
    ro.observe(canvas);
    const mq = window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
    const onZoom = () => draw();
    mq.addEventListener?.("change", onZoom);
    return () => { ro.disconnect(); mq.removeEventListener?.("change", onZoom); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loaded, key]);

  return (
    <canvas ref={ref} role="img" aria-label={label} title={`${urls.length} custom emoji; without them users see ${label}`}
      className="inline-block -my-[0.26em] align-middle" style={{ width: `${SIZE_EM * urls.length}em`, height: `${SIZE_EM}em` }} />
  );
}

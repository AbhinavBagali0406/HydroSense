import React, { useEffect, useRef } from "react";

export default function WaterDropCanvas() {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const isTouch = window.matchMedia("(pointer: coarse)").matches;

    const width = 160;
    const height = 190;
    canvas.width = width;
    canvas.height = height;

    const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
    const handleMove = (e) => {
      if (isTouch) return;
      const rect = canvas.getBoundingClientRect();
      const nx = (e.clientX - (rect.left + rect.width / 2)) / 240;
      const ny = (e.clientY - (rect.top + rect.height / 2)) / 240;
      pointer.tx = Math.max(-1, Math.min(1, nx));
      pointer.ty = Math.max(-1, Math.min(1, ny));
    };

    if (!isTouch) {
      window.addEventListener("mousemove", handleMove, { passive: true });
    }

    // Generate 3D teardrop surface & internal particles
    // Teardrop parametric form: y in [-1, 1], radius(y) = sin(t) * (1 - cos(t)) / 1.3
    const COUNT = 240;
    const particles = Array.from({ length: COUNT }, (_, i) => {
      const u = (i + 0.5) / COUNT;
      const t = Math.acos(1 - 2 * u); // 0 (top tip) to PI (bottom round)
      const phi = Math.PI * (3 - Math.sqrt(5)) * i;
      const shell = 0.72 + Math.random() * 0.28;

      const r = Math.sin(t) * Math.pow(Math.sin(t / 2), 0.7) * 0.95 * shell;
      const x = r * Math.cos(phi);
      const z = r * Math.sin(phi);
      const y = -Math.cos(t) * 1.05;

      return {
        bx: x,
        by: y,
        bz: z,
        phase: Math.random() * Math.PI * 2,
        size: 0.9 + Math.random() * 1.15,
        isHighlight: i % 9 === 0,
      };
    });

    let time = 0;
    let rafId = 0;

    const render = () => {
      ctx.clearRect(0, 0, width, height);

      pointer.x += (pointer.tx - pointer.x) * 0.05;
      pointer.y += (pointer.ty - pointer.y) * 0.05;

      const floatY = prefersReducedMotion ? 0 : Math.sin(time * 0.028) * 5;
      const cx = width / 2 + pointer.x * 5;
      const cy = height / 2 + 4 + floatY + pointer.y * 4;
      const scaleBase = 56;

      // Soft translucent water glow behind the drop
      const glow = ctx.createRadialGradient(cx, cy + 8, 4, cx, cy + 8, 68);
      glow.addColorStop(0, "rgba(91, 200, 214, 0.14)");
      glow.addColorStop(0.65, "rgba(91, 200, 214, 0.04)");
      glow.addColorStop(1, "rgba(3, 11, 22, 0)");
      ctx.fillStyle = glow;
      ctx.beginPath();
      ctx.arc(cx, cy + 8, 68, 0, Math.PI * 2);
      ctx.fill();

      // Gentle internal fluid shimmer (no continuous 360 spinning)
      const projected = particles
        .map((p) => {
          const driftX = prefersReducedMotion ? 0 : Math.sin(time * 0.025 + p.phase) * 0.035;
          const driftY = prefersReducedMotion ? 0 : Math.cos(time * 0.022 + p.phase) * 0.03;
          const px = p.bx + driftX + pointer.x * 0.06;
          const py = p.by + driftY + pointer.y * 0.05;
          const pz = p.bz;

          const perspective = 2.4 / (2.4 - pz * 0.5);
          return {
            sx: cx + px * scaleBase * perspective,
            sy: cy + py * scaleBase * perspective,
            z: pz,
            scale: perspective,
            size: p.size,
            isHighlight: p.isHighlight,
          };
        })
        .sort((a, b) => a.z - b.z);

      for (const pt of projected) {
        const alpha = Math.max(0.18, Math.min(0.88, (pt.z + 1.1) * 0.42));
        ctx.beginPath();
        ctx.arc(pt.sx, pt.sy, pt.size * pt.scale, 0, Math.PI * 2);
        ctx.fillStyle = pt.isHighlight
          ? `rgba(241, 230, 211, ${alpha * 0.85})`
          : `rgba(91, 200, 214, ${alpha})`;
        ctx.fill();
      }

      if (!prefersReducedMotion) {
        time += 1;
        rafId = requestAnimationFrame(render);
      }
    };

    render();

    return () => {
      cancelAnimationFrame(rafId);
      if (!isTouch) window.removeEventListener("mousemove", handleMove);
    };
  }, []);

  return (
    <div className="hero-drop-wrap" aria-hidden="true">
      <canvas ref={canvasRef} className="hero-drop-canvas" />
    </div>
  );
}

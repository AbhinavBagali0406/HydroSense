import React, { useEffect, useRef } from "react";

export default function ParticleField() {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const isTouchDevice = window.matchMedia("(pointer: coarse)").matches;

    let width = (canvas.width = window.innerWidth);
    let height = (canvas.height = window.innerHeight);

    const mouse = { x: width * 0.5, y: height * 0.4, tx: width * 0.5, ty: height * 0.4, active: false };

    const handleResize = () => {
      width = canvas.width = window.innerWidth;
      height = canvas.height = window.innerHeight;
    };

    const handleMouseMove = (e) => {
      if (isTouchDevice) return;
      mouse.tx = e.clientX;
      mouse.ty = e.clientY;
      mouse.active = true;
    };

    const handleMouseLeave = () => {
      mouse.active = false;
    };

    window.addEventListener("resize", handleResize);
    if (!isTouchDevice) {
      window.addEventListener("mousemove", handleMouseMove, { passive: true });
      window.addEventListener("mouseleave", handleMouseLeave);
    }

    const PARTICLE_COUNT = Math.min(950, Math.max(450, Math.floor((width * height) / 1800)));
    const palette = [
      "91, 200, 214", // Water Cyan #5BC8D6
      "185, 176, 159", // Muted Sand #B9B09F
      "232, 220, 200", // Warm Sand #E8DCC8
      "242, 167, 198", // Apple Glow Pink #F2A7C6 (rare)
    ];

    const particles = Array.from({ length: PARTICLE_COUNT }, (_, i) => {
      const r = Math.random();
      const color =
        r < 0.52 ? palette[0] : r < 0.84 ? palette[1] : r < 0.96 ? palette[2] : palette[3];
      return {
        x: Math.random() * width,
        y: Math.random() * height,
        z: 0.25 + Math.random() * 0.95,
        size: 0.7 + Math.random() * 1.7,
        alpha: 0.14 + Math.random() * 0.42,
        phase: (i / PARTICLE_COUNT) * Math.PI * 4 + Math.random() * 2,
        speed: 0.25 + Math.random() * 0.45,
        color,
      };
    });

    let rafId = 0;
    let time = 0;

    const render = () => {
      ctx.clearRect(0, 0, width, height);

      // Smooth cursor interpolation
      mouse.x += (mouse.tx - mouse.x) * 0.06;
      mouse.y += (mouse.ty - mouse.y) * 0.06;

      // Subtle ambient radial light around cursor on desktop
      if (!isTouchDevice && mouse.active) {
        const grad = ctx.createRadialGradient(mouse.x, mouse.y, 0, mouse.x, mouse.y, 260);
        grad.addColorStop(0, "rgba(91, 200, 214, 0.07)");
        grad.addColorStop(0.5, "rgba(242, 167, 198, 0.025)");
        grad.addColorStop(1, "rgba(7, 26, 43, 0)");
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, width, height);
      }

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        if (!prefersReducedMotion) {
          p.x += p.speed * p.z;
          p.y += Math.sin(time * 0.012 + p.phase) * 0.28 * p.z;

          if (p.x > width + 10) p.x = -10;
          if (p.y > height + 10) p.y = -10;
          if (p.y < -10) p.y = height + 10;
        }

        let drawX = p.x;
        let drawY = p.y;

        if (!isTouchDevice && mouse.active && !prefersReducedMotion) {
          const dx = drawX - mouse.x;
          const dy = drawY - mouse.y;
          const dist = Math.sqrt(dx * dx + dy * dy);
          if (dist < 160 && dist > 0.1) {
            const force = ((160 - dist) / 160) * 14 * p.z;
            drawX += (dx / dist) * force;
            drawY += (dy / dist) * force;
          }
        }

        ctx.beginPath();
        ctx.arc(drawX, drawY, p.size * p.z, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${p.color}, ${p.alpha})`;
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
      window.removeEventListener("resize", handleResize);
      if (!isTouchDevice) {
        window.removeEventListener("mousemove", handleMouseMove);
        window.removeEventListener("mouseleave", handleMouseLeave);
      }
    };
  }, []);

  return <canvas ref={canvasRef} className="particle-bg-canvas" aria-hidden="true" />;
}

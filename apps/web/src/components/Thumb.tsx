'use client';

import {useState} from 'react';
import styles from './Thumb.module.css';

interface ThumbProps {
  /** Absolute or root-relative image URL; null when the piece has no thumbnail. */
  src: string | null;
  alt: string;
  width?: number;
  height?: number;
  /** Seeds the placeholder drawing so each piece gets its own. */
  seed: string;
  /** Caption shown under the placeholder drawing. */
  placeholderLabel?: string;
  priority?: boolean;
}

function hash(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

/** A quiet stack of hairlines — "strata" — standing in for a missing photo. */
function Placeholder({seed, label}: {seed: string; label?: string}) {
  const h = hash(seed);
  const layers = 22;
  const phase = (h % 628) / 100;
  const freq = 0.55 + ((h >>> 8) % 50) / 100;
  const base = 46 + ((h >>> 16) % 30);
  const lines = Array.from({length: layers}, (_, i) => {
    const t = i / (layers - 1);
    const width = base + 34 * Math.sin(phase + t * Math.PI * freq * 2) * (0.4 + 0.6 * t);
    return {y: 62 + i * 5, half: Math.max(14, width) / 2};
  });
  return (
    <div className={styles.placeholder}>
      <svg viewBox="0 0 200 200" aria-hidden="true" focusable="false">
        {lines.map((line) => (
          <line
            key={line.y}
            x1={100 - line.half}
            x2={100 + line.half}
            y1={line.y}
            y2={line.y}
            stroke="currentColor"
            strokeWidth="0.6"
            strokeLinecap="round"
          />
        ))}
      </svg>
      {label ? <span className={styles.placeholderLabel}>{label}</span> : null}
    </div>
  );
}

/** Square product image that degrades to a drawn placeholder when the file is missing. */
export function Thumb({src, alt, width, height, seed, placeholderLabel, priority}: ThumbProps) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return <Placeholder seed={seed} label={placeholderLabel} />;
  }

  return (
    <img
      className={styles.image}
      src={src}
      alt={alt}
      width={width}
      height={height}
      loading={priority ? 'eager' : 'lazy'}
      decoding="async"
      onError={() => setFailed(true)}
      // The image may already have failed before hydration attached onError.
      ref={(img) => {
        if (img && img.complete && img.naturalWidth === 0) setFailed(true);
      }}
    />
  );
}

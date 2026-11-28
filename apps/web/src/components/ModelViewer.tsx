'use client';

import dynamic from 'next/dynamic';
import {Component, useState, useSyncExternalStore, type ReactNode} from 'react';
import {useTranslations} from 'next-intl';
import {Thumb} from './Thumb';
import styles from './ModelViewer.module.css';

// three.js and the canvas are only downloaded on the piece page, in the browser.
const ViewerCanvas = dynamic(() => import('./ViewerCanvas'), {ssr: false});

interface ModelViewerProps {
  name: string;
  seed: string;
  modelUrl: string | null;
  thumbnailUrl: string | null;
  thumbnailWidth?: number;
  thumbnailHeight?: number;
  colourHex: string;
  scale: number;
  maxScale: number;
}

let webglSupport: boolean | undefined;

function detectWebgl(): boolean {
  if (webglSupport === undefined) {
    try {
      const canvas = document.createElement('canvas');
      webglSupport = Boolean(canvas.getContext('webgl2') ?? canvas.getContext('webgl'));
    } catch {
      webglSupport = false;
    }
  }
  return webglSupport;
}

const subscribeNoop = () => () => {};

class ViewerBoundary extends Component<{onError: () => void; children: ReactNode}, {failed: boolean}> {
  state = {failed: false};

  static getDerivedStateFromError() {
    return {failed: true};
  }

  componentDidCatch() {
    this.props.onError();
  }

  render() {
    return this.state.failed ? null : this.props.children;
  }
}

/**
 * Shows the thumbnail first, then fades in the interactive model once it has
 * loaded. Stays on the thumbnail (or a drawn placeholder) when there is no
 * model, WebGL is unavailable, or the model fails to load.
 */
export function ModelViewer({
  name,
  seed,
  modelUrl,
  thumbnailUrl,
  thumbnailWidth,
  thumbnailHeight,
  colourHex,
  scale,
  maxScale,
}: ModelViewerProps) {
  const t = useTranslations('Product');
  const webgl = useSyncExternalStore(subscribeNoop, detectWebgl, () => false);
  const [status, setStatus] = useState<'loading' | 'ready' | 'failed'>('loading');

  const interactive = Boolean(modelUrl) && webgl && status !== 'failed';
  const ready = interactive && status === 'ready';

  return (
    <figure className={styles.viewer} data-state={interactive ? status : 'static'}>
      <div className={styles.still} data-hidden={ready || undefined} aria-hidden={ready || undefined}>
        <Thumb
          src={thumbnailUrl}
          alt={t('imageAlt', {name})}
          width={thumbnailWidth}
          height={thumbnailHeight}
          seed={seed}
          placeholderLabel={interactive ? undefined : t('noImage')}
          priority
        />
      </div>

      {interactive && modelUrl ? (
        <ViewerBoundary onError={() => setStatus('failed')}>
          <div className={styles.stage} data-ready={ready || undefined}>
            <ViewerCanvas
              url={modelUrl}
              colourHex={colourHex}
              scale={scale}
              maxScale={maxScale}
              label={`${t('viewerLabel', {name})}. ${t('viewerKeys')}`}
              onReady={() => setStatus('ready')}
            />
          </div>
        </ViewerBoundary>
      ) : null}

      {interactive ? (
        <figcaption className={styles.caption}>
          {ready ? (
            t('viewerHint')
          ) : (
            <span role="status">{t('viewerLoading')}</span>
          )}
        </figcaption>
      ) : null}
    </figure>
  );
}

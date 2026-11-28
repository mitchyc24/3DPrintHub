'use client';

import {Suspense, useEffect, useLayoutEffect, useMemo, useRef, type ComponentRef, type KeyboardEvent} from 'react';
import {Canvas, useThree} from '@react-three/fiber';
import {ContactShadows, Environment, Lightformer, OrbitControls, useGLTF} from '@react-three/drei';
import {Box3, Color, MathUtils, Mesh, Vector3, type Material, type PerspectiveCamera} from 'three';
import styles from './ModelViewer.module.css';

type Controls = ComponentRef<typeof OrbitControls>;

interface ViewerCanvasProps {
  url: string;
  /** `#RRGGBB` the model's material is tinted to. */
  colourHex: string;
  /** Uniform scale of the selected size. */
  scale: number;
  /** Largest scale the piece is offered in; the camera frames this so sizes read as different. */
  maxScale: number;
  label: string;
  onReady: () => void;
}

const VIEW_DIRECTION = new Vector3(0.62, 0.42, 0.78).normalize();

interface ModelProps extends Omit<ViewerCanvasProps, 'label'> {
  controlsRef: React.RefObject<Controls | null>;
}

function Model({url, colourHex, scale, maxScale, onReady, controlsRef}: ModelProps) {
  // Meshopt-compressed GLB; Draco is disabled so no decoder is fetched from a CDN.
  const gltf = useGLTF(url, false, true);
  const getState = useThree((state) => state.get);
  const aspect = useThree((state) => state.size.width / Math.max(1, state.size.height));
  const invalidate = useThree((state) => state.invalidate);
  const framed = useRef(false);

  // Private copy of the scene with its own materials, so tinting never leaks into the GLTF cache.
  const {scene, materials, size} = useMemo(() => {
    const clone = gltf.scene.clone(true);
    const own: Material[] = [];
    clone.traverse((object) => {
      if (object instanceof Mesh) {
        const source = object.material as Material | Material[];
        object.material = Array.isArray(source)
          ? source.map((m) => m.clone())
          : source.clone();
        own.push(...(Array.isArray(object.material) ? object.material : [object.material]));
      }
    });
    const box = new Box3().setFromObject(clone);
    return {scene: clone, materials: own, size: box.getSize(new Vector3())};
  }, [gltf.scene]);

  useEffect(() => () => materials.forEach((material) => material.dispose()), [materials]);

  // Tint to the selected colour.
  useLayoutEffect(() => {
    const colour = new Color(colourHex);
    for (const material of materials) {
      if ('color' in material && material.color instanceof Color) {
        material.color.copy(colour);
      }
    }
    invalidate();
  }, [materials, colourHex, invalidate]);

  // Frame the piece: aim at the middle of the current size, from a distance that fits the largest.
  useLayoutEffect(() => {
    // three.js objects are mutable by design; read the live camera from the store.
    const camera = getState().camera as PerspectiveCamera;
    const controls = controlsRef.current;
    const radius = (size.length() / 2) * maxScale || 0.1;
    const vFov = MathUtils.degToRad(camera.fov);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);
    const distance = (radius / Math.sin(Math.min(vFov, hFov) / 2)) * 1.2;
    const target = new Vector3(0, (size.y * scale) / 2, 0);

    const direction =
      framed.current && controls
        ? camera.position.clone().sub(controls.target).normalize()
        : VIEW_DIRECTION;
    camera.position.copy(target).addScaledVector(direction, distance);
    camera.near = distance / 50;
    camera.far = distance * 50;
    camera.updateProjectionMatrix();
    if (controls) {
      controls.target.copy(target);
      controls.update();
    } else {
      camera.lookAt(target);
    }
    framed.current = true;
    invalidate();
  }, [getState, aspect, size, scale, maxScale, controlsRef, invalidate]);

  useEffect(() => {
    onReady();
    // Only on first mount of a loaded model.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const footprint = Math.max(size.x, size.z, 0.02) * scale;

  return (
    <>
      <primitive object={scene} scale={scale} />
      <ContactShadows
        position={[0, 0, 0]}
        scale={footprint * 4}
        far={Math.max(size.y * scale, 0.02)}
        blur={2.4}
        opacity={0.42}
        resolution={512}
        color="#2a2018"
      />
    </>
  );
}

/** The WebGL stage for one piece: soft studio light, contact shadow, orbit controls. */
export default function ViewerCanvas({url, colourHex, scale, maxScale, label, onReady}: ViewerCanvasProps) {
  const controlsRef = useRef<Controls | null>(null);

  // Keyboard orbit, so the view is not pointer-only.
  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const controls = controlsRef.current;
    if (!controls) return;
    const step = Math.PI / 12;
    switch (event.key) {
      case 'ArrowLeft':
        controls.setAzimuthalAngle(controls.getAzimuthalAngle() - step);
        break;
      case 'ArrowRight':
        controls.setAzimuthalAngle(controls.getAzimuthalAngle() + step);
        break;
      case 'ArrowUp':
        controls.setPolarAngle(controls.getPolarAngle() - step / 2);
        break;
      case 'ArrowDown':
        controls.setPolarAngle(controls.getPolarAngle() + step / 2);
        break;
      default:
        return;
    }
    event.preventDefault();
    controls.update();
  }

  return (
    <div className={styles.canvasWrap} role="group" aria-label={label} tabIndex={0} onKeyDown={onKeyDown}>
      <Canvas
        frameloop="demand"
        dpr={[1, 2]}
        camera={{fov: 28, position: [0.3, 0.25, 0.4], near: 0.005, far: 20}}
        gl={{antialias: true, alpha: true, powerPreference: 'high-performance'}}
      >
        <ambientLight intensity={0.25} />
        <directionalLight position={[2.5, 4, 3]} intensity={1.1} />
        <directionalLight position={[-3, 2, -2]} intensity={0.35} />
        {/* A small softbox studio built from light panels; rendered locally, no HDR download. */}
        <Environment resolution={256} frames={1}>
          <color attach="background" args={['#6f6c68']} />
          <Lightformer form="rect" intensity={3.2} position={[0, 5, 0]} scale={[8, 8, 1]} target={[0, 0, 0]} />
          <Lightformer form="rect" intensity={2.2} position={[-5, 2, 2]} scale={[6, 5, 1]} target={[0, 0, 0]} />
          <Lightformer form="rect" intensity={1.2} position={[5, 1.5, 3]} scale={[5, 4, 1]} target={[0, 0, 0]} />
          <Lightformer form="rect" intensity={0.9} position={[0, 2, -6]} scale={[8, 3, 1]} target={[0, 0, 0]} />
        </Environment>
        <Suspense fallback={null}>
          <Model
            url={url}
            colourHex={colourHex}
            scale={scale}
            maxScale={maxScale}
            onReady={onReady}
            controlsRef={controlsRef}
          />
        </Suspense>
        <OrbitControls
          ref={controlsRef}
          enablePan={false}
          enableZoom={false}
          enableDamping
          dampingFactor={0.08}
          rotateSpeed={0.8}
          minPolarAngle={0.25}
          maxPolarAngle={Math.PI / 2 - 0.04}
        />
      </Canvas>
    </div>
  );
}

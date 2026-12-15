"use client";

import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { CORRIDORS, INDIA_CENTER, type City } from "@/lib/corridors";
import { getGlobeState, globeActions, useGlobe } from "./globe-store";
import { arcCurve, GLOBE_RADIUS, latLngToVec3, nearestAngle, rotationToFace } from "./geometry";

export type GlobeFlow = {
  cityId: string;
  /** 0..1 — drives arc thickness and pulse speed. */
  intensity: number;
  /** out: India → abroad, in: abroad → India, both: two-way. */
  direction: "out" | "in" | "both";
};

type SceneProps = {
  flows: GlobeFlow[];
  dense: boolean;
  reducedMotion: boolean;
  interactive: boolean;
  onCityScreenPosition?: (positions: Record<string, { x: number; y: number; visible: boolean }>) => void;
};

const BLUE = new THREE.Color("#00baf2");

/** Stable 0..1 offset per id, so arcs and markers don't pulse in lockstep (and render purely). */
function phaseOf(id: string) {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return (h % 1000) / 1000;
}
const BLUE_SOFT = new THREE.Color("#5fd3ff");
const DOT = new THREE.Color("#9fb3e6");

export function GlobeScene({ flows, dense, reducedMotion, interactive, onCityScreenPosition }: SceneProps) {
  const { group, initial } = useRotationRig(interactive, reducedMotion);
  const { camera, size } = useThree();
  const projected = useRef(new THREE.Vector3());
  const lastEmit = useRef(0);

  // Project city hubs to screen space so the DOM layer can place labels and panels.
  useFrame((state) => {
    if (!onCityScreenPosition || !group.current) return;
    if (state.clock.elapsedTime - lastEmit.current < 1 / 30) return;
    lastEmit.current = state.clock.elapsedTime;
    const out: Record<string, { x: number; y: number; visible: boolean }> = {};
    const camDir = camera.position.clone().normalize();
    for (const c of CORRIDORS) {
      const world = latLngToVec3(c.hub.lat, c.hub.lng, GLOBE_RADIUS * 1.02).applyMatrix4(group.current.matrixWorld);
      const facing = world.clone().normalize().dot(camDir);
      projected.current.copy(world).project(camera);
      out[c.hub.id] = {
        x: (projected.current.x * 0.5 + 0.5) * size.width,
        y: (-projected.current.y * 0.5 + 0.5) * size.height,
        visible: facing > 0.18,
      };
    }
    onCityScreenPosition(out);
  });

  return (
    <>
      <ambientLight intensity={0.4} />
      <group ref={group} rotation={[initial.x, initial.y, 0, "XYZ"]}>
        <GlobeBody />
        <LandDots dense={dense} />
        <IndiaGlow />
        {flows.map((flow) => {
          const corridor = CORRIDORS.find((c) => c.hub.id === flow.cityId);
          if (!corridor) return null;
          return (
            <Arc
              key={flow.cityId}
              cityId={flow.cityId}
              from={corridor.origin}
              to={corridor.hub}
              flow={flow}
              reducedMotion={reducedMotion}
            />
          );
        })}
        {CORRIDORS.map((c) => (
          <CityMarker key={c.hub.id} city={c.hub} reducedMotion={reducedMotion} />
        ))}
      </group>
      <Atmosphere />
    </>
  );
}

/* ------------------------------------------------------------------ rotation */

function useRotationRig(interactive: boolean, reducedMotion: boolean) {
  const group = useRef<THREE.Group>(null);
  const initial = useMemo(() => rotationToFace(INDIA_CENTER.lat - 6, INDIA_CENTER.lng - 18), []);
  const target = useRef({ ...initial });
  const velocity = useRef({ x: 0, y: 0 });
  const dragging = useRef(false);
  const last = useRef({ x: 0, y: 0 });
  const { gl } = useThree();
  const focus = useGlobe((s) => s.focus);

  // Focus changes (story chapters, city clicks) set a new rotation target.
  useEffect(() => {
    if (!group.current) return;
    const current = group.current.rotation;
    if (focus.kind === "india") {
      const r = rotationToFace(INDIA_CENTER.lat - 6, INDIA_CENTER.lng - 18);
      target.current = { x: r.x, y: nearestAngle(current.y, r.y) };
    } else if (focus.kind === "city") {
      const c = CORRIDORS.find((k) => k.hub.id === focus.cityId);
      if (!c) return;
      // Frame the corridor: aim between the hub and its Indian origin, biased to the hub.
      const midLat = c.hub.lat * 0.7 + c.origin.lat * 0.3;
      const midLng = lerpLng(c.origin.lng, c.hub.lng, 0.7);
      const r = rotationToFace(midLat, midLng);
      target.current = { x: THREE.MathUtils.clamp(r.x, -0.9, 0.9), y: nearestAngle(current.y, r.y) };
    }
  }, [focus]);

  useEffect(() => {
    if (!interactive) return;
    const el = gl.domElement;
    const down = (e: PointerEvent) => {
      dragging.current = true;
      last.current = { x: e.clientX, y: e.clientY };
      el.setPointerCapture(e.pointerId);
    };
    const move = (e: PointerEvent) => {
      if (!dragging.current) return;
      const dx = e.clientX - last.current.x;
      const dy = e.clientY - last.current.y;
      last.current = { x: e.clientX, y: e.clientY };
      const k = 0.005;
      target.current.y += dx * k;
      target.current.x = THREE.MathUtils.clamp(target.current.x + dy * k, -1.0, 1.0);
      velocity.current = { x: dy * k, y: dx * k };
      if (getGlobeState().focus.kind !== "free") globeActions.release();
    };
    const up = (e: PointerEvent) => {
      dragging.current = false;
      if (el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
    };
    el.addEventListener("pointerdown", down);
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerup", up);
    el.addEventListener("pointercancel", up);
    return () => {
      el.removeEventListener("pointerdown", down);
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerup", up);
      el.removeEventListener("pointercancel", up);
    };
  }, [gl, interactive]);

  useFrame((_, delta) => {
    const g = group.current;
    if (!g) return;
    const dt = Math.min(delta, 1 / 20);
    const free = getGlobeState().focus.kind === "free";
    if (free && !dragging.current) {
      // Inertia, then a slow drift so the globe always feels alive.
      velocity.current.y *= 0.94;
      velocity.current.x *= 0.9;
      target.current.y += velocity.current.y + (reducedMotion ? 0 : dt * 0.045);
      target.current.x = THREE.MathUtils.clamp(target.current.x + velocity.current.x, -1, 1);
    }
    const damp = reducedMotion ? 1 : 1 - Math.exp(-dt * (dragging.current ? 14 : 2.6));
    g.rotation.x += (target.current.x - g.rotation.x) * damp;
    g.rotation.y += (target.current.y - g.rotation.y) * damp;
  });

  return { group, initial };
}

function lerpLng(a: number, b: number, t: number) {
  let d = b - a;
  if (d > 180) d -= 360;
  if (d < -180) d += 360;
  return a + d * t;
}

/* ------------------------------------------------------------------ globe */

function GlobeBody() {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: { uRim: { value: BLUE.clone().multiplyScalar(0.28) } },
        vertexShader: /* glsl */ `
          varying vec3 vNormal;
          varying vec3 vView;
          void main() {
            vec4 mv = modelViewMatrix * vec4(position, 1.0);
            vNormal = normalize(normalMatrix * normal);
            vView = normalize(-mv.xyz);
            gl_Position = projectionMatrix * mv;
          }`,
        fragmentShader: /* glsl */ `
          uniform vec3 uRim;
          varying vec3 vNormal;
          varying vec3 vView;
          void main() {
            float facing = clamp(dot(vNormal, vView), 0.0, 1.0);
            // Key light from upper-left gives the sphere volume without a texture.
            float key = clamp(dot(vNormal, normalize(vec3(-0.55, 0.6, 0.6))), 0.0, 1.0);
            vec3 base = mix(vec3(0.012, 0.02, 0.045), vec3(0.03, 0.06, 0.13), key * 0.9);
            float rim = pow(1.0 - facing, 3.2);
            gl_FragColor = vec4(base + uRim * rim, 1.0);
          }`,
      }),
    [],
  );
  return (
    <mesh material={material}>
      <sphereGeometry args={[GLOBE_RADIUS * 0.995, 96, 96]} />
    </mesh>
  );
}

function LandDots({ dense }: { dense: boolean }) {
  const [geometry, setGeometry] = useState<THREE.BufferGeometry | null>(null);
  const { gl } = useThree();

  useEffect(() => {
    let cancelled = false;
    fetch("/globe/land-dots.json")
      .then((r) => r.json() as Promise<number[]>)
      .then((flat) => {
        if (cancelled) return;
        const india = latLngToVec3(INDIA_CENTER.lat, INDIA_CENTER.lng).normalize();
        const step = dense ? 1 : 2;
        const positions: number[] = [];
        const heat: number[] = [];
        for (let i = 0; i < flat.length; i += 2 * step) {
          const v = latLngToVec3(flat[i], flat[i + 1], GLOBE_RADIUS * 1.002);
          positions.push(v.x, v.y, v.z);
          // Warm the subcontinent so India reads as the origin of every route.
          heat.push(Math.max(0, 1 - v.clone().normalize().angleTo(india) / 0.42));
        }
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
        g.setAttribute("aHeat", new THREE.Float32BufferAttribute(heat, 1));
        setGeometry(g);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [dense]);

  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        uniforms: {
          uSize: { value: (dense ? 10.5 : 12) * Math.min(gl.getPixelRatio(), 2) },
          uColor: { value: DOT },
          uHot: { value: BLUE_SOFT },
        },
        vertexShader: /* glsl */ `
          uniform float uSize;
          attribute float aHeat;
          varying float vFacing;
          varying float vHeat;
          void main() {
            vec4 mv = modelViewMatrix * vec4(position, 1.0);
            vec3 n = normalize(normalMatrix * normalize(position));
            vFacing = dot(n, normalize(-mv.xyz));
            vHeat = aHeat;
            gl_PointSize = uSize * (1.0 / -mv.z) * (0.7 + 0.3 * vFacing);
            gl_Position = projectionMatrix * mv;
          }`,
        fragmentShader: /* glsl */ `
          uniform vec3 uColor;
          uniform vec3 uHot;
          varying float vFacing;
          varying float vHeat;
          void main() {
            if (vFacing < 0.0) discard;
            vec2 c = gl_PointCoord - 0.5;
            float d = length(c);
            if (d > 0.5) discard;
            float alpha = smoothstep(0.5, 0.25, d) * (0.22 + 0.78 * pow(vFacing, 1.2));
            vec3 col = mix(uColor, uHot, vHeat);
            gl_FragColor = vec4(col, alpha * (1.0 + vHeat * 0.6));
          }`,
      }),
    [dense, gl],
  );

  if (!geometry) return null;
  return <points geometry={geometry} material={material} />;
}

function IndiaGlow() {
  const pos = useMemo(() => latLngToVec3(INDIA_CENTER.lat, INDIA_CENTER.lng, GLOBE_RADIUS * 1.003), []);
  const quaternion = useMemo(
    () => new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), pos.clone().normalize()),
    [pos],
  );
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        uniforms: { uColor: { value: BLUE } },
        vertexShader: /* glsl */ `
          varying vec2 vUv;
          void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
        fragmentShader: /* glsl */ `
          uniform vec3 uColor;
          varying vec2 vUv;
          void main() {
            float d = length(vUv - 0.5) * 2.0;
            gl_FragColor = vec4(uColor, pow(max(0.0, 1.0 - d), 2.4) * 0.35);
          }`,
      }),
    [],
  );
  return (
    <mesh position={pos} quaternion={quaternion} material={material}>
      <planeGeometry args={[0.7, 0.7]} />
    </mesh>
  );
}

function Atmosphere() {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        side: THREE.BackSide,
        blending: THREE.AdditiveBlending,
        uniforms: { uColor: { value: BLUE } },
        vertexShader: /* glsl */ `
          varying vec3 vNormal;
          varying vec3 vView;
          void main() {
            vec4 mv = modelViewMatrix * vec4(position, 1.0);
            vNormal = normalize(normalMatrix * normal);
            vView = normalize(-mv.xyz);
            gl_Position = projectionMatrix * mv;
          }`,
        fragmentShader: /* glsl */ `
          uniform vec3 uColor;
          varying vec3 vNormal;
          varying vec3 vView;
          void main() {
            // Halo strongest at the globe's limb, fading to nothing at the outer edge.
            float limb = clamp(-dot(vNormal, vView) / 0.45, 0.0, 1.0);
            gl_FragColor = vec4(uColor, pow(limb, 2.4) * 0.5);
          }`,
      }),
    [],
  );
  return (
    <mesh material={material} scale={1.12}>
      <sphereGeometry args={[GLOBE_RADIUS, 64, 64]} />
    </mesh>
  );
}

/* ------------------------------------------------------------------ arcs */

function Arc({
  cityId,
  from,
  to,
  flow,
  reducedMotion,
}: {
  cityId: string;
  from: City;
  to: City;
  flow: GlobeFlow;
  reducedMotion: boolean;
}) {
  const selected = useGlobe((s) => s.selectedCity);
  const hovered = useGlobe((s) => s.hoveredCity);
  const geometry = useMemo(() => {
    const curve = arcCurve(from, to);
    return new THREE.TubeGeometry(curve, 96, 0.0032 + flow.intensity * 0.0042, 8, false);
  }, [from, to, flow.intensity]);

  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        uniforms: {
          uTime: { value: phaseOf(cityId) * 10 },
          uSpeed: { value: 0.16 + flow.intensity * 0.22 },
          uDir: { value: flow.direction === "in" ? -1 : 1 },
          uBoth: { value: flow.direction === "both" ? 1 : 0 },
          uEmphasis: { value: 0.6 },
          uColor: { value: BLUE },
          uHot: { value: new THREE.Color("#d8f6ff") },
        },
        vertexShader: /* glsl */ `
          varying vec2 vUv;
          void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
        fragmentShader: /* glsl */ `
          uniform float uTime;
          uniform float uSpeed;
          uniform float uDir;
          uniform float uBoth;
          uniform float uEmphasis;
          uniform vec3 uColor;
          uniform vec3 uHot;
          varying vec2 vUv;
          float pulse(float x, float p) {
            float d = x - p;
            // Head is sharp, tail fades back along the route.
            return d > 0.0 ? exp(-d * d * 4000.0) : exp(d * 22.0) * 0.85;
          }
          void main() {
            float x = uDir > 0.0 ? vUv.x : 1.0 - vUv.x;
            float p = fract(uTime * uSpeed);
            float glow = pulse(x, p);
            if (uBoth > 0.5) glow = max(glow, pulse(1.0 - x, fract(uTime * uSpeed + 0.5)));
            float ends = smoothstep(0.0, 0.06, vUv.x) * smoothstep(1.0, 0.94, vUv.x);
            float base = 0.22 * uEmphasis;
            vec3 col = mix(uColor, uHot, glow * 0.8);
            gl_FragColor = vec4(col, (base + glow * uEmphasis) * ends);
          }`,
      }),
    [flow.intensity, flow.direction, cityId],
  );
  const mesh = useRef<THREE.Mesh>(null);

  useFrame((_, delta) => {
    const uniforms = (mesh.current?.material as THREE.ShaderMaterial | undefined)?.uniforms;
    if (!uniforms) return;
    if (!reducedMotion) uniforms.uTime.value += delta;
    const active = selected ?? hovered;
    const target = !active ? 0.75 : active === cityId ? 1.25 : 0.22;
    uniforms.uEmphasis.value += (target - uniforms.uEmphasis.value) * Math.min(1, delta * 6);
  });

  return <mesh ref={mesh} geometry={geometry} material={material} />;
}

/* ------------------------------------------------------------------ markers */

function CityMarker({ city, reducedMotion }: { city: City; reducedMotion: boolean }) {
  const ring = useRef<THREE.Mesh>(null);
  const selected = useGlobe((s) => s.selectedCity === city.id);
  const pos = useMemo(() => latLngToVec3(city.lat, city.lng, GLOBE_RADIUS * 1.004), [city]);
  const quaternion = useMemo(
    () => new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), pos.clone().normalize()),
    [pos],
  );
  const phase = useRef(phaseOf(city.id));

  useFrame((_, delta) => {
    if (!ring.current) return;
    if (!reducedMotion) phase.current = (phase.current + delta * 0.45) % 1;
    const s = 1 + phase.current * (selected ? 3.2 : 2.2);
    ring.current.scale.setScalar(s);
    (ring.current.material as THREE.MeshBasicMaterial).opacity = (1 - phase.current) * (selected ? 0.9 : 0.55);
  });

  return (
    <group position={pos} quaternion={quaternion}>
      <mesh
        onClick={(e) => {
          e.stopPropagation();
          globeActions.select(city.id);
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          globeActions.hover(city.id);
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          globeActions.hover(null);
          document.body.style.cursor = "";
        }}
      >
        <circleGeometry args={[0.045, 24]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>
      <mesh>
        <circleGeometry args={[selected ? 0.014 : 0.011, 24]} />
        <meshBasicMaterial color={selected ? "#ffffff" : "#c9f1ff"} />
      </mesh>
      <mesh ref={ring}>
        <ringGeometry args={[0.014, 0.017, 40]} />
        <meshBasicMaterial color="#00baf2" transparent depthWrite={false} />
      </mesh>
    </group>
  );
}

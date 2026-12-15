import * as THREE from "three";

export const GLOBE_RADIUS = 1;

/** lat/lng (degrees) → point on a sphere. lng 0 faces +x, lng -90 faces the camera (+z). */
export function latLngToVec3(lat: number, lng: number, radius = GLOBE_RADIUS): THREE.Vector3 {
  const phi = THREE.MathUtils.degToRad(90 - lat);
  const theta = THREE.MathUtils.degToRad(lng + 180);
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta),
  );
}

/**
 * Euler angles (order XYZ → applied as Y then X) that bring a lat/lng to face the camera
 * with north kept up.
 */
export function rotationToFace(lat: number, lng: number): { x: number; y: number } {
  const v = latLngToVec3(lat, lng);
  return { y: -Math.atan2(v.x, v.z), x: THREE.MathUtils.degToRad(lat) };
}

/** Shortest-path equivalent of `target` relative to `current` (radians). */
export function nearestAngle(current: number, target: number): number {
  const twoPi = Math.PI * 2;
  let delta = (target - current) % twoPi;
  if (delta > Math.PI) delta -= twoPi;
  if (delta < -Math.PI) delta += twoPi;
  return current + delta;
}

/** Great-circle arc lifted off the surface; altitude scales with distance. */
export function arcCurve(
  from: { lat: number; lng: number },
  to: { lat: number; lng: number },
): THREE.CatmullRomCurve3 {
  const a = latLngToVec3(from.lat, from.lng).normalize();
  const b = latLngToVec3(to.lat, to.lng).normalize();
  const angle = a.angleTo(b);
  const lift = 0.05 + angle * 0.13;
  const points: THREE.Vector3[] = [];
  const steps = 64;
  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    const p = slerp(a, b, angle, t);
    const altitude = 1 + Math.sin(Math.PI * t) * lift;
    points.push(p.multiplyScalar(GLOBE_RADIUS * altitude));
  }
  return new THREE.CatmullRomCurve3(points);
}

function slerp(a: THREE.Vector3, b: THREE.Vector3, angle: number, t: number): THREE.Vector3 {
  if (angle < 1e-6) return a.clone();
  const s = Math.sin(angle);
  return a
    .clone()
    .multiplyScalar(Math.sin((1 - t) * angle) / s)
    .add(b.clone().multiplyScalar(Math.sin(t * angle) / s));
}

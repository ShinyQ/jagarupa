import { type ReactNode, useId } from "react";

/*
  Flat illustrated backdrops for the Studio style preview (017 B4), one per
  style preset id in services/api/config/brand/style_presets.yaml, plus a
  generic fallback. Flat shapes only (no gradients or blur). Drawn on a 4:5
  canvas (100 x 125) and sliced to fill any frame ratio; the surface the
  product stands on sits near y = 92 so ./preset-scene.tsx can place the
  product at the same height in every frame. Colors are illustration paint,
  identical in both themes (like a photo).
*/

type BackdropProps = { className?: string };

function Canvas({ className, children }: BackdropProps & { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 100 125"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden
      focusable="false"
      className={className}
    >
      {children}
    </svg>
  );
}

/** Honest morning warung: wooden table, banana leaf, enamel plate, side window light. */
function PagiDiWarung({ className }: BackdropProps) {
  return (
    <Canvas className={className}>
      <rect width="100" height="125" fill="#E9D9BF" />
      <polygon points="31,9 31,54 64,71 100,71 100,38" fill="#F2E4C9" />
      <rect x="-2" y="8" width="33" height="46" fill="#F7EDDA" stroke="#A88A62" strokeWidth="2.2" />
      <line x1="14.5" y1="8" x2="14.5" y2="54" stroke="#A88A62" strokeWidth="1.4" />
      <line x1="-2" y1="31" x2="31" y2="31" stroke="#A88A62" strokeWidth="1.4" />
      <rect y="70" width="100" height="55" fill="#9A6A43" />
      <polygon points="38,70 100,70 100,104 72,104" fill="#A7774E" />
      <rect y="70" width="100" height="1.6" fill="#B58459" />
      <line x1="0" y1="83" x2="100" y2="83" stroke="#865A37" strokeWidth="0.7" />
      <line x1="0" y1="99" x2="100" y2="99" stroke="#865A37" strokeWidth="0.7" />
      <line x1="0" y1="115" x2="100" y2="115" stroke="#865A37" strokeWidth="0.7" />
      <ellipse cx="50" cy="91" rx="44" ry="11" fill="#4E7D39" transform="rotate(-5 50 91)" />
      <line x1="8" y1="95" x2="92" y2="87" stroke="#6F9C50" strokeWidth="0.9" />
      <line x1="25" y1="93.5" x2="20" y2="85" stroke="#6F9C50" strokeWidth="0.5" />
      <line x1="75" y1="88.5" x2="82" y2="96" stroke="#6F9C50" strokeWidth="0.5" />
      <ellipse cx="50" cy="91" rx="28" ry="7" fill="#F3EFE6" />
      <ellipse cx="50" cy="91" rx="28" ry="7" fill="none" stroke="#2F5A8C" strokeWidth="1.3" />
      <ellipse cx="50" cy="91.4" rx="21" ry="4.8" fill="#E8E2D5" />
    </Canvas>
  );
}

/** Market flat lay seen from the top: woven mat, bamboo tray, a corner of newspaper. */
function FlatlayPasar({ className }: BackdropProps) {
  const id = useId();
  return (
    <Canvas className={className}>
      <defs>
        <pattern id={`${id}-weave`} width="6" height="6" patternUnits="userSpaceOnUse">
          <rect width="6" height="6" fill="#D6B783" />
          <rect width="3" height="3" fill="#C9A66C" />
          <rect x="3" y="3" width="3" height="3" fill="#C9A66C" />
        </pattern>
      </defs>
      <rect width="100" height="125" fill={`url(#${id}-weave)`} />
      <g transform="rotate(14 82 20)">
        <rect x="58" y="2" width="50" height="36" fill="#ECE7DB" />
        <rect x="62" y="7" width="20" height="3" fill="#8F8878" />
        <line x1="62" y1="15" x2="104" y2="15" stroke="#B9B2A3" strokeWidth="1" />
        <line x1="62" y1="20" x2="104" y2="20" stroke="#B9B2A3" strokeWidth="1" />
        <line x1="62" y1="25" x2="104" y2="25" stroke="#B9B2A3" strokeWidth="1" />
        <line x1="62" y1="30" x2="90" y2="30" stroke="#B9B2A3" strokeWidth="1" />
      </g>
      <circle cx="50" cy="68" r="42" fill="#C8975A" />
      <circle cx="50" cy="68" r="42" fill="none" stroke="#A87743" strokeWidth="3" />
      <circle cx="50" cy="68" r="35" fill="none" stroke="#B4824A" strokeWidth="0.7" />
      <circle cx="50" cy="68" r="28" fill="none" stroke="#B4824A" strokeWidth="0.7" />
      <circle cx="50" cy="68" r="20" fill="none" stroke="#B4824A" strokeWidth="0.7" />
      <circle cx="14" cy="112" r="5" fill="#B3261E" />
      <circle cx="22" cy="117" r="4" fill="#3C7A3B" />
    </Canvas>
  );
}

/** Terrace at golden hour: low sun behind, terrace wall, potted plants, clay tiles. */
function TerasGoldenHour({ className }: BackdropProps) {
  return (
    <Canvas className={className}>
      <rect width="100" height="125" fill="#F0BE84" />
      <circle cx="50" cy="40" r="24" fill="#F6D29D" />
      <circle cx="50" cy="40" r="14" fill="#FBE6BE" />
      <rect y="55" width="100" height="17" fill="#E2A26C" />
      <rect y="55" width="100" height="2" fill="#D18F5A" />
      {[6, 18, 30, 66, 78, 90].map((x) => (
        <rect key={x} x={x} y="58" width="4" height="14" fill="#D18F5A" />
      ))}
      <ellipse cx="10" cy="44" rx="9" ry="13" fill="#5C7C45" />
      <ellipse cx="4" cy="50" rx="6" ry="9" fill="#4A6838" />
      <polygon points="1,72 19,72 17,56 3,56" fill="#B65E3A" />
      <ellipse cx="91" cy="46" rx="8" ry="11" fill="#5C7C45" />
      <polygon points="83,72 99,72 97,58 85,58" fill="#B65E3A" />
      <rect y="72" width="100" height="53" fill="#C9785A" />
      <line x1="0" y1="82" x2="100" y2="82" stroke="#B3664A" strokeWidth="0.8" />
      <line x1="0" y1="96" x2="100" y2="96" stroke="#B3664A" strokeWidth="0.8" />
      <line x1="0" y1="114" x2="100" y2="114" stroke="#B3664A" strokeWidth="0.8" />
      <line x1="20" y1="72" x2="-12" y2="125" stroke="#B3664A" strokeWidth="0.8" />
      <line x1="38" y1="72" x2="26" y2="125" stroke="#B3664A" strokeWidth="0.8" />
      <line x1="62" y1="72" x2="74" y2="125" stroke="#B3664A" strokeWidth="0.8" />
      <line x1="80" y1="72" x2="112" y2="125" stroke="#B3664A" strokeWidth="0.8" />
      <polygon points="40,72 60,72 68,125 32,125" fill="#D48A6A" />
    </Canvas>
  );
}

/** Honest phone shot: an everyday kitchen counter, tiled wall, a glass of water. */
function HpJujur({ className }: BackdropProps) {
  return (
    <Canvas className={className}>
      <rect width="100" height="125" fill="#E4E0D8" />
      <rect y="28" width="100" height="42" fill="#DAD5CB" />
      {[10, 20, 30, 40, 50, 60, 70, 80, 90].map((x) => (
        <line key={`v${x}`} x1={x} y1="28" x2={x} y2="70" stroke="#C9C3B7" strokeWidth="0.5" />
      ))}
      {[38, 48, 58].map((y) => (
        <line key={`h${y}`} x1="0" y1={y} x2="100" y2={y} stroke="#C9C3B7" strokeWidth="0.5" />
      ))}
      <rect x="78" y="40" width="11" height="11" rx="1" fill="#F2F0EB" stroke="#BDB7AB" strokeWidth="0.6" />
      <circle cx="81.5" cy="45.5" r="0.9" fill="#8F897E" />
      <circle cx="85.5" cy="45.5" r="0.9" fill="#8F897E" />
      <rect y="70" width="100" height="55" fill="#B9AE9F" />
      <rect y="70" width="100" height="2" fill="#CFC6B9" />
      <rect x="6" y="51" width="10" height="21" fill="#D9E4E6" stroke="#A9BABF" strokeWidth="0.6" />
      <rect x="6.3" y="60" width="9.4" height="11.7" fill="#C3D6DB" />
      <rect x="72" y="78" width="30" height="14" fill="#C9583F" transform="rotate(-8 87 85)" />
    </Canvas>
  );
}

/** Clean catalog on seamless paper in a warm brand tone. */
function KertasPolos({ className }: BackdropProps) {
  return (
    <Canvas className={className}>
      <rect width="100" height="125" fill="#E6B39C" />
      <rect y="66" width="100" height="8" fill="#E9BBA6" />
      <rect y="74" width="100" height="51" fill="#EDC4B1" />
    </Canvas>
  );
}

/** Product on folded batik cloth (kawung motif) in soft daylight. */
function KainBatikAlas({ className }: BackdropProps) {
  const id = useId();
  const cloth = "M0 62 C 20 55, 40 65, 60 58 S 90 61, 100 55 V 125 H 0 Z";
  return (
    <Canvas className={className}>
      <defs>
        <pattern id={`${id}-kawung`} width="10" height="10" patternUnits="userSpaceOnUse">
          <rect width="10" height="10" fill="#6E3A20" />
          <ellipse cx="5" cy="2.6" rx="1.5" ry="2.3" fill="#E3CB9A" />
          <ellipse cx="5" cy="7.4" rx="1.5" ry="2.3" fill="#E3CB9A" />
          <ellipse cx="2.6" cy="5" rx="2.3" ry="1.5" fill="#E3CB9A" />
          <ellipse cx="7.4" cy="5" rx="2.3" ry="1.5" fill="#E3CB9A" />
          <circle cx="5" cy="5" r="0.7" fill="#6E3A20" />
        </pattern>
      </defs>
      <rect width="100" height="125" fill="#EEE4D4" />
      <path d={cloth} fill={`url(#${id}-kawung)`} />
      <path d="M8 66 C 30 88, 18 106, 36 125" fill="none" stroke="#4E2814" strokeWidth="1.4" />
      <path d="M78 60 C 70 86, 92 102, 84 125" fill="none" stroke="#4E2814" strokeWidth="1.4" />
      <path d={cloth} fill="none" stroke="#4E2814" strokeWidth="1" />
    </Canvas>
  );
}

/** Shop display case: wooden rack, glass shelf with stock, product on the front shelf. */
function EtalaseToko({ className }: BackdropProps) {
  return (
    <Canvas className={className}>
      <rect width="100" height="125" fill="#DDD7CC" />
      <polygon points="58,38 68,38 48,88 38,88" fill="#E6E1D8" />
      <rect x="13" y="20" width="8" height="14" fill="#C9573A" />
      <rect x="25" y="24" width="10" height="10" fill="#E2B34A" />
      <rect x="62" y="19" width="7" height="15" fill="#5C8A6B" />
      <rect x="73" y="23" width="10" height="11" fill="#D8CDB8" stroke="#A89A80" strokeWidth="0.5" />
      <rect x="9" y="34" width="82" height="2.2" fill="#B9CFD4" />
      <rect x="9" y="36.2" width="82" height="0.8" fill="#9CB6BC" />
      <rect y="0" width="9" height="125" fill="#8A6038" />
      <rect x="91" y="0" width="9" height="125" fill="#8A6038" />
      <rect x="9" y="88" width="82" height="5" fill="#A2724A" />
      <rect x="9" y="93" width="82" height="32" fill="#CFC6B8" />
      <line x1="50" y1="93" x2="50" y2="125" stroke="#B7AD9C" strokeWidth="0.7" />
    </Canvas>
  );
}

/** Any other preset: a plain wall and table. */
function GenericBackdrop({ className }: BackdropProps) {
  return (
    <Canvas className={className}>
      <rect width="100" height="125" fill="#E5DFD6" />
      <rect y="72" width="100" height="53" fill="#D2C9BC" />
      <rect y="72" width="100" height="1.5" fill="#DDD5C9" />
    </Canvas>
  );
}

/** Plain white sweep for channels that require the product on white (Shopee main photo). */
export function WhiteBackdrop({ className }: BackdropProps) {
  return (
    <Canvas className={className}>
      <rect width="100" height="125" fill="#FFFFFF" />
    </Canvas>
  );
}

export function PresetBackdrop({
  presetId,
  className,
}: {
  presetId: string;
  className?: string;
}) {
  switch (presetId) {
    case "pagi_di_warung":
      return <PagiDiWarung className={className} />;
    case "flatlay_pasar":
      return <FlatlayPasar className={className} />;
    case "teras_golden_hour":
      return <TerasGoldenHour className={className} />;
    case "hp_jujur":
      return <HpJujur className={className} />;
    case "kertas_polos":
      return <KertasPolos className={className} />;
    case "kain_batik_alas":
      return <KainBatikAlas className={className} />;
    case "etalase_toko":
      return <EtalaseToko className={className} />;
    default:
      return <GenericBackdrop className={className} />;
  }
}

import { dishKind } from "../lib/dishKind.js";

const C = {
  cream: "#F6EFE6",
  plate: "#EDE6DC",
  plateEdge: "#D9D0C4",
  bowl: "#2B2540",
  bowlRim: "#4A4166",
  steel: "#C9CED8",
  steelDark: "#9AA1B0",
  gold: "#E9B863",
  goldDeep: "#C98F3A",
  amber: "#E59B2E",
  brown: "#6B3A2A",
  brownDeep: "#4B2517",
  green: "#4CAF50",
  greenDeep: "#2F8F46",
  red: "#D6342C",
  chilli: "#C7281F",
  white: "#FBF6EC",
  yellow: "#F4D35E",
};

const SAUCE = {
  dal: ["#5A2B1B", "#7A3C26"],
  butter: ["#E9742B", "#F59A4A"],
  kadai: ["#C93A22", "#E2603A"],
  rogan: ["#9B1F1A", "#C03A2B"],
  coastal: ["#D2552A", "#EC7A44"],
  chettinad: ["#7A3A18", "#A5532A"],
};

const RICE = {
  lemon: ["#F2DE4A", "#FAEE86"],
  cream: ["#F6EFD2", "#FFFAE6"],
  schezwan: ["#B2502D", "#CC6A44"],
  fried: ["#D9B25A", "#EBCB82"],
  khichdi: ["#C9B66A", "#DCCB86"],
  upma: ["#F0DDA0", "#F9EBB8"],
};

const DRY = {
  dark: ["#3B1E14", "#5B3020"],
  red: ["#C7281F", "#E04535"],
  brown: ["#7A3A18", "#A5532A"],
};

function Shadow({ rx = 44, cy = 104 }) {
  return <ellipse cx="60" cy={cy} rx={rx} ry="7" fill="#000" opacity=".24" />;
}

function Plate({ cy = 92, rx = 52 }) {
  return (
    <>
      <ellipse cx="60" cy={cy + 3} rx={rx} ry="10" fill={C.plateEdge} />
      <ellipse cx="60" cy={cy} rx={rx} ry="10" fill={C.plate} />
    </>
  );
}

function Bowl({ rim = C.bowlRim, body = C.bowl, top = 62 }) {
  return (
    <>
      <path d={`M12 ${top}h96c0 28-20 42-48 42S12 ${top + 28} 12 ${top}z`} fill={body} />
      <path d={`M12 ${top}h96`} stroke={rim} strokeWidth="3" />
    </>
  );
}

function Sprinkles({ points, fill = C.green, r = 2.4 }) {
  return points.map(([x, y], i) => <circle key={i} cx={x} cy={y} r={r} fill={fill} />);
}

const ART = {
  dosa: () => (
    <>
      <Shadow rx={48} />
      <Plate />
      <path d="M8 88C22 42 70 22 110 46 92 78 50 96 8 88z" fill={C.gold} />
      <path d="M26 82C40 58 66 46 96 50" fill="none" stroke={C.goldDeep} strokeWidth="3" strokeLinecap="round" opacity=".7" />
      <path d="M20 84C34 70 52 62 72 60" fill="none" stroke={C.goldDeep} strokeWidth="2" strokeLinecap="round" opacity=".45" />
      <circle cx="100" cy="86" r="9" fill={C.green} />
      <circle cx="84" cy="95" r="7" fill={C.red} />
    </>
  ),
  idli: () => (
    <>
      <Shadow rx={48} />
      <Plate />
      {[
        [38, 78],
        [66, 80],
        [50, 62],
      ].map(([x, y], i) => (
        <g key={i}>
          <ellipse cx={x} cy={y} rx="19" ry="13" fill={C.white} />
          <ellipse cx={x - 5} cy={y - 4} rx="9" ry="4" fill="#fff" opacity=".7" />
          <ellipse cx={x} cy={y + 7} rx="17" ry="4" fill="#E3D9C6" opacity=".7" />
        </g>
      ))}
      <path d="M84 74h26c0 11-6 17-13 17s-13-6-13-17z" fill={C.bowl} />
      <ellipse cx="97" cy="74" rx="13" ry="4" fill={C.amber} />
      <Sprinkles points={[[92, 74], [100, 75], [96, 73]]} fill={C.brown} r={1.6} />
    </>
  ),
  vada: () => (
    <>
      <Shadow rx={46} />
      <Plate />
      {[
        [38, 76, 22, 15],
        [74, 70, 22, 15],
      ].map(([x, y, rx, ry], i) => (
        <g key={i}>
          <ellipse cx={x} cy={y + 4} rx={rx} ry={ry} fill={C.brown} />
          <ellipse cx={x} cy={y} rx={rx} ry={ry} fill="#D49A47" />
          <ellipse cx={x} cy={y + 1} rx="7" ry="4.6" fill={C.plate} />
          <ellipse cx={x - 7} cy={y - 7} rx="9" ry="3" fill="#F0C77A" opacity=".8" />
        </g>
      ))}
      <path d="M86 90h20c0 8-4 12-10 12s-10-4-10-12z" fill={C.greenDeep} />
      <ellipse cx="96" cy="90" rx="10" ry="3.4" fill={C.green} />
    </>
  ),
  pav: () => (
    <>
      <Shadow rx={42} cy={106} />
      <path d="M20 54c0-22 18-32 40-32s40 10 40 32z" fill="#E3A25B" />
      <ellipse cx="46" cy="36" rx="9" ry="3" fill="#F2C78C" opacity=".8" />
      <path d="M16 58c8 8 14-4 22 2s14-6 22 0 14-6 22 0 14-4 22 2v4H16z" fill={C.green} />
      <ellipse cx="60" cy="76" rx="38" ry="12" fill="#D9892B" />
      <ellipse cx="52" cy="72" rx="16" ry="5" fill="#EBA64A" opacity=".8" />
      <path d="M20 88h80c0 10-10 16-40 16S20 98 20 88z" fill="#E3A25B" />
      <circle cx="84" cy="73" r="3" fill={C.chilli} />
    </>
  ),
  pavbhaji: () => (
    <>
      <Shadow rx={48} />
      <Bowl top={56} />
      <ellipse cx="46" cy="56" rx="34" ry="9" fill="#D4452B" />
      <ellipse cx="40" cy="54" rx="18" ry="4" fill="#EE6A40" opacity=".8" />
      <rect x="36" y="42" width="16" height="9" rx="3" fill={C.yellow} />
      <Sprinkles points={[[60, 54], [68, 57], [52, 58], [74, 53]]} fill={C.green} r={2.2} />
      <rect x="78" y="66" width="30" height="22" rx="10" fill="#E3A25B" transform="rotate(-8 93 77)" />
      <rect x="86" y="82" width="30" height="20" rx="9" fill="#EBB36E" transform="rotate(6 101 92)" />
    </>
  ),
  puri: () => (
    <>
      <Shadow rx={48} />
      <Plate />
      {[
        [32, 76],
        [60, 82],
        [88, 76],
        [46, 62],
        [74, 64],
      ].map(([x, y], i) => (
        <g key={i}>
          <circle cx={x} cy={y} r="13" fill="#E3A94E" />
          <circle cx={x - 3} cy={y - 4} r="5" fill="#F3CF8A" opacity=".8" />
          <ellipse cx={x + 2} cy={y - 8} rx="4" ry="1.8" fill={C.brown} opacity=".7" />
        </g>
      ))}
      <path d="M88 44h20c0 9-4 14-10 14s-10-5-10-14z" fill="#E7F3EA" opacity=".9" />
      <ellipse cx="98" cy="48" rx="9" ry="3" fill={C.greenDeep} />
    </>
  ),
  chaat: () => (
    <>
      <Shadow rx={46} />
      <Plate />
      <path d="M20 88c4-28 20-42 40-42s36 14 40 42z" fill="#E9B863" />
      <path d="M32 74c8-8 14-6 20-2M62 58c6-2 12 0 18 6M44 62l6 6M72 78l8 4M48 82l8-2M86 70l6 6" stroke={C.amber} strokeWidth="4" strokeLinecap="round" fill="none" />
      <circle cx="50" cy="66" r="3.6" fill="#B03A6B" />
      <circle cx="74" cy="70" r="3.2" fill="#B03A6B" />
      <circle cx="62" cy="52" r="3" fill={C.red} />
      <path d="M56 46c6-8 16-8 18-3-6 1-12 5-18 3z" fill={C.green} />
      <Sprinkles points={[[40, 80], [82, 60], [68, 84]]} fill={C.greenDeep} r={2.6} />
    </>
  ),
  bhatura: () => (
    <>
      <Shadow rx={48} />
      <Plate />
      <path d="M10 70c2-18 22-28 40-26 22 2 32 12 30 28-2 12-18 18-38 16S8 84 10 70z" fill="#E6B05A" />
      <path d="M26 60c8-8 20-10 30-8M30 78c10 4 24 4 34-2" stroke={C.goldDeep} strokeWidth="3" strokeLinecap="round" fill="none" opacity=".6" />
      <ellipse cx="38" cy="58" rx="10" ry="4" fill="#F5D18A" opacity=".8" />
      <path d="M74 66h32c0 14-7 22-16 22s-16-8-16-22z" fill={C.bowl} />
      <ellipse cx="90" cy="66" rx="16" ry="5" fill="#9A5A24" />
      <Sprinkles points={[[84, 66], [92, 68], [96, 65], [88, 64]]} fill="#D49A47" r={2.4} />
    </>
  ),
  paratha: () => (
    <>
      <Shadow rx={46} />
      <Plate />
      <path d="M16 88L60 28l44 60z" fill="#E4B061" />
      <path d="M30 82L60 44l30 38z" fill="#EBC079" />
      <path d="M60 28v60M38 70h44M46 56h28" stroke={C.goldDeep} strokeWidth="2.4" strokeLinecap="round" opacity=".55" />
      <rect x="50" y="48" width="20" height="14" rx="3" fill={C.yellow} transform="rotate(-6 60 55)" />
      <Sprinkles points={[[40, 80], [78, 78], [64, 74]]} fill={C.goldDeep} r={2} />
    </>
  ),
  roll: () => (
    <>
      <Shadow rx={46} />
      <rect x="22" y="38" width="84" height="38" rx="19" fill="#E6B769" transform="rotate(-16 64 57)" />
      <rect x="22" y="38" width="84" height="38" rx="19" fill="none" stroke={C.goldDeep} strokeWidth="2.6" opacity=".5" transform="rotate(-16 64 57)" />
      <circle cx="98" cy="48" r="13" fill="#5B3020" transform="rotate(-16 64 57)" />
      <circle cx="94" cy="48" r="6" fill={C.green} transform="rotate(-16 64 57)" />
      <circle cx="102" cy="52" r="4.4" fill={C.red} transform="rotate(-16 64 57)" />
      <path d="M26 82c10-12 30-12 48-18l8 26c-16 8-42 12-56-8z" fill="#C92E4A" />
      <path d="M30 84l36-16" stroke="#F4B6C2" strokeWidth="2.4" strokeLinecap="round" opacity=".7" />
    </>
  ),
  thali: () => (
    <>
      <Shadow rx={52} />
      <circle cx="60" cy="62" r="50" fill={C.steelDark} />
      <circle cx="60" cy="60" r="50" fill={C.steel} />
      <circle cx="60" cy="60" r="42" fill="none" stroke="#fff" strokeWidth="2" opacity=".5" />
      {[
        [34, 38, "#E2603A"],
        [60, 30, "#C9A24A"],
        [86, 38, "#5A2B1B"],
        [34, 78, "#F0DDA0"],
        [86, 78, "#D4452B"],
      ].map(([x, y, fill], i) => (
        <g key={i}>
          <circle cx={x} cy={y} r="13" fill={C.steelDark} />
          <circle cx={x} cy={y} r="10.5" fill={fill} />
        </g>
      ))}
      <ellipse cx="60" cy="66" rx="14" ry="10" fill={C.white} />
      <Sprinkles points={[[56, 64], [64, 68], [60, 62]]} fill="#E6DCC8" r={1.8} />
      <circle cx="60" cy="86" r="9" fill="#E4B061" />
      <circle cx="60" cy="86" r="9" fill="none" stroke={C.goldDeep} strokeWidth="1.6" opacity=".5" />
    </>
  ),
  biryani: () => (
    <>
      <Shadow rx={44} />
      <Bowl />
      <path d="M20 62c4-28 20-40 40-40s36 12 40 40z" fill="#F4DCA2" />
      <path d="M36 54c8-6 14-5 20-2M62 40c6-2 12 0 18 6M46 38l6 6M74 56l8 4M50 60l8-2" stroke="#F59E0B" strokeWidth="4.5" strokeLinecap="round" fill="none" />
      <circle cx="52" cy="46" r="3.5" fill={C.red} />
      <circle cx="76" cy="50" r="3" fill={C.red} />
      <circle cx="40" cy="58" r="3" fill={C.red} />
      <path d="M58 24c6-9 18-9 20-4-7 2-13 6-20 4z" fill={C.green} />
    </>
  ),
  noodles: () => (
    <>
      <Shadow rx={44} />
      <Bowl top={58} />
      <path d="M22 58c2-18 18-26 38-26s36 8 38 26z" fill="#E9C56F" />
      <path d="M28 54c8-8 14 4 22-4s14 6 22-2 14 4 22-2M34 46c8-6 14 4 22-2s12 4 20-2M40 38c6-4 12 2 18-2" stroke="#C99A3C" strokeWidth="3.2" strokeLinecap="round" fill="none" />
      <circle cx="46" cy="44" r="3" fill={C.green} />
      <circle cx="72" cy="40" r="3" fill={C.red} />
      <circle cx="84" cy="50" r="2.6" fill={C.green} />
      <path d="M78 12L96 50M86 10L102 46" stroke="#B9783C" strokeWidth="3" strokeLinecap="round" />
    </>
  ),
  dry: ({ tone, garnish }) => {
    const [deep, light] = DRY[tone] || DRY.dark;
    return (
      <>
        <Shadow rx={44} />
        <Bowl top={60} />
        <path d="M20 60c2-18 18-26 40-26s38 8 40 26z" fill={deep} />
        {[
          [38, 46],
          [54, 40],
          [70, 44],
          [84, 50],
          [46, 54],
          [62, 52],
          [76, 56],
        ].map(([x, y], i) => (
          <g key={i}>
            {garnish === "paneer" ? (
              <rect x={x - 6} y={y - 6} width="12" height="12" rx="3" fill={i % 2 ? "#F3E6C8" : light} transform={`rotate(${i * 17} ${x} ${y})`} />
            ) : (
              <circle cx={x} cy={y} r="7.4" fill={garnish === "chicken" ? "#A5602F" : light} />
            )}
            <ellipse cx={x - 2} cy={y - 3} rx="3" ry="1.6" fill="#fff" opacity=".28" />
          </g>
        ))}
        {garnish === "paneer" ? <rect x="48" y="34" width="12" height="9" rx="3" fill={C.greenDeep} /> : null}
        {garnish === "chicken" ? <Sprinkles points={[[44, 40], [66, 36], [80, 44]]} fill={C.chilli} r={3} /> : null}
        <path d="M54 34c4-8 14-8 16-3-5 1-10 4-16 3z" fill={C.green} />
      </>
    );
  },
  rice: ({ tone }) => {
    const [deep, light] = RICE[tone] || RICE.cream;
    return (
      <>
        <Shadow rx={44} />
        <Bowl top={60} />
        <path d="M18 60c4-26 20-38 42-38s38 12 42 38z" fill={deep} />
        <ellipse cx="50" cy="40" rx="18" ry="8" fill={light} opacity=".7" />
        {tone === "lemon" ? <Sprinkles points={[[44, 48], [66, 42], [78, 54], [54, 34]]} fill={C.brownDeep} r={2.2} /> : null}
        {tone === "upma" ? <Sprinkles points={[[44, 48], [66, 42], [78, 54], [54, 34], [60, 52]]} fill={C.green} r={2.4} /> : null}
        {tone === "fried" ? (
          <>
            <Sprinkles points={[[46, 44], [68, 38], [80, 52], [56, 52]]} fill={C.yellow} r={3.4} />
            <Sprinkles points={[[60, 44], [74, 44], [42, 54]]} fill={C.greenDeep} r={2.4} />
          </>
        ) : null}
        {tone === "schezwan" ? <Sprinkles points={[[46, 44], [68, 38], [80, 52], [56, 52]]} fill={C.chilli} r={3} /> : null}
        {tone === "khichdi" ? <Sprinkles points={[[46, 46], [68, 40], [78, 54]]} fill={C.goldDeep} r={2.6} /> : null}
        {tone === "cream" ? <Sprinkles points={[[44, 48], [66, 42], [78, 54], [54, 34], [62, 54]]} fill="#9A7B3A" r={1.8} /> : null}
        <path d="M58 22c6-9 18-9 20-4-7 2-13 6-20 4z" fill={C.green} />
      </>
    );
  },
  curry: ({ tone, garnish }) => {
    const [deep, light] = SAUCE[tone] || SAUCE.butter;
    return (
      <>
        <Shadow rx={44} />
        <Bowl top={54} />
        <ellipse cx="60" cy="54" rx="48" ry="12" fill={deep} />
        <ellipse cx="52" cy="51" rx="28" ry="6" fill={light} opacity=".85" />
        {tone === "butter" || tone === "dal" ? (
          <path d="M44 52c8-6 20-6 30 0-8 4-22 4-30 0z" fill="#FFF4DC" opacity=".85" />
        ) : null}
        {garnish === "paneer" ? (
          <>
            <rect x="34" y="40" width="14" height="14" rx="3" fill="#F6E9CC" />
            <rect x="62" y="38" width="14" height="14" rx="3" fill="#F2E2BE" transform="rotate(10 69 45)" />
            <rect x="82" y="46" width="12" height="12" rx="3" fill="#F6E9CC" />
          </>
        ) : null}
        {garnish === "chicken" ? (
          <>
            <ellipse cx="38" cy="47" rx="10" ry="7" fill="#B8662F" />
            <ellipse cx="64" cy="43" rx="11" ry="7" fill="#C4733A" />
            <ellipse cx="86" cy="50" rx="9" ry="6" fill="#B8662F" />
          </>
        ) : null}
        {garnish === "prawn" ? (
          <>
            <path d="M32 50c0-12 14-16 22-8-6 0-10 4-8 10-6 2-14 0-14-2z" fill="#F5A38A" />
            <path d="M62 46c0-12 14-16 22-8-6 0-10 4-8 10-6 2-14 0-14-2z" fill="#F5A38A" />
          </>
        ) : null}
        {garnish === "crab" ? (
          <>
            <path d="M30 52c-4-12 6-18 14-14l-6 8 8 2c0 6-8 8-16 4z" fill="#E0412F" />
            <path d="M70 46c-2-12 8-16 16-10l-7 7 8 4c-2 6-10 6-17-1z" fill="#E0412F" />
          </>
        ) : null}
        <path d="M54 40c4-8 14-8 16-3-5 1-10 4-16 3z" fill={C.green} />
      </>
    );
  },
  fish: () => (
    <>
      <Shadow rx={48} />
      <Plate />
      <path d="M12 74c14-22 44-28 66-14l22-14v34L78 94C54 98 26 94 12 74z" fill="#D49246" />
      <path d="M14 74c14-16 40-22 60-12" fill="none" stroke="#F0C27A" strokeWidth="4" strokeLinecap="round" opacity=".8" />
      <path d="M40 66l6 20M54 64l6 22M68 66l5 18" stroke={C.brown} strokeWidth="2.6" strokeLinecap="round" opacity=".5" />
      <circle cx="24" cy="70" r="3" fill={C.brownDeep} />
      <path d="M84 82a14 14 0 0120 6l-20 4z" fill="#F4D35E" />
      <Sprinkles points={[[48, 82], [70, 80]]} fill={C.green} r={2.6} />
      <circle cx="96" cy="72" r="6" fill="none" stroke="#B03A6B" strokeWidth="2.4" />
    </>
  ),
  bowl: () => (
    <>
      <Shadow rx={44} />
      <Bowl rim="#E5DDD0" body={C.cream} top={58} />
      <path d="M20 58c0-16 18-24 40-24s40 8 40 24z" fill="#7BBF5A" />
      <path d="M30 52c6-10 14-12 22-6M62 42c8-6 18-4 24 4M44 40c4-6 10-8 16-4" stroke={C.greenDeep} strokeWidth="3.4" strokeLinecap="round" fill="none" />
      <circle cx="44" cy="46" r="6" fill={C.red} />
      <circle cx="74" cy="44" r="5.4" fill="#F5A524" />
      <rect x="54" y="40" width="12" height="9" rx="2" fill="#F3E6C8" />
      <Sprinkles points={[[36, 54], [84, 54], [60, 54], [50, 36]]} fill={C.goldDeep} r={2} />
    </>
  ),
  jamun: () => (
    <>
      <Shadow rx={42} cy={106} />
      <path d="M16 58h88c0 27-19 44-44 44S16 85 16 58z" fill={C.cream} />
      <ellipse cx="60" cy="58" rx="44" ry="9" fill="#E59B2E" />
      <circle cx="43" cy="52" r="15" fill="#6B2E1A" />
      <circle cx="76" cy="52" r="15" fill="#7B3720" />
      <circle cx="60" cy="41" r="14" fill="#5B2514" />
      <path d="M52 35c3-2 8-2 11 0" stroke="#A25B3A" strokeWidth="3" fill="none" strokeLinecap="round" />
      <Sprinkles points={[[48, 46], [66, 44], [58, 56]]} fill="#7BBF5A" r={1.8} />
    </>
  ),
  rasmalai: () => (
    <>
      <Shadow rx={44} cy={106} />
      <path d="M12 62h96c0 26-20 42-48 42S12 88 12 62z" fill={C.cream} />
      <path d="M12 62h96" stroke="#E5DDD0" strokeWidth="3" />
      <ellipse cx="60" cy="62" rx="46" ry="10" fill="#F8E7B0" />
      <ellipse cx="42" cy="58" rx="19" ry="9" fill="#FFFBEF" />
      <ellipse cx="78" cy="58" rx="19" ry="9" fill="#FFFBEF" />
      <ellipse cx="60" cy="52" rx="19" ry="9" fill="#FFFFFF" />
      <Sprinkles points={[[52, 50], [66, 51], [58, 54], [40, 56], [78, 56]]} fill="#7BBF5A" r={1.9} />
      <path d="M56 46c1-3 4-3 5 0" stroke="#F2B233" strokeWidth="2" strokeLinecap="round" fill="none" />
    </>
  ),
  brownie: () => (
    <>
      <Shadow rx={46} />
      <Plate />
      <path d="M22 76L60 62l38 14-38 16z" fill="#2B140C" />
      <path d="M22 76v-14l38-14 38 14v14L60 62z" fill="#4A2315" />
      <path d="M22 62l38-14 38 14-38 14z" fill="#5B2D1B" />
      <path d="M34 62c8-4 12 2 18-4s14 2 22-4 10 2 16-2" stroke="#2B140C" strokeWidth="3.4" strokeLinecap="round" fill="none" />
      <circle cx="50" cy="60" r="3.6" fill="#C79B6B" />
      <circle cx="72" cy="56" r="3.2" fill="#C79B6B" />
      <circle cx="82" cy="66" r="2.8" fill="#C79B6B" />
    </>
  ),
  custard: () => (
    <>
      <Shadow rx={34} cy={106} />
      <path d="M28 34h64l-8 62c-1 6-6 9-12 9H48c-6 0-11-3-12-9z" fill="#EAF6FF" opacity=".28" />
      <path d="M32 52h56l-5 44c-1 5-5 8-10 8H47c-5 0-9-3-10-8z" fill="#F7E3A4" />
      <path d="M33 62h54l-1.5 12h-51z" fill="#F4C2D0" opacity=".9" />
      <circle cx="44" cy="68" r="5" fill="#E24B3A" />
      <circle cx="62" cy="70" r="5" fill="#F5A524" />
      <circle cx="78" cy="68" r="4.6" fill="#7BBF5A" />
      <path d="M32 52h56" stroke="#FFF7D6" strokeWidth="3" strokeLinecap="round" />
      <circle cx="60" cy="44" r="8" fill="#E24B3A" />
      <path d="M60 36c0-4 3-6 6-6" stroke={C.greenDeep} strokeWidth="2.4" strokeLinecap="round" fill="none" />
      <path d="M28 34h64" stroke="#D5E4F0" strokeWidth="3" strokeLinecap="round" />
    </>
  ),
  chikki: () => (
    <>
      <Shadow rx={46} />
      <rect x="14" y="68" width="62" height="22" rx="4" fill="#B8742C" transform="rotate(-6 45 79)" />
      <rect x="40" y="46" width="64" height="24" rx="4" fill="#D49246" transform="rotate(5 72 58)" />
      <rect x="22" y="40" width="46" height="20" rx="4" fill="#C98035" transform="rotate(-10 45 50)" />
      {[
        [30, 76],
        [46, 80],
        [60, 72],
        [54, 56],
        [74, 56],
        [90, 62],
        [34, 48],
        [52, 46],
      ].map(([x, y], i) => (
        <ellipse key={i} cx={x} cy={y} rx="5" ry="3.4" fill="#F0C27A" transform={`rotate(${i * 25} ${x} ${y})`} />
      ))}
    </>
  ),
};

export default function DishArt({ name, cuisine, kind, size = "100%", className = "", title }) {
  const spec = kind ? { tone: "", garnish: "", ...kind } : dishKind(name, cuisine);
  const draw = ART[spec.kind] || ART.bowl;
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 120 120"
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
      focusable="false"
    >
      {draw(spec)}
    </svg>
  );
}

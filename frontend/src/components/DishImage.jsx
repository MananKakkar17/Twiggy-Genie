import { useState } from "react";
import { photoSrc } from "../lib/dishPhoto.js";
import DishArt from "./DishArt.jsx";

export default function DishImage({ name, cuisine, className = "", eager = false }) {
  const src = photoSrc(name, cuisine);
  const [failed, setFailed] = useState("");
  if (failed === src) return <DishArt name={name} cuisine={cuisine} className={className} />;
  return (
    <img
      className={`dish-img ${className}`}
      src={src}
      alt=""
      width="720"
      height="720"
      loading={eager ? "eager" : "lazy"}
      decoding="async"
      draggable="false"
      onError={() => setFailed(src)}
    />
  );
}

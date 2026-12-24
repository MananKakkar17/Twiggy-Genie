import { useEffect } from "react";

export default function usePageTitle(title) {
  useEffect(() => {
    const before = document.title;
    document.title = title ? `${title} | Twiggy Genie` : "Twiggy Genie: order food by just asking";
    return () => {
      document.title = before;
    };
  }, [title]);
}

import { useEffect, useRef } from "react";

export default function Dialog({ open, onClose, title, children, labelledBy = "dialog-title", wide = false }) {
  const ref = useRef(null);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    if (open && !node.open) node.showModal();
    if (!open && node.open) node.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className={`dialog ${wide ? "dialog-wide" : ""}`}
      aria-labelledby={labelledBy}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === ref.current) onClose();
      }}
    >
      {open ? (
        <div className="dialog-body">
          {title ? (
            <h2 id={labelledBy} className="dialog-title">
              {title}
            </h2>
          ) : null}
          {children}
        </div>
      ) : null}
    </dialog>
  );
}

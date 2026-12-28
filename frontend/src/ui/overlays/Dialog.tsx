import { X } from "lucide-react";
import { useId, useLayoutEffect, useRef } from "react";
import type { ReactNode } from "react";
import { IconButton } from "../controls/Inputs";
import "./dialog.css";

export interface DialogProps {
  open: boolean;
  title: ReactNode;
  onClose: () => void;
  children: ReactNode;
  closeLabel?: string;
  description?: ReactNode;
  returnFocus?: HTMLElement | (() => HTMLElement | null);
  initialFocus?: () => HTMLElement | null;
}

function Overlay({
  open, title, onClose, returnFocus, initialFocus, description, children, closeLabel = "Close",
  kind,
}: DialogProps & { kind: "center" | "drawer" }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const headingId = useId();
  const descriptionId = useId();
  const focusHandlers = useRef({ returnFocus, initialFocus });
  useLayoutEffect(() => {
    focusHandlers.current = { returnFocus, initialFocus };
  }, [returnFocus, initialFocus]);

  useLayoutEffect(() => {
    const node = dialog.current;
    if (!node || !open) return;
    const opener = document.activeElement;
    node.returnValue = "";
    node.showModal();
    focusHandlers.current.initialFocus?.()?.focus();

    return () => {
      node.close();
      // Native close restores a connected trigger. Supply the current logical anchor after a list refresh.
      const override = focusHandlers.current.returnFocus;
      if (opener instanceof HTMLElement && opener.isConnected && document.activeElement === opener) return;
      const fallback = typeof override === "function" ? override() : override;
      if (fallback?.isConnected) fallback.focus();
    };
  }, [open]);

  return (
    <dialog
      ref={dialog}
      className="cd-dialog cd-motion-sheet"
      data-kind={kind}
      aria-labelledby={headingId}
      aria-describedby={description ? descriptionId : undefined}
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      onClose={() => { if (open && !dialog.current?.open) onClose(); }}
    >
      <header className="cd-dialog-header">
        <h2 id={headingId}>{title}</h2>
        <IconButton label={closeLabel} onClick={onClose}>
          <X size={20} strokeWidth={1.75} />
        </IconButton>
      </header>
      {description && <p id={descriptionId}>{description}</p>}
      <div className="cd-dialog-body">{children}</div>
    </dialog>
  );
}

export function Dialog(props: DialogProps) { return <Overlay {...props} kind="center" />; }
export function Drawer(props: DialogProps) { return <Overlay {...props} kind="drawer" />; }

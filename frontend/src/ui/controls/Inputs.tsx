import { Eye, EyeOff } from "lucide-react";
import { cloneElement, forwardRef, useId, useRef, useState } from "react";
import type {
  ButtonHTMLAttributes,
  InputHTMLAttributes,
  ReactElement,
  ReactNode,
  SelectHTMLAttributes,
} from "react";
import "./inputs.css";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "quiet" | "danger";
  busy?: boolean;
  busyLabel?: string;
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { children, variant = "primary", busy, busyLabel, className, type = "button", onClick, ...props },
  ref,
) {
  return (
    <button
      {...props}
      ref={ref}
      type={type}
      className={className ? `cd-button ${className}` : "cd-button"}
      data-variant={variant}
      aria-busy={busy || undefined}
      aria-disabled={busy || props["aria-disabled"]}
      onClick={(event) => {
        if (busy || props["aria-disabled"] === true || props["aria-disabled"] === "true") {
          event.preventDefault();
          return;
        }
        onClick?.(event);
      }}
    >
      {busy && <span className="cd-button-busy" aria-hidden="true" />}
      {busy && busyLabel ? busyLabel : children}
    </button>
  );
});

type IconButtonProps = Omit<ButtonProps, "aria-label"> & { label: string };

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { label, children, className, variant = "quiet", ...props },
  ref,
) {
  return (
    <Button
      {...props}
      ref={ref}
      variant={variant}
      aria-label={label}
      className={className ? `cd-icon-button ${className}` : "cd-icon-button"}
    >
      <span aria-hidden="true">{children}</span>
    </Button>
  );
});

interface FieldChildProps {
  id?: string;
  required?: boolean;
  "aria-invalid"?: InputHTMLAttributes<HTMLInputElement>["aria-invalid"];
  "aria-describedby"?: string;
}

interface FieldProps {
  label: ReactNode;
  error?: ReactNode;
  hint?: ReactNode;
  children: ReactElement<FieldChildProps>;
}

export function Field({ label, error, hint, children }: FieldProps) {
  const fieldId = useId();
  const id = children.props.id || fieldId;
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [
    children.props["aria-describedby"],
    hint && hintId,
    error && errorId,
  ].filter(Boolean).join(" ");

  return (
    <div className="cd-field">
      <label htmlFor={id}>
        {label}
        {children.props.required && <span aria-hidden="true"> *</span>}
      </label>
      {hint && <p id={hintId} className="cd-field-hint">{hint}</p>}
      {cloneElement(children, {
        id,
        "aria-invalid": Boolean(error) || children.props["aria-invalid"] || false,
        "aria-describedby": describedBy || undefined,
      })}
      {error && <p id={errorId} className="cd-field-error">{error}</p>}
    </div>
  );
}

type TextInputProps = Omit<InputHTMLAttributes<HTMLInputElement>, "type">;

export const Phone = forwardRef<HTMLInputElement, TextInputProps>(function Phone(props, ref) {
  return <input autoComplete="tel" inputMode="tel" {...props} ref={ref} type="tel" dir="ltr" />;
});

interface PasswordProps extends TextInputProps {
  showLabel?: string;
  hideLabel?: string;
}

export const Password = forwardRef<HTMLInputElement, PasswordProps>(function Password(
  { showLabel = "Show password", hideLabel = "Hide password", ...props },
  ref,
) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="cd-password">
      <input autoComplete="current-password" {...props} ref={ref} type={visible ? "text" : "password"} />
      <IconButton
        label={showLabel}
        title={visible ? hideLabel : showLabel}
        aria-pressed={visible}
        aria-controls={props.id}
        onClick={() => setVisible((previous) => !previous)}
      >
        {visible ? <EyeOff size={20} /> : <Eye size={20} />}
      </IconButton>
    </div>
  );
});

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  function Select(props, ref) {
    return <select {...props} ref={ref} />;
  },
);

interface MenuAction {
  id: string;
  label: string;
  onSelect: () => void;
  disabled?: boolean;
}

export function Menu({ label, actions }: { label: string; actions: readonly MenuAction[] }) {
  const details = useRef<HTMLDetailsElement>(null);
  const trigger = useRef<HTMLElement | null>(null);
  function dismiss() {
    if (details.current) details.current.open = false;
    trigger.current?.focus();
  }
  return (
    <details
      className="cd-command-list"
      ref={details}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !details.current?.open) return;
        event.preventDefault();
        event.stopPropagation();
        dismiss();
      }}
    >
      <summary ref={(element) => { trigger.current = element; }} className="cd-button" data-variant="quiet">
        {label}
      </summary>
      <ul className="cd-command-actions">
        {actions.map(({ id, label: actionLabel, onSelect, disabled }) => (
          <li key={id}>
            <Button variant="quiet" disabled={disabled} onClick={() => { dismiss(); onSelect(); }}>
              {actionLabel}
            </Button>
          </li>
        ))}
      </ul>
    </details>
  );
}

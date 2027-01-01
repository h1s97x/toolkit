import {
  forwardRef,
  type ButtonHTMLAttributes,
  type HTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TdHTMLAttributes,
  type TextareaHTMLAttributes,
  type ThHTMLAttributes,
} from 'react';
import type { UiTone } from './tokens';

export function cx(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(' ');
}

type ClassValue = string | false | null | undefined;

/* ---------------------------------- Button --------------------------------- */

export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger';
export type ButtonSize = 'sm' | 'md' | 'lg' | 'icon';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  block?: boolean;
}

export function buttonClassName({
  variant = 'primary',
  size = 'md',
  block = false,
  className,
}: {
  variant?: ButtonVariant;
  size?: ButtonSize;
  block?: boolean;
  className?: ClassValue;
} = {}): string {
  return cx(
    'ui-btn',
    `ui-btn-${variant}`,
    size !== 'md' && `ui-btn-${size}`,
    block && 'ui-btn-block',
    className,
  );
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'primary', size = 'md', block = false, className, type = 'button', ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={buttonClassName({ variant, size, block, className })}
      {...props}
    />
  );
});

/* ---------------------------------- Badge ---------------------------------- */

export type BadgeVariant = 'brand' | 'info' | 'success' | 'warning' | 'danger' | 'neutral';

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  dot?: boolean;
}

export function badgeClassName(variant: BadgeVariant = 'neutral', className?: ClassValue): string {
  return cx('ui-badge', `ui-badge-${variant}`, className);
}

export function Badge({ variant = 'neutral', dot = false, className, children, ...props }: BadgeProps) {
  return (
    <span className={badgeClassName(variant, className)} {...props}>
      {dot ? <span className="ui-badge-dot" aria-hidden="true" /> : null}
      {children}
    </span>
  );
}

/* ---------------------------------- Card ----------------------------------- */

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx('ui-card', className)} {...props} />;
}

export function CardHeader({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx('ui-card-header', className)} {...props} />;
}

export function CardTitle({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return <h3 className={cx('ui-card-title', className)} {...props} />;
}

export function CardDescription({ className, ...props }: HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cx('ui-card-desc', className)} {...props} />;
}

export function CardContent({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx('ui-card-content', className)} {...props} />;
}

export function CardFooter({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx('ui-card-footer', className)} {...props} />;
}

/* -------------------------------- StatCard --------------------------------- */

export interface StatCardProps {
  label: ReactNode;
  value: ReactNode;
  hint?: ReactNode;
  icon?: ReactNode;
  tone?: UiTone;
  className?: string;
}

export function StatCard({ label, value, hint, icon, tone = 'brand', className }: StatCardProps) {
  return (
    <article className={cx('ui-stat-card', className)} data-tone={tone}>
      <div className="ui-stat-head">
        <span className="ui-stat-label">{label}</span>
        {icon ? <span className="ui-stat-icon">{icon}</span> : null}
      </div>
      <strong className="ui-stat-value">{value}</strong>
      {hint ? <span className="ui-stat-hint">{hint}</span> : null}
    </article>
  );
}

/* ------------------------------- PageHeader -------------------------------- */

export interface PageHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  eyebrow?: ReactNode;
  actions?: ReactNode;
  className?: string;
}

export function PageHeader({ title, description, eyebrow, actions, className }: PageHeaderProps) {
  return (
    <div className={cx('ui-page-header', className)}>
      <div className="ui-page-heading">
        {eyebrow ? <div className="ui-eyebrow">{eyebrow}</div> : null}
        <h1 className="ui-page-title">{title}</h1>
        {description ? <p className="ui-page-desc">{description}</p> : null}
      </div>
      {actions ? <div className="ui-page-actions">{actions}</div> : null}
    </div>
  );
}

/* -------------------------------- EmptyState ------------------------------- */

export interface EmptyStateProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  icon?: ReactNode;
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
}

export function EmptyState({ icon, title, description, action, className, ...props }: EmptyStateProps) {
  return (
    <div className={cx('ui-empty', className)} {...props}>
      {icon ? <span className="ui-empty-icon">{icon}</span> : null}
      <p className="ui-empty-title">{title}</p>
      {description ? <p className="ui-empty-desc">{description}</p> : null}
      {action ? <div className="ui-empty-action">{action}</div> : null}
    </div>
  );
}

/* ---------------------------------- Form ----------------------------------- */

export interface FieldProps extends HTMLAttributes<HTMLDivElement> {
  label?: ReactNode;
  htmlFor?: string;
  hint?: ReactNode;
  error?: ReactNode;
}

export function Field({ label, htmlFor, hint, error, className, children, ...props }: FieldProps) {
  return (
    <div className={cx('ui-field', className)} {...props}>
      {label ? (
        <label className="ui-label" htmlFor={htmlFor}>
          {label}
        </label>
      ) : null}
      {children}
      {error ? (
        <span className="ui-field-error" role="alert">
          {error}
        </span>
      ) : hint ? (
        <span className="ui-field-hint">{hint}</span>
      ) : null}
    </div>
  );
}

export const Label = forwardRef<HTMLLabelElement, HTMLAttributes<HTMLLabelElement>>(function Label(
  { className, ...props },
  ref,
) {
  return <label ref={ref} className={cx('ui-label', className)} {...props} />;
});

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className, ...props }, ref) {
    return <input ref={ref} className={cx('ui-input', className)} {...props} />;
  },
);

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function Textarea({ className, ...props }, ref) {
    return <textarea ref={ref} className={cx('ui-textarea', className)} {...props} />;
  },
);

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  function Select({ className, ...props }, ref) {
    return <select ref={ref} className={cx('ui-select', className)} {...props} />;
  },
);

/* ---------------------------------- Table ---------------------------------- */

export function Table({ className, ...props }: HTMLAttributes<HTMLTableElement>) {
  return (
    <div className="ui-table-wrap">
      <table className={cx('ui-table', className)} {...props} />
    </div>
  );
}

export function TableHeader({ className, ...props }: HTMLAttributes<HTMLTableSectionElement>) {
  return <thead className={className} {...props} />;
}

export function TableBody({ className, ...props }: HTMLAttributes<HTMLTableSectionElement>) {
  return <tbody className={className} {...props} />;
}

export function TableRow({ className, ...props }: HTMLAttributes<HTMLTableRowElement>) {
  return <tr className={className} {...props} />;
}

export function TableHead({ className, ...props }: ThHTMLAttributes<HTMLTableCellElement>) {
  return <th className={className} {...props} />;
}

export function TableCell({ className, ...props }: TdHTMLAttributes<HTMLTableCellElement>) {
  return <td className={className} {...props} />;
}

/* --------------------------------- Layout ---------------------------------- */

export function Topbar({ className, ...props }: HTMLAttributes<HTMLElement>) {
  return <header className={cx('ui-topbar', className)} {...props} />;
}

export function TopbarBrandSlot({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx('ui-topbar-brand-slot', className)} {...props} />;
}

export function TopbarBrand({
  icon,
  title,
  subtitle,
  className,
}: {
  icon?: ReactNode;
  title: ReactNode;
  subtitle?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cx('ui-brand', className)}>
      {icon ? <span className="ui-brand-mark">{icon}</span> : null}
      <span className="ui-brand-text">
        <span className="ui-brand-title">{title}</span>
        {subtitle ? <span className="ui-brand-subtitle">{subtitle}</span> : null}
      </span>
    </div>
  );
}

export function TopbarNav({ className, ...props }: HTMLAttributes<HTMLElement>) {
  return <nav className={cx('ui-topbar-nav', className)} {...props} />;
}

export function TopbarActions({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx('ui-topbar-actions', className)} {...props} />;
}

/* ------------------------------- Misc atoms -------------------------------- */

export function Divider({ className, ...props }: HTMLAttributes<HTMLHRElement>) {
  return <hr className={cx('ui-divider', className)} {...props} />;
}

export function Skeleton({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx('ui-skeleton', className)} aria-hidden="true" {...props} />;
}

export function Spinner({ className, ...props }: HTMLAttributes<HTMLSpanElement>) {
  return <span className={cx('ui-spinner', className)} aria-hidden="true" {...props} />;
}

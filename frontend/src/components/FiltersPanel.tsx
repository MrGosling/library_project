import { FormEvent, ReactNode } from 'react';

interface FiltersPanelProps {
  onSubmit?: (e: FormEvent<HTMLFormElement>) => void;
  onReset: () => void;
  children: ReactNode;
}

export function FiltersPanel({ onSubmit, onReset, children }: FiltersPanelProps) {
  return (
    <form
      className="filters card"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit?.(e);
      }}
    >
      <div className="filters__fields">{children}</div>

      <div className="filters__actions">
        <button type="submit" className="btn btn-primary">
          Найти
        </button>
        <button type="button" className="btn btn-secondary" onClick={onReset}>
          Сбросить фильтры
        </button>
      </div>
    </form>
  );
}
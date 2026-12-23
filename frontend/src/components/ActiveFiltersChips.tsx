export interface FilterChip {
  key: string;
  label: string;
  onRemove: () => void;
}

interface ActiveFiltersChipsProps {
  chips: FilterChip[];
}

export function ActiveFiltersChips({ chips }: ActiveFiltersChipsProps) {
  if (!chips.length) return null;

  return (
    <div className="active-filters">
      {chips.map((chip) => (
        <span className="filter-chip" key={chip.key}>
          {chip.label}
          <button
            type="button"
            className="filter-chip__remove"
            onClick={chip.onRemove}
            aria-label={`Удалить фильтр ${chip.label}`}
          >
            ×
          </button>
        </span>
      ))}
    </div>
  );
}
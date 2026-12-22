import type { ChangeEvent } from 'react';

export interface FilterOption {
  value: string;
  label: string;
}

export interface TextFilter {
  name: string;
  label: string;
  value: string;
  placeholder?: string;
}

export interface SelectFilter {
  name: string;
  label: string;
  value: string;
  options: FilterOption[];
}

export interface NumericRangeFilter {
  fromName: string;
  toName: string;
  label: string;
  fromValue: string;
  toValue: string;
  fromPlaceholder?: string;
  toPlaceholder?: string;
}

export interface CheckboxGroupFilter {
  name: string;
  label: string;
  values: string[];
  options: FilterOption[];
  disabled?: boolean;
}

export interface ActiveFilterChip {
  id: string;
  label: string;
}

interface FiltersPanelProps {
  title: string;
  searchValue: string;
  searchPlaceholder: string;
  textFilters?: TextFilter[];
  selects?: SelectFilter[];
  numericRanges?: NumericRangeFilter[];
  checkboxGroups?: CheckboxGroupFilter[];
  chips: ActiveFilterChip[];
  shareMessage?: string;
  onSearchChange: (value: string) => void;
  onFieldChange: (name: string, value: string) => void;
  onCheckboxChange: (name: string, value: string, checked: boolean) => void;
  onRemoveChip: (id: string) => void;
  onApply: () => void;
  onReset: () => void;
  onShare: () => void;
}

export default function FiltersPanel({
  title,
  searchValue,
  searchPlaceholder,
  textFilters = [],
  selects = [],
  numericRanges = [],
  checkboxGroups = [],
  chips,
  shareMessage = '',
  onSearchChange,
  onFieldChange,
  onCheckboxChange,
  onRemoveChip,
  onApply,
  onReset,
  onShare,
}: FiltersPanelProps) {
  const handleSearchChange = (event: ChangeEvent<HTMLInputElement>) => {
    onSearchChange(event.target.value);
  };

  return (
    <section className="filters-panel card" aria-label={title}>
      <h2 className="filters-panel__title">{title}</h2>

      <div className="filters-panel__controls">
        <label className="filters-panel__field filters-panel__search">
          <span>Поиск</span>
          <input
            type="search"
            value={searchValue}
            placeholder={searchPlaceholder}
            onChange={handleSearchChange}
          />
          <small>Результаты поиска обновляются через 500 мс после ввода.</small>
        </label>

        {textFilters.map((filter) => (
          <label className="filters-panel__field" key={filter.name}>
            <span>{filter.label}</span>
            <input
              type="text"
              value={filter.value}
              placeholder={filter.placeholder}
              onChange={(event) => onFieldChange(filter.name, event.target.value)}
            />
          </label>
        ))}

        {selects.map((filter) => (
          <label className="filters-panel__field" key={filter.name}>
            <span>{filter.label}</span>
            <select
              aria-label={filter.label}
              value={filter.value}
              onChange={(event) => onFieldChange(filter.name, event.target.value)}
            >
              {filter.options.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
        ))}

        {numericRanges.map((range) => (
          <div className="filters-panel__field filters-panel__range" key={range.fromName}>
            <span>{range.label}</span>
            <div className="filters-panel__range-inputs">
              <input
                type="number"
                aria-label={range.label + ' от'}
                placeholder={range.fromPlaceholder ?? 'От'}
                value={range.fromValue}
                onChange={(event) => onFieldChange(range.fromName, event.target.value)}
              />
              <input
                type="number"
                aria-label={range.label + ' до'}
                placeholder={range.toPlaceholder ?? 'До'}
                value={range.toValue}
                onChange={(event) => onFieldChange(range.toName, event.target.value)}
              />
            </div>
          </div>
        ))}

        {checkboxGroups.map((group) => (
          <fieldset
            className="filters-panel__checkbox-group"
            key={group.name}
            aria-label={group.label}
            disabled={group.disabled}
          >
            <legend>{group.label}</legend>
            <div className="filters-panel__checkboxes">
              {group.options.map((option) => (
                <label className="filters-panel__checkbox" key={option.value}>
                  <input
                    type="checkbox"
                    checked={group.values.includes(option.value)}
                    onChange={(event) =>
                      onCheckboxChange(group.name, option.value, event.target.checked)
                    }
                  />
                  <span>{option.label}</span>
                </label>
              ))}
              {group.options.length === 0 && (
                <span className="filters-panel__muted">Нет доступных значений</span>
              )}
            </div>
            {group.disabled && (
              <span className="filters-panel__error" role="alert">
                Не удалось загрузить {group.label.toLocaleLowerCase()}.
              </span>
            )}
          </fieldset>
        ))}
      </div>

      {chips.length > 0 && (
        <div className="filters-panel__chips" aria-label="Активные фильтры">
          <span className="filters-panel__chips-title">Активные фильтры:</span>
          {chips.map((chip) => (
            <button
              type="button"
              className="filters-panel__chip"
              key={chip.id}
              onClick={() => onRemoveChip(chip.id)}
              aria-label={'Убрать фильтр: ' + chip.label}
            >
              {chip.label}<span aria-hidden="true"> ×</span>
            </button>
          ))}
        </div>
      )}

      <div className="filters-panel__footer">
        <div className="filters-panel__actions">
          <button type="button" className="btn btn--primary" onClick={onApply}>
            Найти
          </button>
          <button type="button" className="btn btn--ghost" onClick={onReset}>
            Сбросить фильтры
          </button>
          <button type="button" className="btn btn--ghost" onClick={onShare}>
            Копировать ссылку
          </button>
        </div>
        {shareMessage && (
          <span className="filters-panel__share-message" role="status">
            {shareMessage}
          </span>
        )}
      </div>
    </section>
  );
}

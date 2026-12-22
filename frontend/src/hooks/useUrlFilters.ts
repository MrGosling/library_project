import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

export type UrlFilterValue = string | string[];
export type UrlFilterState = Record<string, UrlFilterValue>;

function parseFilters<T extends UrlFilterState>(
  params: URLSearchParams,
  defaults: T
): T {
  const result: Record<string, UrlFilterValue> = {};

  Object.entries(defaults).forEach(([key, defaultValue]) => {
    result[key] = Array.isArray(defaultValue)
      ? Array.from(new Set(params.getAll(key)))
      : params.get(key) ?? defaultValue;
  });

  return result as T;
}

function areFiltersEqual<T extends UrlFilterState>(left: T, right: T): boolean {
  return Object.keys(left).every((key) => {
    const leftValue = left[key];
    const rightValue = right[key];

    if (Array.isArray(leftValue) && Array.isArray(rightValue)) {
      return (
        leftValue.length === rightValue.length &&
        leftValue.every((value, index) => value === rightValue[index])
      );
    }

    return leftValue === rightValue;
  });
}

function serializeFilters<T extends UrlFilterState>(
  filters: T,
  defaults: T
): URLSearchParams {
  const params = new URLSearchParams();

  Object.entries(filters).forEach(([key, value]) => {
    if (Array.isArray(value)) {
      value.forEach((item) => params.append(key, item));
    } else if (value !== '' && value !== defaults[key]) {
      params.set(key, value);
    }
  });

  return params;
}

/** Синхронизирует состояние фильтров с query-параметрами URL. */
export function useUrlFilters<T extends UrlFilterState>(defaults: T) {
  const [searchParams, setSearchParams] = useSearchParams();
  const queryString = searchParams.toString();
  const lastQueryString = useRef(queryString);
  const [filters, setFilters] = useState<T>(() =>
    parseFilters(searchParams, defaults)
  );

  // Обратная синхронизация: переход назад/вперёд и открытие сохранённой ссылки.
  useEffect(() => {
    if (queryString === lastQueryString.current) return;

    lastQueryString.current = queryString;
    const nextFilters = parseFilters(new URLSearchParams(queryString), defaults);
    setFilters((current) =>
      areFiltersEqual(current, nextFilters) ? current : nextFilters
    );
  }, [queryString, defaults]);

  const commit = useCallback(
    (nextFilters: T) => {
      const nextParams = serializeFilters(nextFilters, defaults);
      setFilters(nextFilters);

      if (nextParams.toString() !== queryString) {
        setSearchParams(nextParams, { replace: true });
      }
    },
    [defaults, queryString, setSearchParams]
  );

  const patchFilters = useCallback(
    (patch: Partial<T>) => {
      commit({ ...filters, ...patch });
    },
    [commit, filters]
  );

  const resetFilters = useCallback(() => {
    commit({ ...defaults });
  }, [commit, defaults]);

  return { filters, patchFilters, resetFilters };
}

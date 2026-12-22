
import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

function parseFilters<T extends object>(
  params: URLSearchParams,
  defaults: T
): T {
  const result: Partial<T> = {};

  (Object.entries(defaults) as [keyof T, T[keyof T]][]).forEach(
    ([key, defaultValue]) => {
      const parsed = Array.isArray(defaultValue)
        ? Array.from(new Set(params.getAll(String(key))))
        : params.get(String(key)) ?? defaultValue;

      result[key] = parsed as T[keyof T];
    }
  );

  return result as T;
}

function areFiltersEqual<T extends object>(left: T, right: T): boolean {
  return Object.keys(left).every((key) => {
    const leftValue = left[key as keyof T];
    const rightValue = right[key as keyof T];

    if (Array.isArray(leftValue) && Array.isArray(rightValue)) {
      return (
        leftValue.length === rightValue.length &&
        leftValue.every((value, index) => value === rightValue[index])
      );
    }

    return leftValue === rightValue;
  });
}

function serializeFilters<T extends object>(
  filters: T,
  defaults: T
): URLSearchParams {
  const params = new URLSearchParams();

  Object.entries(filters).forEach(([key, value]) => {
    if (Array.isArray(value)) {
      value.forEach((item) => params.append(key, item));
    } else if (value !== '' && value !== defaults[key as keyof T]) {
      params.set(key, value);
    }
  });

  return params;
}

/** Синхронизирует состояние фильтров с query-параметрами URL. */
export function useUrlFilters<T extends object>(defaults: T) {
  const [searchParams, setSearchParams] = useSearchParams();
  const queryString = searchParams.toString();
  const lastQueryString = useRef(queryString);

  const [filters, setFilters] = useState<T>(() =>
    parseFilters(searchParams, defaults)
  );

  useEffect(() => {
    if (queryString === lastQueryString.current) return;

    lastQueryString.current = queryString;
    const nextFilters = parseFilters(
      new URLSearchParams(queryString),
      defaults
    );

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

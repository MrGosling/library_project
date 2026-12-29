import { useEffect, useId, useRef, useState } from 'react';
import type { KeyboardEvent } from 'react';

import { STATUS_LABELS } from '../utils/readingStatus.js';
import type { ReadingStatus } from '../types.js';

interface StatusMenuProps {
  options: ReadingStatus[];
  onSelect: (status: ReadingStatus) => void;
  label?: string;
}

/**
 * Выпадающее меню смены статуса в стиле сайта.
 * Нативный <select> не даёт стилизовать список вариантов, поэтому меню
 * своё: кнопка + список с ролями ARIA и управлением с клавиатуры
 * (стрелки, Home/End, Enter/Пробел, Escape, Tab).
 */
export default function StatusMenu({
  options,
  onSelect,
  label = 'Изменить статус',
}: StatusMenuProps) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const listId = useId();

  useEffect(() => {
    if (!open) return;
    const handleClick = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', handleClick);
    listRef.current?.focus();
    return () => document.removeEventListener('mousedown', handleClick);
  }, [open]);

  const openMenu = (index = 0) => {
    setActive(index);
    setOpen(true);
  };

  const close = (returnFocus = true) => {
    setOpen(false);
    if (returnFocus) buttonRef.current?.focus();
  };

  const choose = (status: ReadingStatus) => {
    close();
    onSelect(status);
  };

  const handleButtonKey = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      openMenu(event.key === 'ArrowUp' ? options.length - 1 : 0);
    }
  };

  const handleListKey = (event: KeyboardEvent<HTMLUListElement>) => {
    const last = options.length - 1;
    switch (event.key) {
      case 'ArrowDown':
        event.preventDefault();
        setActive((i) => (i >= last ? 0 : i + 1));
        break;
      case 'ArrowUp':
        event.preventDefault();
        setActive((i) => (i <= 0 ? last : i - 1));
        break;
      case 'Home':
        event.preventDefault();
        setActive(0);
        break;
      case 'End':
        event.preventDefault();
        setActive(last);
        break;
      case 'Enter':
      case ' ':
        event.preventDefault();
        choose(options[active]);
        break;
      case 'Escape':
        event.preventDefault();
        close();
        break;
      case 'Tab':
        close(false);
        break;
      default:
    }
  };

  return (
    <div className="status-menu" ref={rootRef}>
      <button
        ref={buttonRef}
        type="button"
        className={`status-menu__button${open ? ' status-menu__button--open' : ''}`}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        disabled={options.length === 0}
        onClick={() => (open ? close() : openMenu())}
        onKeyDown={handleButtonKey}
      >
        {label}
        <span className="status-menu__chevron" aria-hidden="true" />
      </button>
      {open && (
        <ul
          ref={listRef}
          id={listId}
          className="status-menu__list"
          role="listbox"
          aria-label={label}
          tabIndex={-1}
          aria-activedescendant={`${listId}-${options[active]}`}
          onKeyDown={handleListKey}
        >
          {options.map((status, index) => (
            <li
              key={status}
              id={`${listId}-${status}`}
              role="option"
              aria-selected={index === active}
              className={`status-menu__option status-menu__option--${status}${
                index === active ? ' status-menu__option--active' : ''
              }`}
              onMouseEnter={() => setActive(index)}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => choose(status)}
            >
              <span className="status-menu__dot" aria-hidden="true" />
              {STATUS_LABELS[status]}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

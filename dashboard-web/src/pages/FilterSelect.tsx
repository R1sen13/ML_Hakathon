import { useEffect, useRef, useState } from 'react'

type FilterSelectProps = { value: string; options: string[]; onChange: (value: string) => void }

export function FilterSelect({ value, options, onChange }: FilterSelectProps) {
  const [isOpen, setIsOpen] = useState(false)
  const selectRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const closeOnOutsideClick = (event: MouseEvent) => { if (selectRef.current && !selectRef.current.contains(event.target as Node)) setIsOpen(false) }
    document.addEventListener('mousedown', closeOnOutsideClick)
    return () => document.removeEventListener('mousedown', closeOnOutsideClick)
  }, [])
  return <div className={`filter-select ${isOpen ? 'filter-select--open' : ''}`} ref={selectRef}><button className="filter-select__trigger" type="button" onClick={() => setIsOpen((open) => !open)} aria-expanded={isOpen}><span>{value}</span><span className="filter-select__arrow" aria-hidden="true">⌄</span></button>{isOpen && <div className="filter-select__menu" role="listbox">{options.map((option) => <button className={`filter-select__option ${option === value ? 'filter-select__option--selected' : ''}`} type="button" role="option" aria-selected={option === value} key={option} onClick={() => { onChange(option); setIsOpen(false) }}>{option}</button>)}</div>}</div>
}

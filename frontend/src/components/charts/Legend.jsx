/** Colour key. Text stays dark so that it is readable; the square shows the colour. */
export default function Legend({ items }) {
  return (
    <ul className="mb-4 flex flex-wrap gap-x-6 gap-y-1">
      {items.map(({ name, color, value }) => (
        <li key={name} className="flex items-center gap-2">
          <span
            aria-hidden="true"
            className="size-3 shrink-0 rounded-[3px]"
            style={{ backgroundColor: color }}
          />
          {name}
          {value && <span className="text-muted">{value}</span>}
        </li>
      ))}
    </ul>
  );
}

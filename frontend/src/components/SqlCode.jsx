const KEYWORDS =
  "SELECT|DISTINCT|FROM|JOIN|LEFT|RIGHT|INNER|OUTER|FULL|CROSS|ON|WHERE|AND|OR|NOT|IN|IS|NULL|LIKE|ILIKE|BETWEEN|GROUP|ORDER|BY|HAVING|LIMIT|OFFSET|AS|ASC|DESC|WITH|UNION|ALL|CASE|WHEN|THEN|ELSE|END|OVER|PARTITION|INTERVAL";

// Finds text in quotes first, so that a keyword inside quotes is not coloured.
const PARTS = new RegExp(`('(?:[^']|'')*'|\\b(?:${KEYWORDS})\\b)`, "g");

/** Colours SQL keywords and text values. React escapes the text, so it is safe. */
export default function SqlCode({ sql }) {
  return (
    <code>
      {sql.split(PARTS).map((part, index) => {
        // split() puts the matched parts at the odd positions.
        if (index % 2 === 0) return part;
        const color = part.startsWith("'") ? "text-alert" : "font-bold text-teal";
        return (
          <span key={index} className={color}>
            {part}
          </span>
        );
      })}
    </code>
  );
}

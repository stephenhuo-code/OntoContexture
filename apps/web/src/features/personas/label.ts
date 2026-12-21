// The 042 name field already contains the display text. Never parse it as a key.
type LabelSource = {
  name: string;
  displayName?: string | null;
  fixedName?: string;
  nameCollision?: boolean;
  disambiguate?: boolean;
};
export function personaLabel(ref: LabelSource) {
  const text = ref.displayName || ref.name;
  const fixed = ref.fixedName ?? ref.name;
  return (ref.nameCollision || ref.disambiguate) && text !== fixed
    ? text + "（" + fixed + "）"
    : text;
}

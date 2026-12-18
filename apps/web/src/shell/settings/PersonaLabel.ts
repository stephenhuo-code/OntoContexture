export function personaLabel(p: {
  name: string;
  fixedName?: string;
  disambiguate?: boolean;
}) {
  return p.disambiguate && p.fixedName && p.name !== p.fixedName
    ? p.name + "（" + p.fixedName + "）"
    : p.name;
}

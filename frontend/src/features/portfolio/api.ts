export function portfolioPath(path: string, familyId: string) {
  const separator = path.includes("?") ? "&" : "?";
  return `${path}${separator}family_id=${encodeURIComponent(familyId)}`;
}

type CsvRecord = Record<string, string>;

export function parseCsv(raw: string): CsvRecord[] {
  const rows: string[][] = [];
  let field = "";
  let row: string[] = [];
  let quoted = false;

  for (let index = 0; index < raw.length; index += 1) {
    const character = raw[index];
    if (quoted && character === '"' && raw[index + 1] === '"') {
      field += '"';
      index += 1;
    } else if (character === '"') {
      quoted = !quoted;
    } else if (character === "," && !quoted) {
      row.push(field.trim());
      field = "";
    } else if ((character === "\n" || character === "\r") && !quoted) {
      if (character === "\r" && raw[index + 1] === "\n") index += 1;
      row.push(field.trim());
      if (row.some((value) => value.length > 0)) rows.push(row);
      row = [];
      field = "";
    } else {
      field += character;
    }
  }
  if (quoted) throw Error("Unclosed quoted CSV field");
  if (field.length > 0 || row.length > 0) {
    row.push(field.trim());
    rows.push(row);
  }

  const [headers = [], ...records] = rows;
  if (new Set(headers).size !== headers.length) throw Error("Duplicate CSV header");
  return records.map((values, rowIndex) => {
    if (values.length !== headers.length) throw Error("Unexpected CSV field count in record " + (rowIndex + 1));
    return Object.fromEntries(headers.map((header, index) => [header, values[index]]));
  });
}

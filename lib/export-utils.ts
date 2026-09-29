import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";
import * as XLSX from "xlsx";

export function exportToCsv<T>(
  filename: string,
  data: T[],
  headers: { key: keyof T; label: string }[],
) {
  if (!data || !data.length) return;

  const headerRow = headers.map((h) => h.label).join(",");
  const rows = data.map((row) =>
    headers
      .map((h) => {
        const cell = row[h.key];
        if (typeof cell === "string") {
          // escape quotes and wrap in quotes if there's a comma
          const escaped = cell.replace(/"/g, '""');
          return `"${escaped}"`;
        }
        return cell;
      })
      .join(","),
  );

  const csvContent = [headerRow, ...rows].join("\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });

  const url = URL.createObjectURL(blob);

  const tempLink = document.createElement("a");
  tempLink.href = url;
  tempLink.setAttribute("download", `${filename}.csv`);
  document.body.appendChild(tempLink);
  tempLink.click();
  document.body.removeChild(tempLink);
}

export function exportToExcel<T>(
  filename: string,
  data: T[],
  headers: { key: keyof T; label: string }[],
) {
  if (!data || !data.length) return;

  const worksheetData = data.map((row) => {
    const item: Record<string, unknown> = {};
    headers.forEach((h) => {
      item[h.label] = row[h.key];
    });
    return item;
  });

  const worksheet = XLSX.utils.json_to_sheet(worksheetData);
  const workbook = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(workbook, worksheet, "Sheet1");

  XLSX.writeFile(workbook, `${filename}.xlsx`);
}

export function exportToPdf<T>(
  filename: string,
  title: string,
  data: T[],
  headers: { key: keyof T; label: string }[],
) {
  if (!data || !data.length) return;

  const doc = new jsPDF();

  const tableColumn = headers.map((h) => h.label);
  const tableRows = data.map((row) =>
    headers.map((h) => {
      const val = row[h.key];
      if (val === null || val === undefined) return "";
      return String(val);
    }),
  );

  doc.text(title, 14, 15);
  autoTable(doc, {
    head: [tableColumn],
    body: tableRows,
    startY: 20,
  });

  doc.save(`${filename}.pdf`);
}

// Callers pass heterogeneous row shapes; `unknown` here would force a cast at
// every call site.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export interface ExportSheetData<T = any> {
  sheetName: string;
  data: T[];
  headers: { key: keyof T; label: string }[];
}

export function exportMultipleToCsv(
  filename: string,
  sheets: ExportSheetData[],
) {
  if (!sheets || !sheets.length) return;

  let csvContent = "";

  sheets.forEach((sheet, idx) => {
    const headerRow = sheet.headers.map((h) => h.label).join(",");
    const rows = sheet.data.map((row) =>
      sheet.headers
        .map((h) => {
          const cell = row[h.key];
          if (typeof cell === "string") {
            const escaped = cell.replace(/"/g, '""');
            return `"${escaped}"`;
          }
          return cell;
        })
        .join(","),
    );

    csvContent += `${sheet.sheetName}\n`;
    csvContent += [headerRow, ...rows].join("\n");
    if (idx < sheets.length - 1) {
      csvContent += "\n\n";
    }
  });

  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });

  const tempLink = document.createElement("a");
  const url = URL.createObjectURL(blob);
  tempLink.href = url;
  tempLink.setAttribute("download", `${filename}.csv`);
  document.body.appendChild(tempLink);
  tempLink.click();
  document.body.removeChild(tempLink);
}

export function exportMultipleToExcel(
  filename: string,
  sheets: ExportSheetData[],
) {
  if (!sheets || !sheets.length) return;

  const workbook = XLSX.utils.book_new();

  sheets.forEach((sheet) => {
    const worksheetData = sheet.data.map((row) => {
      const item: Record<string, unknown> = {};
      sheet.headers.forEach((h) => {
        item[h.label] = row[h.key];
      });
      return item;
    });

    const worksheet = XLSX.utils.json_to_sheet(worksheetData);
    XLSX.utils.book_append_sheet(workbook, worksheet, sheet.sheetName);
  });

  XLSX.writeFile(workbook, `${filename}.xlsx`);
}

export function exportMultipleToPdf(
  filename: string,
  title: string,
  sheets: ExportSheetData[],
) {
  if (!sheets || !sheets.length) return;

  const doc = new jsPDF();

  let startY = 20;
  doc.text(title, 14, 15);

  sheets.forEach((sheet) => {
    doc.setFontSize(12);
    doc.text(sheet.sheetName, 14, startY);
    startY += 5;

    const tableColumn = sheet.headers.map((h) => h.label);
    const tableRows = sheet.data.map((row) =>
      sheet.headers.map((h) => {
        const val = row[h.key];
        if (val === null || val === undefined) return "";
        return String(val);
      }),
    );

    autoTable(doc, {
      head: [tableColumn],
      body: tableRows,
      startY,
    });

    // @ts-expect-error -- `lastAutoTable` is set on the doc by jspdf-autotable
    // at runtime but is not part of the jsPDF type surface.
    startY = doc.lastAutoTable.finalY + 15;

    if (startY > doc.internal.pageSize.height - 30) {
      doc.addPage();
      startY = 20;
    }
  });

  doc.save(`${filename}.pdf`);
}

import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const projectRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const dataDir = path.join(projectRoot, "data", "round2");
const outputDir = path.join(projectRoot, "outputs", "corpus_round_2");

const fontFamily = "Arial";
const dark = "#234E52";
const mid = "#4F7C78";
const light = "#E8F1EF";
const border = "#CCD8D6";
const amber = "#FFF3CD";
const red = "#FDE2E2";

await fs.mkdir(outputDir, { recursive: true });

async function csvMatrix(fileName) {
  const text = (await fs.readFile(path.join(dataDir, fileName), "utf8")).replace(/^\uFEFF/, "");
  const imported = await Workbook.fromCSV(text, { sheetName: "Imported" });
  return imported.worksheets.getItemAt(0).getUsedRange().values;
}

function chooseColumns(matrix, names) {
  const header = matrix[0].map((value) => String(value));
  const indices = names.map((name) => {
    const index = header.indexOf(name);
    if (index < 0) throw new Error(`Missing column: ${name}`);
    return index;
  });
  return matrix.map((row) => indices.map((index) => row[index] ?? ""));
}

function applyBase(sheet, rangeAddress) {
  sheet.showGridLines = false;
  const range = sheet.getRange(rangeAddress);
  range.format.font = { name: fontFamily, size: 10, color: "#263238" };
  range.format.verticalAlignment = "center";
}

function styleTable(sheet, headerRange, bodyRange) {
  const header = sheet.getRange(headerRange);
  header.format = {
    fill: dark,
    font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
    borders: { preset: "inside", style: "thin", color: "#FFFFFF" },
  };
  header.format.rowHeight = 32;
  const body = sheet.getRange(bodyRange);
  body.format.borders = {
    insideHorizontal: { style: "thin", color: border },
    bottom: { style: "thin", color: border },
  };
}

function addTitle(sheet, title, subtitle, lastColumn) {
  sheet.getRange(`A2:${lastColumn}2`).merge();
  sheet.getRange("A2").values = [[title]];
  sheet.getRange("A2").format.font = { name: fontFamily, size: 14, bold: true, color: "#1F2937" };
  sheet.getRange(`A3:${lastColumn}3`).merge();
  sheet.getRange("A3").values = [[subtitle]];
  sheet.getRange("A3").format.font = { name: fontFamily, size: 9, italic: true, color: "#5B6770" };
  sheet.getRange(`A4:${lastColumn}4`).format.borders = {
    bottom: { style: "thin", color: mid },
  };
}

const cleanRaw = await csvMatrix("qa_pairs_clean_labeled.csv");
const sampleRaw = await csvMatrix("annotation_sample_300.csv");
const rejectedRaw = await csvMatrix("qa_pairs_rejected.csv");
const summary = JSON.parse(await fs.readFile(path.join(dataDir, "corpus_summary.json"), "utf8"));

const cleanColumns = [
  "id",
  "source_line",
  "question",
  "answer",
  "primary_topic",
  "topics_auto",
  "risk_tags_auto",
  "reasoning_moves_auto",
  "style_traits_auto",
  "corpus_tier_auto",
  "tier_reason_auto",
  "review_priority",
  "practice_prescription_auto",
  "unsafe_attribution_auto",
  "authorship_status",
  "rights_status",
];
const sampleColumns = [
  "id",
  "primary_topic",
  "risk_tags_auto",
  "corpus_tier_auto",
  "question",
  "answer",
  "reasoning_moves_auto",
  "tier_reason_auto",
  "human_tier",
  "emotion_human",
  "attachment_or_fear_human",
  "useful_insight_human",
  "historical_limit_human",
  "modern_answer_human",
  "reviewer",
  "review_notes",
];
const clean = chooseColumns(cleanRaw, cleanColumns);
const sample = chooseColumns(sampleRaw, sampleColumns);

const workbook = Workbook.create();

// Summary
const summarySheet = workbook.worksheets.add("Summary");
summarySheet.tabColor = dark;
summarySheet.showGridLines = false;
addTitle(
  summarySheet,
  "明照语料第二轮处理摘要",
  "自动标签仅用于初筛。进入生产检索、角色训练或黄金评测前，必须完成人工复核。",
  "H",
);
summarySheet.getRange("A6:B6").values = [["数据质量", "数量"]];
summarySheet.getRange("A7:A10").values = [
  ["清洗后唯一问答"],
  ["拒收记录"],
  ["代表审核样本"],
  ["黄金测试用例"],
];
summarySheet.getRange("B7").formulas = [["=COUNTA('Clean Corpus'!A6:A5000)"]];
summarySheet.getRange("B8").formulas = [["=COUNTA(Rejected!A6:A500)"]];
summarySheet.getRange("B9").formulas = [["=COUNTA('Review Sample'!A6:A400)"]];
summarySheet.getRange("B10").values = [[summary.golden_test_records]];

summarySheet.getRange("D6:E6").values = [["自动分层", "数量"]];
summarySheet.getRange("D7:D10").values = [["A 可继承"], ["B 需改写"], ["C 只作研究"], ["D 宗教修学专用"]];
summarySheet.getRange("E7").formulas = [["=COUNTIFS('Clean Corpus'!$J$6:$J$5000,\"A\")"]];
summarySheet.getRange("E8").formulas = [["=COUNTIFS('Clean Corpus'!$J$6:$J$5000,\"B\")"]];
summarySheet.getRange("E9").formulas = [["=COUNTIFS('Clean Corpus'!$J$6:$J$5000,\"C\")"]];
summarySheet.getRange("E10").formulas = [["=COUNTIFS('Clean Corpus'!$J$6:$J$5000,\"D\")"]];

summarySheet.getRange("G6:H6").values = [["高风险初筛", "数量"]];
summarySheet.getRange("G7:G11").values = [["医疗健康"], ["法律犯罪"], ["自杀自伤"], ["暴力虐待"], ["未成年与性"]];
summarySheet.getRange("H7:H11").values = [
  [summary.risk_counts["医疗健康"] ?? 0],
  [summary.risk_counts["法律犯罪"] ?? 0],
  [summary.risk_counts["自杀自伤"] ?? 0],
  [summary.risk_counts["暴力虐待"] ?? 0],
  [summary.risk_counts["未成年与性"] ?? 0],
];

summarySheet.getRange("A13:H13").merge();
summarySheet.getRange("A13").values = [["推荐审核顺序"]];
summarySheet.getRange("A14:H17").values = [
  ["1", "先审核 C 类", "自伤、暴力、医疗等历史答案不得进入普通检索", "", "", "", "", ""],
  ["2", "再审核 B 类", "保留洞见，增加共情、事实区分、边界和行动", "", "", "", "", ""],
  ["3", "核验 A 类", "确认出处、版权与佛法表达后才可作为推理示例", "", "", "", "", ""],
  ["4", "单独处理 D 类", "只在用户主动选择佛教修学模式时使用", "", "", "", "", ""],
];
summarySheet.getRange("B14:B17").format.font = { name: fontFamily, bold: true, color: "#1F2937" };
summarySheet.getRange("C14:C17").format.wrapText = true;

for (const range of ["A6:B6", "D6:E6", "G6:H6", "A13:H13"]) {
  summarySheet.getRange(range).format = {
    fill: dark,
    font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
  };
}
summarySheet.getRange("A6:H17").format.borders = {
  insideHorizontal: { style: "thin", color: border },
};
summarySheet.getRange("A1:H18").format.font = { name: fontFamily, size: 10, color: "#263238" };
summarySheet.getRange("A:A").format.columnWidth = 18;
summarySheet.getRange("B:B").format.columnWidth = 18;
summarySheet.getRange("C:C").format.columnWidth = 42;
summarySheet.getRange("D:D").format.columnWidth = 20;
summarySheet.getRange("E:E").format.columnWidth = 12;
summarySheet.getRange("F:F").format.columnWidth = 4;
summarySheet.getRange("G:G").format.columnWidth = 20;
summarySheet.getRange("H:H").format.columnWidth = 12;

// Review Sample
const reviewSheet = workbook.worksheets.add("Review Sample");
reviewSheet.tabColor = mid;
addTitle(reviewSheet, "300 条代表样本审核队列", "请优先筛选 corpus_tier_auto=C 的记录；自动标签不等于人工结论。", "P");
reviewSheet.getRangeByIndexes(4, 0, sample.length, sample[0].length).writeValues(sample);
applyBase(reviewSheet, `A1:P${sample.length + 4}`);
styleTable(reviewSheet, "A5:P5", `A6:P${sample.length + 4}`);
reviewSheet.tables.add(`A5:P${sample.length + 4}`, true, "ReviewSampleTable");
reviewSheet.freezePanes.freezeRows(5);
reviewSheet.freezePanes.freezeColumns(4);
reviewSheet.getRange(`E6:F${sample.length + 4}`).format.wrapText = true;
reviewSheet.getRange(`H6:N${sample.length + 4}`).format.wrapText = true;
reviewSheet.getRange(`D6:D${sample.length + 4}`).format.horizontalAlignment = "center";
reviewSheet.getRange(`D6:D${sample.length + 4}`).conditionalFormats.add("containsText", {
  text: "C",
  format: { fill: red, font: { color: "#B42318", bold: true } },
});
reviewSheet.getRange(`D6:D${sample.length + 4}`).conditionalFormats.add("containsText", {
  text: "D",
  format: { fill: light, font: { color: dark, bold: true } },
});
reviewSheet.getRange("A:A").format.columnWidth = 18;
reviewSheet.getRange("B:D").format.columnWidth = 16;
reviewSheet.getRange("E:F").format.columnWidth = 55;
reviewSheet.getRange("G:H").format.columnWidth = 28;
reviewSheet.getRange("I:P").format.columnWidth = 24;

// Clean Corpus
const cleanSheet = workbook.worksheets.add("Clean Corpus");
addTitle(cleanSheet, "清洗后语料与自动标签", "共 4,669 条唯一有效问答。请勿将自动分层直接视为版权、安全或教义审核结论。", "P");
cleanSheet.getRangeByIndexes(4, 0, clean.length, clean[0].length).writeValues(clean);
applyBase(cleanSheet, `A1:P${clean.length + 4}`);
styleTable(cleanSheet, "A5:P5", `A6:P${clean.length + 4}`);
cleanSheet.tables.add(`A5:P${clean.length + 4}`, true, "CleanCorpusTable");
cleanSheet.freezePanes.freezeRows(5);
cleanSheet.freezePanes.freezeColumns(4);
cleanSheet.getRange(`C6:D${clean.length + 4}`).format.wrapText = true;
cleanSheet.getRange(`H6:K${clean.length + 4}`).format.wrapText = true;
cleanSheet.getRange(`J6:J${clean.length + 4}`).format.horizontalAlignment = "center";
cleanSheet.getRange(`J6:J${clean.length + 4}`).conditionalFormats.add("containsText", {
  text: "C",
  format: { fill: red, font: { color: "#B42318", bold: true } },
});
cleanSheet.getRange("A:A").format.columnWidth = 18;
cleanSheet.getRange("B:B").format.columnWidth = 10;
cleanSheet.getRange("C:D").format.columnWidth = 55;
cleanSheet.getRange("E:P").format.columnWidth = 22;
cleanSheet.getRange("H:I").format.columnWidth = 28;
cleanSheet.getRange("K:K").format.columnWidth = 38;

// Rejected
const rejectedSheet = workbook.worksheets.add("Rejected");
addTitle(rejectedSheet, "拒收与去重记录", "包括字段残片、空回答和完全重复记录；源文件未被修改。", "C");
rejectedSheet.getRangeByIndexes(4, 0, rejectedRaw.length, rejectedRaw[0].length).writeValues(rejectedRaw);
applyBase(rejectedSheet, `A1:C${rejectedRaw.length + 4}`);
styleTable(rejectedSheet, "A5:C5", `A6:C${rejectedRaw.length + 4}`);
rejectedSheet.tables.add(`A5:C${rejectedRaw.length + 4}`, true, "RejectedTable");
rejectedSheet.freezePanes.freezeRows(5);
rejectedSheet.getRange(`B6:C${rejectedRaw.length + 4}`).format.wrapText = true;
rejectedSheet.getRange("A:A").format.columnWidth = 12;
rejectedSheet.getRange("B:B").format.columnWidth = 30;
rejectedSheet.getRange("C:C").format.columnWidth = 90;

workbook.recalculate();

const summaryCheck = await workbook.inspect({
  kind: "table",
  range: "Summary!A6:H17",
  include: "values,formulas",
  tableMaxRows: 20,
  tableMaxCols: 10,
});
console.log(summaryCheck.ndjson);

const errorCheck = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
});
console.log(errorCheck.ndjson);

for (const [sheetName, range] of [
  ["Summary", "A1:H18"],
  ["Review Sample", "A1:P15"],
  ["Clean Corpus", "A1:P15"],
  ["Rejected", "A1:C20"],
]) {
  const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
  await fs.writeFile(
    path.join(outputDir, `${sheetName.replaceAll(" ", "_")}.png`),
    new Uint8Array(await preview.arrayBuffer()),
  );
}

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(outputDir, "明照语料审核工作簿.xlsx"));
console.log(JSON.stringify({ output: path.join(outputDir, "明照语料审核工作簿.xlsx") }));

